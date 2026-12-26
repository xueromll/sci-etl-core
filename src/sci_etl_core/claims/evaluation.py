"""Field-level provenance and numeric evaluation of reviewed measurement claims."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from math import isclose, isfinite
from typing import Any, Literal

from sci_etl_core.claims.models import Claim, Quantity


def _quantity(claim: Claim) -> Quantity:
    if claim.kind != "measurement" or claim.quantity is None:
        raise ValueError("Expected a measurement claim")
    identifiers = (claim.claim_id, claim.record_id, claim.subject, claim.predicate, claim.span.quote)
    if not all(part.strip() for part in identifiers) or claim.span.start == claim.span.end:
        raise ValueError("Measurement needs identifiers and a nonempty evidence span")
    if not claim.quantity.verbatim.strip():
        raise ValueError("Missing original quantity")
    return claim.quantity


def _number(quantity: Quantity, canonical: bool) -> tuple[float, str]:
    value: float | None
    if canonical:
        normalized = quantity.canonical
        if normalized is None:
            raise ValueError("Missing canonical quantity")
        value, unit = normalized.value, normalized.unit
    else:
        value, unit = quantity.value, quantity.unit_text
    if value is None or not isfinite(value):
        raise ValueError("Expected a finite numeric measurement")
    return value, unit


def trace_fields(entity_id: str, selected: Mapping[str, Claim], *, canonical: bool = False) -> list[dict[str, Any]]:
    """Export the actual winning claim for each field of one merged entity.

    Read the output value and its provenance from the same row. Each nested
    claim can be restored with Claim.from_row, independently of the store.
    """
    if not entity_id.strip() or not all(field.strip() for field in selected):
        raise ValueError("Empty entity or field name")
    rows = []
    for field, claim in selected.items():
        quantity = _quantity(claim)
        value, unit = _number(quantity, canonical)
        rows.append(
            {
                "entity_id": entity_id,
                "field": field,
                "value": value,
                "unit": unit,
                "qualifier": quantity.qualifier,
                "canonical": canonical,
                "claim": claim.to_row(),
            }
        )
    return rows


@dataclass(frozen=True, slots=True)
class Comparison:
    """A prediction and its reviewed counterpart, retaining both evidence spans."""

    status: Literal["match", "different", "missing", "extra"]
    prediction: Claim | None
    reference: Claim | None


@dataclass(frozen=True, slots=True)
class Scores:
    """Micro counts. Undefined ratios are None."""

    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float | None:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self) -> float | None:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None

    @property
    def f1(self) -> float | None:
        denominator = 2 * self.tp + self.fp + self.fn
        return 2 * self.tp / denominator if denominator else None


def score(comparisons: Iterable[Comparison]) -> Scores:
    """Count a wrong value as both a spurious prediction and a missed reference."""
    tp = fp = fn = 0
    for item in comparisons:
        tp += item.status == "match"
        fp += item.status in ("extra", "different")
        fn += item.status in ("missing", "different")
    return Scores(tp, fp, fn)


_Key = tuple[str, str, str, tuple[tuple[str, str], ...]]


def _index(claims: Iterable[Claim], canonical: bool) -> dict[_Key, Claim]:
    index = {}
    for claim in claims:
        _number(_quantity(claim), canonical)
        key = (claim.record_id, claim.subject, claim.predicate, tuple(sorted(claim.context.attributes)))
        if key in index:
            raise ValueError(f"Ambiguous measurement {key!r}. Disambiguate with context.")
        index[key] = claim
    return index


def evaluate(
    predictions: Iterable[Claim],
    references: Iterable[Claim],
    *,
    canonical: bool = False,
    abs_tol: float = 0.0,
    rel_tol: float = 0.0,
) -> list[Comparison]:
    """Compare central values in a fully annotated scope before merging.

    Match by record, subject, predicate and context. Use a separate call per
    physical unit when applying an absolute tolerance. No implicit conversion.
    """
    if not (isfinite(abs_tol) and abs_tol >= 0 and 0 <= rel_tol < 1):
        raise ValueError("Expected finite abs_tol >= 0 and 0 <= rel_tol < 1")
    actual = _index(predictions, canonical)
    expected = _index(references, canonical)
    results = []
    for key in sorted(actual.keys() | expected.keys()):
        pred, ref = actual.get(key), expected.get(key)
        if pred is None:
            results.append(Comparison("missing", None, ref))
        elif ref is None:
            results.append(Comparison("extra", pred, None))
        else:
            left, right = _quantity(pred), _quantity(ref)
            a, unit_a = _number(left, canonical)
            b, unit_b = _number(right, canonical)
            same = left.qualifier == right.qualifier and unit_a == unit_b
            if canonical:
                assert left.canonical is not None
                assert right.canonical is not None
                same &= (left.canonical.kind, left.canonical.dimension) == (
                    right.canonical.kind,
                    right.canonical.dimension,
                )
            else:
                same &= left.scale_note == right.scale_note
            matched = same and isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol)
            results.append(Comparison("match" if matched else "different", pred, ref))
    return results


def verify_evidence(claim: Claim, texts: Mapping[str, str]) -> bool:
    """Check quote containment within the recorded span, ignoring whitespace only.

    A missing source raises KeyError. A matching quote alone cannot verify
    the interpretation, unit conversion, or attribution to a subject.
    """
    _quantity(claim)
    span = claim.span
    text = texts[claim.record_id]
    excerpt = text[span.start : span.end]
    return span.end <= len(text) and " ".join(span.quote.split()) in " ".join(excerpt.split())
