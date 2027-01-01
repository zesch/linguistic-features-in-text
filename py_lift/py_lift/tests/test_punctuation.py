import pytest

from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.annotators.spelling import SE_SpellErrorAnnotator
from py_lift.dkpro import T_ANOMALY
from py_lift.extractors import FE_MATTR
from py_lift.tests.util import construct_cas
from py_lift.utils.core import df_features, is_digits_or_punct, load_lift_typesystem


@pytest.mark.parametrize("text", [".", "...", "2024", "3,5", "$", "„", "“", "–", "…", "»", "’", "€", "20°"])
def test_digits_and_punctuation(text):
    assert is_digits_or_punct(text)


@pytest.mark.parametrize("text", ["", "a", "Haus", "ist’s", "3D", "E-Mail", "ж", "家", " "])
def test_words_are_not_punctuation(text):
    assert not is_digits_or_punct(text)


def document(language, text):
    tokens = text.split()
    cas = construct_cas(load_lift_typesystem(), tokens, tokens, ["X"] * len(tokens))
    cas.document_language = language
    return cas


def test_quotation_marks_are_not_words():
    cas = document("de", "„ Haus “ – „ Garten “ …")
    SE_TokenZipfFrequency("de").process(cas)
    assert [f.get_covered_text() for f in cas.select("org.lift.type.Frequency")] == ["Haus", "Garten"]
    FE_MATTR().extract(cas)
    assert dict(df_features(cas).rows())["MATTR_50_mean"] == 1.0

    cas = document("en", "“ hous ” – …")
    SE_SpellErrorAnnotator("en").process(cas)
    assert [a.get_covered_text() for a in cas.select(T_ANOMALY)] == ["hous"]
