import pytest

from py_lift.annotators.pos import SE_CoarsePosTagAnnotator
from py_lift.dkpro import T_POS
from py_lift.extractors import FEL_FeatureValueCounter
from py_lift.tests.saved_input import TEXTS, load_saved
from py_lift.utils.core import get_lift_typesystem
from py_lift.utils.pos_tags import coarse_tag


@pytest.mark.parametrize("language, tag, spacy_tag, expected", [
    ("de", "ADJD", "ADV", "ADJ"),  # "warm" in "Das Wasser war warm", where spaCy says ADV
    ("de", "PPOSAT", "DET", "PRON"),
    ("de", "VAFIN", "AUX", "VERB"),
    ("de", "KOUS", "SCONJ", "CONJ"),
    ("de", "_SP", "SPACE", None),
    ("en", "JJ", "ADJ", "ADJ"),
    ("en", "VBD", "AUX", "VERB"),
    ("fr", "SCONJ", "SCONJ", "CONJ"),
    ("en", "_SP", "SPACE", None),
    ("tr", "Noun", "", None),
])
def test_coarse_tag(language, tag, spacy_tag, expected):
    assert coarse_tag(language, tag, spacy_tag) == expected


@pytest.mark.parametrize("name", TEXTS)
def test_every_saved_token_has_a_coarse_tag_with_a_type(name):
    types = {t.name for t in get_lift_typesystem().get_types()}
    for pos in load_saved(name).select(T_POS):
        assert f"{T_POS}_{pos.coarseValue}" in types, pos.PosValue


def test_preprocessing_and_annotator_agree_for_german():
    cas = load_saved("de_noun_phrases")
    before = [pos.coarseValue for pos in cas.select(T_POS)]
    SE_CoarsePosTagAnnotator().process(cas)
    after = sorted(cas.select(T_POS), key=lambda pos: pos.begin)
    assert [pos.coarseValue for pos in after] == before
    assert [pos.type.name for pos in after] == [f"{T_POS}_{tag}" for tag in before]


def test_coarse_tags_can_be_counted_in_every_language():
    for name in TEXTS:
        assert FEL_FeatureValueCounter(T_POS, "coarseValue", "NOUN").count(load_saved(name)) > 0, name
