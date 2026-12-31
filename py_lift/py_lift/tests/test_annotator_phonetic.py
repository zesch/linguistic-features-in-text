import pytest

from py_lift.annotators.api import UnsupportedLanguageError
from py_lift.annotators.phonetic import SE_PhoneticAnnotator, cologne, soundex
from py_lift.dkpro import T_PHONETIC
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_cas_from_xmi_with_lift_ts, load_lift_typesystem


@pytest.mark.parametrize("word, code", [
    ("Robert", "R163"), ("Rupert", "R163"), ("Rubin", "R150"), ("Ashcraft", "A261"), ("Tymczak", "T522"),
    ("Pfister", "P236"), ("Honeyman", "H555"), ("café", "C100"), ("a", "A000"), ("42", ""), ("", ""),
])
def test_soundex(word, code):
    assert soundex(word) == code


@pytest.mark.parametrize("word, code", [
    ("Wikipedia", "3412"), ("Müller-Lüdenscheidt", "65752682"), ("Schmidt", "862"), ("Schmitt", "862"),
    ("viel", "35"), ("fiel", "35"), ("42", ""), ("", ""),
])
def test_cologne(word, code):
    assert cologne(word) == code


@pytest.mark.parametrize("language, text, expected", [
    ("de", "Es fiel viel .", [("Es", "08", "cologne"), ("fiel", "35", "cologne"), ("viel", "35", "cologne")]),
    ("en", "They knew 2 .", [("They", "T000", "soundex"), ("knew", "K500", "soundex")]),
])
def test_phonetic_annotator(language, text, expected):
    tokens = text.split()
    for annotator in (SE_PhoneticAnnotator(language), SE_PhoneticAnnotator()):
        cas = construct_cas(load_lift_typesystem(), tokens, tokens, ["X"] * len(tokens))
        cas.document_language = language
        annotator.process(cas)
        cas = load_cas_from_xmi_with_lift_ts(cas.to_xmi())
        assert [(p.get_covered_text(), p.transcription, p.name) for p in cas.select(T_PHONETIC)] == expected


def test_unsupported_language():
    cas = construct_cas(load_lift_typesystem(), ["Oui"], ["oui"], ["X"])
    cas.document_language = "fr"
    with pytest.raises(UnsupportedLanguageError, match="'fr'"):
        SE_PhoneticAnnotator().process(cas)
