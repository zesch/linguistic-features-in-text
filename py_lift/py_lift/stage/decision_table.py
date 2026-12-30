"""Decision tables: the first row that fits the facts about a clause gives the result."""
import csv
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Mapping, Sequence

ANY = "any"


@dataclass(frozen=True)
class Row:
    id: str
    conditions: Mapping[str, str]
    result: str
    comment: str = ""

    def matches(self, facts: Mapping[str, str]) -> bool:
        return all(value in (ANY, facts[name]) for name, value in self.conditions.items())


class DecisionTable:
    """
    A table that is checked when it is created.

    ``facts`` maps the name of each fact to its possible values. Every combination
    of values must be covered, and every row must apply to at least one of them.
    """

    def __init__(self, rows: Sequence[Row], facts: Mapping[str, Sequence[str]], results: Sequence[str]):
        self.rows = tuple(rows)
        problems = []
        seen = set()
        for row in self.rows:
            if row.id in seen:
                problems.append(f"row {row.id} occurs twice")
            seen.add(row.id)
            for name, value in row.conditions.items():
                if value not in (ANY, *facts[name]):
                    allowed = ", ".join((ANY, *facts[name]))
                    problems.append(f"row {row.id}: '{value}' is not a value of {name} ({allowed})")
            if row.result not in results:
                problems.append(f"row {row.id}: '{row.result}' is not a result ({', '.join(results)})")
        if not problems:
            problems = self._coverage_problems(facts)
        if problems:
            raise ValueError("Problems in the decision table:\n" + "\n".join(problems))

    def _coverage_problems(self, facts: Mapping[str, Sequence[str]]) -> list[str]:
        problems = []
        used = set()
        for values in product(*facts.values()):
            case = dict(zip(facts, values))
            row = next((r for r in self.rows if r.matches(case)), None)
            if row is None:
                problems.append("no row for " + ", ".join(f"{k}={v}" for k, v in case.items()))
            else:
                used.add(row.id)
        problems += [f"row {r.id} never applies, earlier rows cover it" for r in self.rows if r.id not in used]
        return problems

    def decide(self, facts: Mapping[str, str]) -> Row:
        return next(row for row in self.rows if row.matches(facts))


def read_tsv(path: Path) -> list[dict[str, str]]:
    # utf-8-sig: spreadsheet programs may add a byte order mark
    with open(path, encoding="utf-8-sig", newline="") as file:
        lines = csv.DictReader(file, delimiter="\t", restval="")
        return [
            {key: value.strip() for key, value in line.items() if key}
            for line in lines
            if any(isinstance(value, str) and value.strip() for value in line.values())
        ]


def load_decision_table(
    path: Path, facts: Mapping[str, Sequence[str]], results: Sequence[str]
) -> DecisionTable:
    lines = read_tsv(path)
    expected = {"row", *facts, "result", "comment"}
    columns = set(lines[0]) if lines else set()
    if columns != expected:
        raise ValueError(
            f"{path}: missing columns {sorted(expected - columns)}, unknown columns {sorted(columns - expected)}"
        )
    rows = [
        Row(line["row"], {name: line[name] for name in facts}, line["result"], line["comment"])
        for line in lines
    ]
    try:
        return DecisionTable(rows, facts, results)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from None
