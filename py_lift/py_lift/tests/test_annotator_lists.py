
import os
import re
import pytest
from pathlib import Path
from py_lift.annotators.api import UnsupportedLanguageError
from py_lift.utils.core import load_lift_typesystem
from py_lift.utils.resources import resource_path
from py_lift.tests.util import construct_cas, assert_annotations
from py_lift.tests.lift_fixtures import *
from py_lift.dkpro import T_SENT
from py_lift.preprocessing import Spacy_Preprocessor
from cassis import Cas
from py_lift.annotators.lists import SE_FiniteVerbAnnotator, SE_NominalizationAnnotator, SE_ModalVerbAnnotator, SE_EasyWordAnnotator, SEL_ListReader, SE_OOV_Annotator

def test_finite_verbs_annotator():
    ts = load_lift_typesystem()
    cas = Cas(typesystem=ts)
    cas.sofa_string = "Ich bin ein Beispiel und sehe gut aus."

    tokens = ["Ich", "bin", "ein", "Beispiel", "und", "sehe", "gut", "aus", "."]
    lemmas = ["Ich", "sein", "ein", "Beispiel", "und", "sehen", "gut", "aus", "."]
    pos_tags = ["PPER", "VAFIN", "ART", "NN", "KON", "VVFIN", "ADJD", "PTKVZ", "$."]

    cas = construct_cas(ts, tokens, lemmas, pos_tags)

    SE_FiniteVerbAnnotator("de").process(cas)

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
    annotator = SE_FiniteVerbAnnotator()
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
    cas = _create_cas(["Je", "suis"], ["PRON", "AUX"], "fr")
    with pytest.raises(UnsupportedLanguageError, match="'fr'"):
        SE_FiniteVerbAnnotator().process(cas)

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
