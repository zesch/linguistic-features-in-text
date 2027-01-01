import sys
from types import SimpleNamespace

import pytest
from cassis.typesystem import TypeNotFoundError
from py_lift.annotators.spelling import SE_SpellErrorAnnotator, SE_RWSE_Annotator
from py_lift.dkpro import T_ANOMALY, T_RWSE
from py_lift.tests.lift_fixtures import *
from py_lift.tests.saved_input import load_saved
from py_lift.tests.util import construct_cas

def test_spelling_annotator_de():
    cas = load_saved("de_spelling_errors")
    SE_SpellErrorAnnotator("de").process(cas)

    for anomaly in cas.select(T_ANOMALY):
        print(f"Anomaly: {anomaly.get_covered_text()}")
        for suggestion in anomaly.suggestions.elements:
            print(f"  Suggestion: {suggestion}")

    # the example has more errors, but the current implementation only detects 4
    assert len(cas.select(T_ANOMALY)) == 4

def test_spelling_annotator_en(cas_en_simple_with_errors):
    SE_SpellErrorAnnotator("en").process(cas_en_simple_with_errors)
    for anomaly in cas_en_simple_with_errors.select(T_ANOMALY):
        t_str = anomaly.get_covered_text()
        assert t_str in ["tast", "smoll"]
        suggestions = anomaly.get('suggestions')
        for element in suggestions.get('elements'):
            replacement = element.get('replacement')
            if t_str == 'tast':
                assert replacement == 'last'
            elif t_str == 'smoll':
                assert replacement == 'small'

def test_spelling_annotator_unknown_language(cas_en_simple):
    with pytest.raises(ValueError):
        SE_SpellErrorAnnotator("xy").process(cas_en_simple)

@pytest.mark.requires_models
def test_rwse():
    pytest.importorskip("rwse_checker", reason="requires the extra 'rwse'")
    ts = load_lift_typesystem()
    cas = Cas(typesystem=ts)
    cas.sofa_string = "Ich bin ein Besenstiel und sehe glut aus."

    tokens = ["Ich", "bin", "ein", "Besenstiel", "und", "sehe", "glut", "aus", "."]
    lemmas = ["Ich", "sein", "ein", "Besenstiel", "und", "sehen", "glut", "aus", "."]
    pos_tags = ["PPER", "VAFIN", "ART", "NN", "KON", "VVFIN", "ADJD", "PTKVZ", "$."]

    cas = construct_cas(ts, tokens, lemmas, pos_tags)
    
    S = ts.get_type(T_SENT)
    cas.add(S(begin=0, end=len(cas.sofa_string)))

    confusion_sets = [["Beispiel","Besenstiel"],["gut","glut"]]
    SE_RWSE_Annotator(language="de", model_name="bert-base-multilingual-uncased", confusion_sets=confusion_sets).process(cas)

    try:
        ts.get_type(T_RWSE)
    except TypeNotFoundError:
        print("RWSE type not found. Creating...")
        ts.create_type(T_RWSE)
        
    assert len(cas.select(T_RWSE)) == 2

def test_rwse_without_optional_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "rwse_checker", None)
    with pytest.raises(ImportError, match=r"lift-linguistic-features-py\[rwse\]"):
        SE_RWSE_Annotator(language="de", model_name="unused", confusion_sets=[["gut", "glut"]])


def test_rwse_uses_only_the_sentence_as_context(monkeypatch):
    contexts = []

    class Checker:
        def __init__(self, **kwargs):
            pass

        def in_confusion_sets(self, token):
            return token == "glut"

        def correct(self, token, masked_sentence, magnitude):
            contexts.append(masked_sentence)
            return "gut", 1.0, True

    monkeypatch.setitem(sys.modules, "rwse_checker", SimpleNamespace(MASK="[MASK]", RWSE_Checker=Checker))
    tokens = "Erster Satz . Ich sehe glut aus . Letzter Satz .".split()
    ts = load_lift_typesystem()
    cas = construct_cas(ts, tokens, tokens, ["X"] * len(tokens))
    for sentence in ("Erster Satz .", "Ich sehe glut aus .", "Letzter Satz ."):
        begin = cas.sofa_string.index(sentence)
        cas.add(ts.get_type(T_SENT)(begin=begin, end=begin + len(sentence)))

    SE_RWSE_Annotator(language="de", model_name="unused", confusion_sets=[["gut", "glut"]]).process(cas)

    assert contexts == ["Ich sehe [MASK] aus ."]
    assert [(error.get_covered_text(), error.suggestion) for error in cas.select(T_RWSE)] == [("glut", "gut")]
