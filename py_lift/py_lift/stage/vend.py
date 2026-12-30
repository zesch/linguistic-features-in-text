"""
VEND (verb-final order) in German.

This module works out the facts about a clause. What they mean is decided in
``shared_resources/resources/stage/de/VEND_rules.tsv``; the README there defines the facts.
"""
from functools import lru_cache
from typing import Any, Dict

from py_lift.stage.constants import FineLabel
from py_lift.stage.decision_table import DecisionTable, load_decision_table
from py_lift.utils.resources import resource_path

VEND_FACTS = {
    "verb_final": ("yes", "no"),
    "verb_final_allowed": ("yes", "no"),
    "middle_field": ("empty", "subject", "clausal_subject", "other"),
    "opening": ("yes", "no"),
    "predicate": ("verb", "copular", "other"),
    "clause": ("main", "subordinate"),
}
VEND_RESULTS = tuple(label.format_for_stage("VEND") for label in FineLabel)


@lru_cache(maxsize=None)
def vend_table() -> DecisionTable:
    return load_decision_table(resource_path("stage/de/VEND_rules.tsv"), VEND_FACTS, VEND_RESULTS)


def vend_facts(verb_data: Dict[str, Any]) -> Dict[str, str]:
    return {
        "verb_final": _yes_no(verb_data["finite_verb_topo"] == "VC"),
        "verb_final_allowed": _yes_no(not verb_data["VEND_verboten"]),
        "middle_field": _middle_field(verb_data),
        "opening": _yes_no(verb_data["topo_C_count"] > 0 or verb_data["topo_LK_count"] > 0),
        "predicate": _predicate(verb_data),
        "clause": "main" if verb_data["matrix"] else "subordinate",
    }


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


def _middle_field(verb_data: Dict[str, Any]) -> str:
    constituents = verb_data["topology"]["MF"]
    if not constituents:
        return "empty"
    if len(constituents) == 1:
        if constituents[0].deprel in ("nsubj", "nsubj:pass"):
            return "subject"
        if constituents[0].deprel in ("csubj", "csubj:pass"):
            return "clausal_subject"
    return "other"


def _predicate(verb_data: Dict[str, Any]) -> str:
    semroot, field = verb_data["semroot"], verb_data["semroot_topo"]
    if semroot.upos == "VERB":
        return "verb" if field == "VC" else "other"
    if field in ("MF", "C"):
        return "copular"
    # The parser may treat "sein" or "werden" as the head of the clause
    if (
        field == "VC"
        and semroot == verb_data["finite_verb"]
        and semroot.upos == "AUX"
        and semroot.lemma in ("sein", "werden")
    ):
        return "copular"
    return "other"
