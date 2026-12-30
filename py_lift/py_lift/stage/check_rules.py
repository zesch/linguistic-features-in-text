"""
Show how the decision table for VEND treats the example sentences.

Usage::

    python -m py_lift.stage.check_rules
"""
import logging
import sys
from dataclasses import dataclass
from typing import Mapping

from py_lift.stage.decision_table import Row, read_tsv
from py_lift.stage.parser import analyze_single_document
from py_lift.stage.udapi_node_helper import read_udapi_doc_from_conllu_string
from py_lift.stage.vend import VEND_RESULTS, vend_table
from py_lift.utils.resources import resource_path


@dataclass(frozen=True)
class CheckedExample:
    sentence: str
    verb: str
    expected: str
    open_question: str
    facts: Mapping[str, str]
    row: Row

    @property
    def ok(self) -> bool:
        return self.row.result == self.expected


def check_examples() -> list[CheckedExample]:
    conllu = resource_path("stage/de/VEND_examples.conllu").read_text(encoding="utf-8")
    clauses = {}
    for clause in analyze_single_document(read_udapi_doc_from_conllu_string(conllu), "VEND_examples"):
        clauses.setdefault((clause["full sentence"], clause["finite_verb_form"]), []).append(clause)

    checked = []
    for line in read_tsv(resource_path("stage/de/VEND_examples.tsv")):
        sentence, verb, expected = line["sentence"], line["verb"], line["expected"]
        found = clauses.get((sentence, verb), [])
        if len(found) != 1:
            raise ValueError(
                f"'{sentence}': found {len(found)} clauses with the finite verb '{verb}' "
                "in VEND_examples.conllu, expected 1"
            )
        if expected not in VEND_RESULTS:
            raise ValueError(f"'{sentence}': '{expected}' is not a result ({', '.join(VEND_RESULTS)})")
        checked.append(
            CheckedExample(
                sentence, verb, expected, line["open_question"], found[0]["VEND_facts"], found[0]["VEND_row"]
            )
        )
    return checked


def main() -> int:
    logging.getLogger("stage_classification").setLevel(logging.ERROR)
    try:
        examples = check_examples()
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    for example in examples:
        print(f"{example.sentence}  [{example.verb}]")
        print("    " + ", ".join(f"{name}={value}" for name, value in example.facts.items()))
        print(f"    row {example.row.id}: {example.row.result}")
        if not example.ok:
            print(f"    DIFFERENT, expected {example.expected}")
        if example.open_question:
            print(f"    OPEN: {example.open_question}")
        print()

    used = {example.row.id for example in examples}
    unused = [row.id for row in vend_table().rows if row.id not in used]
    if unused:
        print(f"Rows without an example: {', '.join(unused)}")
    different = sum(not example.ok for example in examples)
    print(f"{len(examples)} examples, {different} different from the expected result")
    return 1 if different or unused else 0


if __name__ == "__main__":
    raise SystemExit(main())
