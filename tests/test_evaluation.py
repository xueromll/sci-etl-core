import json
from dataclasses import replace

import pytest

from sci_etl_core.claims.evaluation import Scores, evaluate, score, trace_fields, verify_evidence
from sci_etl_core.claims.models import CanonicalValue, Claim, ClaimContext, EvidenceSpan, ExtractionStamp, Quantity

RAW = Quantity(verbatim="3 kpc", value=3, unit_text="kpc")
SPAN = EvidenceSpan(record_id="paper-1", start=0, end=12, quote="R = 3 kpc")
CLAIM = Claim(
    claim_id="c1",
    subject="A",
    predicate="radius",
    kind="measurement",
    span=SPAN,
    quantity=RAW,
    stamp=ExtractionStamp(model="m", prompt_hash="p", schema_hash="s", extractor_version="v"),
)
PC = CanonicalValue(
    value=3000, unit="pc", dimension=(("length", 1),), uncertainty=None, kind="length", conversion_path=("kpc to pc",)
)


def test_field_sources_survive_json_round_trip():
    second = replace(
        CLAIM,
        claim_id="c2",
        span=replace(SPAN, record_id="paper-2"),
        predicate="diameter",
        quantity=Quantity(verbatim="6 kpc", value=6, unit_text="kpc"),
    )
    rows = json.loads(json.dumps(trace_fields("merged", {"radius": CLAIM, "diameter": second})))
    assert [Claim.from_row(row["claim"]) for row in rows] == [CLAIM, second]
    assert [(r["field"], r["value"]) for r in rows] == [("radius", 3), ("diameter", 6)]


def test_evidence_requires_correct_paper_and_offsets():
    assert verify_evidence(CLAIM, {"paper-1": "R = 3  kpc. "})
    assert not verify_evidence(CLAIM, {"paper-1": "R = 3 kpc"})
    assert not verify_evidence(CLAIM, {"paper-1": "R = 6 kpc.  R = 3 kpc"})
    with pytest.raises(KeyError):
        verify_evidence(CLAIM, {})


def test_explicit_conversion():
    original = replace(CLAIM, quantity=replace(RAW, canonical=PC))
    other = replace(CLAIM, quantity=Quantity(value=3000, unit_text="pc", verbatim="3000 pc", canonical=PC))
    assert evaluate([original], [other])[0].status == "different"
    assert evaluate([original], [other], canonical=True)[0].status == "match"
    row = trace_fields("A", {"radius": original}, canonical=True)[0]
    assert row["value"] == 3000
    assert Claim.from_row(json.loads(json.dumps(row["claim"]))) == original
    wrong = replace(CLAIM, quantity=replace(RAW, canonical=replace(PC, kind="other")))
    assert evaluate([original], [wrong], canonical=True)[0].status == "different"
    with pytest.raises(ValueError, match="canonical"):
        evaluate([CLAIM], [], canonical=True)


@pytest.mark.parametrize("changes", [{"qualifier": "<"}, {"unit_text": "pc"}, {"scale_note": "million"}])
def test_tolerance_never_overrides_semantics(changes):
    prediction = replace(CLAIM, quantity=replace(RAW, **changes))
    assert evaluate([prediction], [CLAIM], abs_tol=10)[0].status == "different"


def test_counts_and_tolerance():
    wrong = replace(CLAIM, quantity=replace(RAW, value=3.01))
    other = replace(CLAIM, subject="B")
    extra = replace(CLAIM, subject="C")
    metrics = score(evaluate([wrong, other, extra], [CLAIM, other]))
    assert metrics == Scores(1, 2, 1)
    assert (metrics.precision, metrics.recall, metrics.f1) == (1 / 3, 1 / 2, 0.4)
    assert score(evaluate([wrong], [CLAIM], abs_tol=0.02)).tp == 1
    assert score(evaluate([wrong], [CLAIM], rel_tol=0.01)).tp == 1
    empty = score([])
    assert (empty.precision, empty.recall, empty.f1) == (None, None, None)


@pytest.mark.parametrize(
    "other",
    [
        replace(CLAIM, span=replace(SPAN, record_id="paper-2")),
        replace(CLAIM, context=ClaimContext.from_mapping({"band": "g"})),
    ],
)
def test_no_cross_matching(other):
    results = evaluate([CLAIM], [other])
    assert {r.status for r in results} == {"missing", "extra"}
    assert score(results) == Scores(0, 1, 1)


@pytest.mark.parametrize(
    "bad",
    [
        replace(CLAIM, kind="assertion", object="test"),
        replace(CLAIM, span=replace(SPAN, quote="")),
        replace(CLAIM, quantity=replace(RAW, verbatim="")),
        replace(CLAIM, quantity=replace(RAW, value=float("nan"))),
    ],
)
def test_invalid_claim(bad):
    with pytest.raises(ValueError, match=r"measurement|evidence|quantity"):
        evaluate([bad], [])


def test_invalid_inputs():
    with pytest.raises(ValueError, match="Ambiguous"):
        evaluate([], [CLAIM, CLAIM])
    with pytest.raises(ValueError, match="abs_tol"):
        evaluate([], [], abs_tol=-1)
    with pytest.raises(ValueError, match="Empty"):
        trace_fields("A", {"": CLAIM})
