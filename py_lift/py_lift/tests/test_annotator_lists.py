
import os
import pytest
from pathlib import Path
from py_lift.annotators.api import UnsupportedLanguageError
from py_lift.utils.core import load_lift_typesystem
from py_lift.tests.saved_input import load_saved
from py_lift.tests.util import construct_cas, assert_annotations
from py_lift.tests.lift_fixtures import *
from py_lift.dkpro import T_SENT
from py_lift.preprocessing import Spacy_Preprocessor
from cassis import Cas
from py_lift.annotators.lists import SE_AuxiliaryVerbAnnotator, SE_FiniteVerbAnnotator, SE_ModalVerbAnnotator, SE_EasyWordAnnotator, SEL_ListReader, SE_OOV_Annotator

def test_finite_verbs_annotator():
    ts = load_lift_typesystem()
    cas = Cas(typesystem=ts)
    cas.sofa_string = "Ich bin ein Beispiel und sehe gut aus."

    tokens = ["Ich", "bin", "ein", "Beispiel", "und", "sehe", "gut", "aus", "."]
    lemmas = ["Ich", "sein", "ein", "Beispiel", "und", "sehen", "gut", "aus", "."]
    pos_tags = ["PPER", "VAFIN", "ART", "NN", "KON", "VVFIN", "ADJD", "PTKVZ", "$."]

    cas = construct_cas(ts, tokens, lemmas, pos_tags)

    SE_FiniteVerbAnnotator("de", method="tags").process(cas)

    assert len(cas.select("org.lift.type.Structure")) == 2
    results = [
        ("bin", "FiniteVerb"),
        ("sehe", "FiniteVerb")
    ]     
    assert_annotations(
        expected=results,
        annotations=cas.select("org.lift.type.Structure"),
        key_attr="get_covered_text",
        value_attr="name"
    )
    
def test_english_modal_verbs_are_finite():
    tokens = ["She", "can", "swim", "and", "has", "won", "."]
    cas = construct_cas(load_lift_typesystem(), tokens, tokens, ["PRP", "MD", "VB", "CC", "VBZ", "VBN", "."])
    SE_FiniteVerbAnnotator("en", method="tags").process(cas)
    assert [s.get_covered_text() for s in cas.select("org.lift.type.Structure")] == ["can", "has"]


def test_modal_verbs_annotator():
    ts = load_lift_typesystem()
    cas = Cas(typesystem=ts)
    cas.sofa_string = "Ich kann ein Buch lesen und muss arbeiten."

    tokens = ["Ich", "kann", "ein", "Buch", "lesen", "und", "muss", "arbeiten", "."]
    lemmas = ["Ich", "können", "ein", "Buch", "lesen", "und", "müssen", "arbeiten", "."]
    pos_tags = ["PPER", "VMFIN", "ART", "NN", "VVINF", "KON", "VMFIN", "VVINF", "$."]

    cas = construct_cas(ts, tokens, lemmas, pos_tags)

    SE_ModalVerbAnnotator("de").process(cas)
    assert len(cas.select("org.lift.type.Structure")) == 2
    results = [
        ("kann", "ModalVerb"),
        ("muss", "ModalVerb")
    ]     
    assert_annotations(
        expected=results,
        annotations=cas.select("org.lift.type.Structure"),
        key_attr="get_covered_text",
        value_attr="name"
    )

def test_easy_words_annotator(cas_en_simple):

    SE_EasyWordAnnotator("en").process(cas_en_simple)

    assert len(cas_en_simple.select("org.lift.type.EasyWord")) == 7

def test_easy_words_annotator_unsupported_language():
    with pytest.raises(UnsupportedLanguageError) as excinfo:
        SE_EasyWordAnnotator("de")
    
    assert " language 'de' is not supported" in str(excinfo.value)

def test_list_reader():
    dict_txt = Path(__file__).parent / "data" / "dict_de.txt"
    dict_zip = Path(__file__).parent / "data" / "dict_de.zip"
    dict_gz = Path(__file__).parent / "data" / "dict_de.gz"

    reader_txt = SEL_ListReader(dict_txt)
    reader_zip = SEL_ListReader(dict_zip)
    reader_gz = SEL_ListReader(dict_gz)

    assert reader_txt.read_list() == {'Test', 'ist', 'ein', 'Das'}
    assert reader_zip.read_list() == {'Test', 'ist', 'ein', 'Das'}
    assert reader_gz.read_list() == {'Test', 'ist', 'ein', 'Das'}

def test_oov_annotator():
    ts = load_lift_typesystem()
    tokens = ["Das", "iste", "einex", "Biespeil", "fürr", "Texxt", "mit", "viehle", "Feler", "."]
    lemmas = ["Das", "iste", "einex", "Biespeil", "fürr", "Texxt", "mit", "viehle", "Feler", "."]
    pos_tags = ["ART", "VVFIN", "ART", "NN", "APPR", "NN", "APPR", "PIAT", "NN", "$."]
    cas = construct_cas(ts, tokens, lemmas, pos_tags)

    SE_OOV_Annotator("de").process(cas)

    assert len(cas.select("org.lift.type.Structure")) == 7

def test_oov_extra_known_tokens():
    ts = load_lift_typesystem()
    tokens = ["Das", "iste", "Texxt", "."]
    cas = construct_cas(ts, tokens, tokens, ["ART", "VVFIN", "NN", "$."])

    SE_OOV_Annotator("de", extra_known_tokens=["TEXXT"]).process(cas)

    assert [s.get_covered_text() for s in cas.select("org.lift.type.Structure")] == ["iste"]

def test_oov_case_sensitive_sentence_start():
    ts = load_lift_typesystem()
    tokens = ["Mit", "Mit", "Haus", "haus", "Texxt", "."]
    cas = construct_cas(ts, tokens, tokens, ["APPR", "APPR", "NN", "NN", "NN", "$."])
    S = ts.get_type(T_SENT)
    cas.add(S(begin=0, end=len(cas.sofa_string)))

    SE_OOV_Annotator("de", case_sensitive=True).process(cas)

    # Only the first "Mit" is at the start of a sentence
    assert [s.get_covered_text() for s in cas.select("org.lift.type.Structure")] == ["Mit", "haus", "Texxt"]
    assert cas.select("org.lift.type.Structure")[0].begin > 0

def test_list_is_read_once_and_shared():
    first = SE_FiniteVerbAnnotator("de").read_list()
    assert SE_FiniteVerbAnnotator("de").read_list() is first
    assert SE_FiniteVerbAnnotator("en").read_list() != first

def test_changed_list_is_read_again(tmp_path):
    path = tmp_path / "words.txt"
    path.write_text("Eins\n\n Zwei \n", encoding="utf-8")
    reader = SEL_ListReader(path)
    assert reader.read_list() == {"Eins", "Zwei"}
    assert reader.read_list(lowercase=True) == {"eins", "zwei"}

    path.write_text("Drei\n", encoding="utf-8")
    os.utime(path, ns=(0, 0))
    assert reader.read_list() == {"Drei"}

@pytest.mark.parametrize("annotator", [SE_FiniteVerbAnnotator, SE_ModalVerbAnnotator, SE_EasyWordAnnotator, SE_OOV_Annotator])
def test_unsupported_language(annotator):
    with pytest.raises(UnsupportedLanguageError):
        annotator("xy")

def _create_cas(tokens, pos_tags, language):
    cas = construct_cas(load_lift_typesystem(), tokens, tokens, pos_tags)
    if language:
        cas.document_language = language
    return cas

def test_language_is_taken_from_each_document():
    annotator = SE_FiniteVerbAnnotator(method="tags")
    documents = [
        (["Ich", "bin"], ["PPER", "VAFIN"], "de"),
        (["He", "runs"], ["PRP", "VBZ"], "en"),
        (["Sie", "sehen"], ["PPER", "VVFIN"], "de"),
    ]
    found = []
    for document in documents:
        cas = _create_cas(*document)
        annotator.process(cas)
        found += [s.get_covered_text() for s in cas.select("org.lift.type.Structure")]
    assert found == ["bin", "runs", "sehen"]

@pytest.mark.parametrize("language", [None, "x-unspecified"])
def test_document_without_language(language):
    cas = _create_cas(["Ich", "bin"], ["PPER", "VAFIN"], language)
    with pytest.raises(ValueError, match="document has no language"):
        SE_FiniteVerbAnnotator().process(cas)

def test_document_with_unsupported_language():
    cas = _create_cas(["Ben", "geldim"], ["Pers", "Verb"], "tr")
    with pytest.raises(UnsupportedLanguageError, match="'tr'"):
        SE_FiniteVerbAnnotator().process(cas)


def _marked(name, **arguments):
    cas = load_saved(name)
    SE_FiniteVerbAnnotator(**arguments).process(cas)
    return [s.get_covered_text() for s in cas.select("org.lift.type.Structure")]


@pytest.mark.parametrize("name, expected", [
    ("de_example", ["bin", "sehe"]), ("en_noun_phrases", ["buys"]), ("fr_noun_phrases", ["achète"]),
])
def test_finite_verbs_from_morphology(name, expected):
    assert _marked(name) == expected


def test_finite_verbs_from_list():
    assert _marked("de_example", method="tags") == ["bin", "sehe"]
    with pytest.raises(UnsupportedLanguageError, match="no list for language 'fr'"):
        _marked("fr_noun_phrases", method="tags")
    with pytest.raises(UnsupportedLanguageError, match="no list for language 'fr'"):
        SE_FiniteVerbAnnotator("fr", method="tags")
    with pytest.raises(ValueError, match="Unknown method 'lists'"):
        SE_FiniteVerbAnnotator(method="lists")


def test_finite_verbs_from_list_of_words():
    assert _marked("de_example", method="words") == ["bin"]  # "sehe" is not in the list
    cas = _create_cas("Haben wir Zeit ? Ja , HAT er gesagt .".split(), ["X"] * 11, "de")
    SE_FiniteVerbAnnotator(method="words").process(cas)
    assert [s.get_covered_text() for s in cas.select("org.lift.type.Structure")] == ["HAT"]
    with pytest.raises(UnsupportedLanguageError, match="no list for language 'sl'"):
        SE_FiniteVerbAnnotator("sl", method="words")


@pytest.mark.parametrize("language", ["de", "en"])
def test_list_of_finite_verbs_has_no_other_forms(language):
    words = SE_FiniteVerbAnnotator(language, method="words").read_list()
    others = {"de": {"sein", "haben", "werden", "können", "müssen", "sollen", "wollen", "dürfen", "mögen", "gewesen", "worden"},
              "en": {"be", "been", "have", "do", "'s"}}
    assert words and not words & others[language]


def test_own_entries():
    assert _marked("de_example", method="words", entries=["Sehe", "gut"]) == ["sehe", "gut"]
    assert _marked("de_example", language="de", method="tags", entries=["VVFIN"]) == ["sehe"]
    assert _marked("de_example", method="words", entries=[]) == []
    assert _marked("fr_noun_phrases", method="words", entries=["achète"]) == ["achète"]
    cas = load_saved("de_example")
    SE_AuxiliaryVerbAnnotator(entries=["Ist", "BIN"]).process(cas)
    assert [s.get_covered_text() for s in cas.select("org.lift.type.Structure")] == ["bin"]
    with pytest.raises(ValueError, match="only be used with"):
        SE_FiniteVerbAnnotator(entries=["ist"])
    with pytest.raises(TypeError, match="has to be a list"):
        SE_AuxiliaryVerbAnnotator(entries="ist")


def test_finite_verbs_need_morphology():
    """Without it, the result would be wrong, not empty."""
    with pytest.raises(ValueError, match="no morphological features.*method='tags'"):
        SE_FiniteVerbAnnotator().process(_create_cas(["Ich", "bin"], ["PPER", "VAFIN"], "de"))
    empty = _create_cas([], [], "de")
    SE_FiniteVerbAnnotator().process(empty)
    assert not empty.select("org.lift.type.Structure")

def test_read_list_without_language():
    with pytest.raises(ValueError, match="read_list_for"):
        SE_FiniteVerbAnnotator().read_list()

@pytest.mark.requires_models
def test_language_is_set_by_preprocessor():
    annotator = SE_FiniteVerbAnnotator()
    found = []
    for language, text in (("de", "Ich bin hier."), ("en", "He runs home.")):
        cas = Spacy_Preprocessor(language).run(text)
        annotator.process(cas)
        found += [s.get_covered_text() for s in cas.select("org.lift.type.Structure")]
    assert found == ["bin", "runs"]


@pytest.mark.parametrize("language, text, expected", [
    ("de", "Das ist ein Test . Wir haben es getestet . Hat er ein Auto ?", ["ist", "haben", "Hat"]),
    ("en", "This is a test . We have tested it . Were they here ?", ["is", "have", "Were"]),
    ("de", "Er wird kommen . Es ist gut geworden . Das kann wahr sein .", ["wird", "ist", "geworden", "sein"]),
    ("en", "I 'm here . Do they know Anna 's dog ? I 'd like it done .", ["'m", "Do", "done"]),
])
def test_auxiliary_verbs_annotator(language, text, expected):
    tokens = text.split()
    for annotator in (SE_AuxiliaryVerbAnnotator(language), SE_AuxiliaryVerbAnnotator()):
        cas = construct_cas(load_lift_typesystem(), tokens, tokens, ["X"] * len(tokens))
        cas.document_language = language
        annotator.process(cas)
        assert [(s.get_covered_text(), s.name) for s in cas.select("org.lift.type.Structure")] == [
            (word, "AuxiliaryVerb") for word in expected
        ]
