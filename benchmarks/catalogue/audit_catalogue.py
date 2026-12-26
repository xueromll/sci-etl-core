"""Compare a merged UDG catalogue with published central values. See catalogue-audit.md."""

import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path

FIELDS = ("ra", "dec", "distance_mpc", "effective_radius_kpc", "stellar_mass_solar", "dark_matter_fraction")
REFERENCE = Path(__file__).with_name("reference.csv")


def compare(rows, references):
    """Require a unique name and a matching source before comparing fields."""
    counts = Counter(row["galaxy_name"] for row in rows)
    by_name = {row["galaxy_name"]: row for row in rows}
    for reference in references:
        name = reference["galaxy_name"]
        if counts[name] != 1:
            raise ValueError(f"Expected one row for {name}, found {counts[name]}")
        row = by_name[name]
        sources = {s.strip() for s in row["source_papers"].split(";")}
        if reference["paper"] not in sources:
            raise ValueError(f"Missing source for {name}")
        for field in FIELDS:
            expected = reference[field]
            if not expected:
                continue
            actual = row[field].strip()
            if not actual:
                status = "missing"
            elif Decimal(actual) == Decimal(expected):
                status = "equal"
            else:
                status = "different"
            yield name, field, actual, expected, status


def audit(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("Empty catalogue")
    print(f"{len(rows)} rows")
    for field in FIELDS:
        count = sum(bool(row[field].strip()) for row in rows)
        print(f"{field}: {count} ({count / len(rows):.1%})")
    for multiple in (False, True):
        group = [row for row in rows if (";" in row["source_papers"]) == multiple]
        if group:
            complete = sum(all(row[f].strip() for f in FIELDS) for row in group)
            label = "Multiple" if multiple else "Single"
            print(f"{label} source: {complete}/{len(group)} complete ({complete / len(group):.1%})")
    totals = Counter()
    with REFERENCE.open(encoding="utf-8", newline="") as stream:
        for name, field, actual, expected, status in compare(rows, csv.DictReader(stream)):
            totals[status] += 1
            if status != "equal":
                print(f"{name} {field}: {actual or 'missing'} vs paper {expected}")
    for status in ("equal", "different", "missing"):
        print(f"{status}: {totals[status]}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    audit(parser.parse_args().catalogue)
