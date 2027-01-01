from pathlib import Path

import pytest

from py_lift import preprocessing
from py_lift.dkpro import T_STRUCTURE
from py_lift.tests.saved_input import load_saved

pytest.importorskip("streamlit", reason="requires the group 'examples'")
pytest.importorskip("cas_visualizer", reason="requires the group 'examples'")
from streamlit.testing.v1 import AppTest

import py_lift

TEXTS = {"Das ist ein Satz. Hier ist noch ein Satz.": "de_two_sentences", "Das ist ein Text mit einem Fehler.": "de_spelling_errors",
         "The old man buys a new book.": "en_noun_phrases"}
DE, DE_OTHER, EN = TEXTS


@pytest.fixture
def app(monkeypatch):
    """The workbench with saved documents instead of a spaCy model."""
    class SavedPreprocessor:
        def __init__(self, language):
            pass

        def run(self, text):
            return load_saved(TEXTS.get(text, "de_example"))

    import streamlit
    streamlit.cache_resource.clear()
    monkeypatch.setattr(preprocessing, "Spacy_Preprocessor", SavedPreprocessor)
    app = AppTest.from_file(str(Path(py_lift.__file__).parent / "workbench.py"), default_timeout=60)
    ok(app.run())
    yield enter(app, DE)
    streamlit.cache_resource.clear()


def enter(app, text):
    app.text_area[0].set_value(text).run()
    return ok(app)


def ok(app):
    assert not app.exception and not app.error, [e.value for e in [*app.exception, *app.error]]
    return app


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    return app


def run_SE(app, name):
    app.selectbox(key="se").set_value(name).run()
    return ok(click(app, "Run SE"))


def run_FEs(app, *names):
    app.multiselect[0].set_value(list(names)).run()
    return ok(click(app, "Run FEs"))


def features(app):
    table = app.dataframe[0].value
    return dict(zip(table["name"], table["value"])) if len(table) else {}


def test_results_of_several_annotators_add_up(app):
    run_SE(app, "SE_FiniteVerbAnnotator")
    run_SE(app, "SE_TokenZipfFrequency")
    cas = app.session_state["cas"]
    assert len(cas.select(T_STRUCTURE)) == 2
    assert cas.select("org.lift.type.Frequency")


def test_features_without_an_annotator_and_again(app):
    for _ in range(2):
        run_FEs(app, "FE_TokenCount", "FE_TextstatFleschIndex")
        assert len(app.dataframe[0].value) == 2
    assert features(app)["Token_COUNT"] == 12


def test_new_text_gives_a_new_document(app):
    run_SE(app, "SE_FiniteVerbAnnotator")
    run_FEs(app, "FE_TokenCount")
    enter(app, DE_OTHER)
    assert not features(app)
    assert not app.session_state["cas"].select(T_STRUCTURE)
    run_FEs(app, "FE_TokenCount")
    assert features(app)["Token_COUNT"] != 12


def test_remove_all_results(app):
    run_SE(app, "SE_FiniteVerbAnnotator")
    ok(click(app, "Remove all results"))
    assert not app.session_state["cas"].select(T_STRUCTURE)


def test_only_classes_for_the_language_are_offered(app):
    german = set(app.selectbox(key="se").options)
    enter(app, EN)
    english = set(app.selectbox(key="se").options)
    assert "SE_ModalVerbAnnotator" in german - english
    assert "SE_EasyWordAnnotator" in english - german
    assert not any(name.startswith("SEL_") for name in german | english)


def test_missing_parameter_is_reported(app):
    app.selectbox(key="se").set_value("SE_RWSE_Annotator").run()
    click(app, "Run SE")
    assert [error.value for error in app.error] == ["Please enter: model_name, confusion_sets"]


@pytest.mark.parametrize("highlight", ["Abstractness", "Frequency", "Spelling", "POS", "Token", "Structure"])
def test_all_types_can_be_shown(app, highlight):
    run_SE(app, "SE_FiniteVerbAnnotator")
    app.selectbox(key="highlight").set_value(highlight).run()
    ok(app)


def test_all_features_run(app):
    run_FEs(app, *app.multiselect[0].options)
