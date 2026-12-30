"""Tests for the decision table of the VEND stage."""
import pytest

from py_lift.stage.check_rules import check_examples
from py_lift.stage.decision_table import DecisionTable, Row, load_decision_table
from py_lift.stage.vend import VEND_FACTS, VEND_RESULTS, vend_table
from py_lift.utils.resources import resource_path


@pytest.mark.parametrize("example", check_examples(), ids=lambda e: f"{e.sentence} [{e.verb}]")
def test_example(example):
    assert example.row.result == example.expected, f"row {example.row.id}, facts {example.facts}"


def test_every_row_has_an_example():
    assert {e.row.id for e in check_examples()} == {row.id for row in vend_table().rows}


def test_readme_defines_all_facts_and_results():
    fact = None
    defined = set()
    readme = resource_path("stage/README.md").read_text(encoding="utf-8")
    for line in readme.split("## Facts")[1].split("## Results")[0].splitlines():
        cells = [cell.strip(" `") for cell in line.strip("|").split("|")]
        if len(cells) == 3:
            fact = cells[0] or fact
            defined.add((fact, cells[1]))
    assert {(name, value) for name, values in VEND_FACTS.items() for value in values} <= defined
    assert all(f"`{result}`" in readme.split("## Results")[1] for result in VEND_RESULTS)


FACTS = {"a": ("yes", "no"), "b": ("yes", "no")}


def _table(*rows):
    return DecisionTable([Row(str(i), {"a": a, "b": b}, r) for i, (a, b, r) in enumerate(rows, 1)], FACTS, ("x", "y"))


def test_first_matching_row_decides():
    table = _table(("yes", "any", "x"), ("any", "yes", "y"), ("any", "any", "x"))
    assert table.decide({"a": "yes", "b": "yes"}).id == "1"
    assert table.decide({"a": "no", "b": "yes"}).id == "2"
    assert table.decide({"a": "no", "b": "no"}).id == "3"


@pytest.mark.parametrize(
    "rows, message",
    [
        ([("yess", "any", "x")], "'yess' is not a value of a"),
        ([("any", "any", "z")], "'z' is not a result"),
        ([("yes", "any", "x")], "no row for a=no, b=yes"),
        ([("any", "any", "x"), ("yes", "any", "y")], "row 2 never applies"),
    ],
)
def test_mistakes_are_reported(rows, message):
    with pytest.raises(ValueError, match=message):
        _table(*rows)


def test_missing_column_is_reported(tmp_path):
    path = tmp_path / "rules.tsv"
    path.write_text("row\ta\tresult\tcomment\n1\tany\tx\t\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"missing columns \['b'\]"):
        load_decision_table(path, FACTS, ("x",))


def test_table_saved_by_a_spreadsheet_program(tmp_path):
    path = tmp_path / "rules.tsv"
    path.write_bytes("\ufeffrow\ta\tb\tresult\tcomment\r\n1\tany\tany\tx\t\r\n\t\t\t\t\r\n".encode("utf-8"))
    assert load_decision_table(path, FACTS, ("x",)).decide({"a": "no", "b": "no"}).result == "x"
