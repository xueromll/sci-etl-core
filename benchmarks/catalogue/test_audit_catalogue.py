import pytest
from audit_catalogue import FIELDS, compare


def reference():
    return dict.fromkeys(FIELDS, "") | {"galaxy_name": "A", "paper": "p1", "ra": "0.00"}


@pytest.mark.parametrize(("value", "status"), [("0", "equal"), ("", "missing"), ("0.01", "different")])
def test_numeric_comparison(value, status):
    row = {"galaxy_name": "A", "source_papers": "p2; p1", "ra": value}
    assert list(compare([row], [reference()])) == [("A", "ra", value, "0.00", status)]


@pytest.mark.parametrize("count", [0, 2])
def test_requires_unique_match(count):
    with pytest.raises(ValueError, match="Expected one row"):
        list(compare([{"galaxy_name": "A"}] * count, [reference()]))


def test_source_must_match_whole_id():
    with pytest.raises(ValueError, match="Missing source"):
        list(compare([{"galaxy_name": "A", "source_papers": "p10"}], [reference()]))
