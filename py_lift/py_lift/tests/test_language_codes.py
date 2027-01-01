import pytest

from py_lift.annotators.api import UnsupportedLanguageError
from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.annotators.lists import SE_FiniteVerbAnnotator, SE_NominalizationAnnotator
from py_lift.annotators.phonetic import SE_PhoneticAnnotator
from py_lift.decorators import match_language
from py_lift.dkpro import T_PHONETIC, T_STRUCTURE
from py_lift.readability import FE_TextstatFleschIndex
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_lift_typesystem


@pytest.mark.parametrize("language, expected", [
    ("de", "de"), ("de-DE", "de"), ("de_AT", "de"), ("DE", "de"), ("pt-BR", "pt-BR"), ("pt-PT", "pt"), ("fr", None), (None, None),
])
def test_match_language(language, expected):
    assert match_language(language, {"de", "pt", "pt-BR"}) == expected


def german(language):
    cas = construct_cas(load_lift_typesystem(), ["Die", "Freiheit", "siegt"], ["die", "Freiheit", "siegen"], ["ART", "NN", "VVFIN"])
    cas.document_language = language
    return cas


@pytest.mark.parametrize("document_language", ["de", "de-DE", "de_CH"])
@pytest.mark.parametrize("annotator_language", ["de", "de-DE", "de-AT", None])
def test_regional_codes(document_language, annotator_language):
    for annotator, word in ((SE_FiniteVerbAnnotator, "siegt"), (SE_NominalizationAnnotator, "Freiheit")):
        cas = german(document_language)
        annotator(annotator_language).process(cas)
        assert [s.get_covered_text() for s in cas.select(T_STRUCTURE)] == [word]

    cas = german(document_language)
    SE_PhoneticAnnotator(annotator_language).process(cas)
    assert len(cas.select(T_PHONETIC)) == 3


def test_word_frequencies_with_regional_code():
    cas = german("de-DE")
    SE_TokenZipfFrequency("de-DE").process(cas)
    assert len(cas.select("org.lift.type.Frequency")) == 3


def test_readability_with_regional_code():
    assert FE_TextstatFleschIndex("en_US").language == "en"
    with pytest.raises(ValueError, match="not a supported language"):
        FE_TextstatFleschIndex("xy-DE")


def test_other_languages_are_still_rejected():
    with pytest.raises(UnsupportedLanguageError, match="language mismatch"):
        SE_FiniteVerbAnnotator("de").process(german("en-US"))
    with pytest.raises(UnsupportedLanguageError, match="not supported"):
        SE_FiniteVerbAnnotator("fr-FR")
