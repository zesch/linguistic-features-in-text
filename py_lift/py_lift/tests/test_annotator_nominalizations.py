import re

from py_lift.annotators.lists import SE_NominalizationAnnotator
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_lift_typesystem
from py_lift.utils.resources import resource_path


def test_nominalization_annotator():
    tokens = ["Die", "Freiheiten", "und", "Bewegung", "der", "Hände", "in", "Nürtung", "ung", "beschleunigung"]
    lemmas = ["der", "Freiheit", "und", "Bewegung", "der", "Hand", "in", "Nürtung", "ung", "beschleunigung"]
    pos_tags = ["ART", "NN", "KON", "NN", "ART", "NN", "APPR", "NE", "NN", "VVFIN"]
    for annotator in (SE_NominalizationAnnotator("de"), SE_NominalizationAnnotator()):
        cas = construct_cas(load_lift_typesystem(), tokens, lemmas, pos_tags)
        cas.document_language = "de"
        annotator.process(cas)
        assert [(s.get_covered_text(), s.name) for s in cas.select("org.lift.type.Structure")] == [
            ("Freiheiten", "Nominalizations"), ("Bewegung", "Nominalizations"),
        ]


def test_nominalization_suffixes_match_the_java_rule():
    rule = resource_path("nominalizations/nominalization_de.ruta").read_text(encoding="utf-8")
    suffixes = re.search(r'^\(POS_NOUN.*"\.\+\((.*)\)\$"', rule, flags=re.MULTILINE).group(1)
    assert set(suffixes.split("|")) == SE_NominalizationAnnotator("de").read_list()
