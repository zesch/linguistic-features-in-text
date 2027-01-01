import inspect
import pkgutil
from importlib import import_module

import pytest

import py_lift.annotators
from py_lift import extractors, extractors_specific, readability
from py_lift.annotators.api import SEL_BaseAnnotator, UnsupportedLanguageError
from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.annotators.lists import SE_FiniteVerbAnnotator
from py_lift.annotators.pos import SE_CoarsePosTagAnnotator
from py_lift.annotators.spelling import SE_SpellErrorAnnotator
from py_lift.annotators.vocabulary import SE_AbstractnessAnnotator, SE_EvpCefrAnnotator
from py_lift.annotators.phonetic import SE_PhoneticAnnotator
from py_lift.dkpro import T_ANOMALY, T_FEATURE, T_STRUCTURE
from py_lift.readability import FE_TextstatFleschIndex, FE_TextstatGunningFog
from py_lift.tests.saved_input import load_saved

ANNOTATOR_MODULES = [import_module(f"py_lift.annotators.{module.name}") for module in pkgutil.iter_modules(py_lift.annotators.__path__)]
CLASSES = {
    cls for module in [*ANNOTATOR_MODULES, extractors, extractors_specific, readability]
    for name, cls in vars(module).items() if inspect.isclass(cls) and name.startswith(("SE_", "FE_"))
}


def content(cas):
    return sorted(str(fs) for fs in cas.select_all_fs())


@pytest.fixture
def evp_file(tmp_path):
    path = tmp_path / "evp.csv"
    path.write_text("word,pos,level\nbook,noun,A1\n")
    return path


def test_language_is_always_optional():
    required = {
        cls.__name__ for cls in CLASSES
        if "language" in (parameters := inspect.signature(cls).parameters)
        and parameters["language"].default is inspect.Parameter.empty
    }
    # Needs a model and confusion sets for the language, and does not use the parameter
    assert required == {"SE_RWSE_Annotator"}


@pytest.mark.parametrize("cls", [
    SE_SpellErrorAnnotator, SE_TokenZipfFrequency, SE_FiniteVerbAnnotator, SE_PhoneticAnnotator,
    SE_CoarsePosTagAnnotator, FE_TextstatFleschIndex,
])
@pytest.mark.parametrize("missing", [None, ""])
def test_language_of_the_document_is_used(cls, missing):
    run = "process" if issubclass(cls, SEL_BaseAnnotator) else "extract"
    for name, language in [("de_spelling_errors", "de"), ("de_two_sentences", "de"), ("en_noun_phrases", "en")]:
        if language not in cls.supported_languages:
            continue
        expected, cas = load_saved(name), load_saved(name)
        getattr(cls(language), run)(expected)
        getattr(cls(missing), run)(cas)
        assert content(cas) == content(expected)


def test_one_annotator_for_several_languages():
    annotator, score = SE_SpellErrorAnnotator(), FE_TextstatFleschIndex()
    for name, language in [("de_spelling_errors", "de"), ("en_noun_phrases", "en"), ("de_spelling_errors", "de")]:
        cas = load_saved(name)
        annotator.process(cas)
        score.extract(cas)
        assert bool(cas.select(T_ANOMALY)) == (language == "de")
        assert [feature.name for feature in cas.select(T_FEATURE)] == [f"Readability_Score_FleschReadingEase_{language}"]


def check_error(run, cas, error, match):
    before = content(cas)
    with pytest.raises(error, match=match):
        run(cas)
    assert content(cas) == before


def test_documents_without_language_or_in_another_language(evp_file):
    runs = [cls().process for cls in (SE_SpellErrorAnnotator, SE_TokenZipfFrequency, SE_FiniteVerbAnnotator,
                                      SE_PhoneticAnnotator, SE_CoarsePosTagAnnotator, SE_AbstractnessAnnotator)]
    runs += [SE_EvpCefrAnnotator(evp_file=evp_file).process, FE_TextstatGunningFog().extract]
    for run in runs:
        cas = load_saved("de_two_sentences")
        cas.document_language = None
        check_error(run, cas, ValueError, "the document has no language")
        cas.document_language = "xx"
        check_error(run, cas, UnsupportedLanguageError, "'xx', is not supported")


def test_documents_with_unspecified_language():
    """The language of the annotator counts. Without one, there is an error, as for documents without a language."""
    cas = load_saved("de_two_sentences")
    cas.document_language = "x-unspecified"
    SE_FiniteVerbAnnotator("de").process(cas)
    assert len(cas.select(T_STRUCTURE)) == 2
    with pytest.raises(ValueError, match="the document has no language"):
        SE_FiniteVerbAnnotator().process(cas)


def test_readability_checks_the_language_like_annotators(caplog):
    cas = load_saved("de_two_sentences")
    with pytest.raises(UnsupportedLanguageError, match="the document is in 'de'"):
        FE_TextstatFleschIndex("en", strict=True).extract(cas)
    assert not cas.select(T_FEATURE)
    FE_TextstatFleschIndex("en").extract(cas)
    assert "the document is in 'de'" in caplog.text
    assert FE_TextstatFleschIndex("DE").language == "de"


def test_score_of_a_text_needs_a_language():
    assert FE_TextstatFleschIndex().score("Ein Satz.", language="de") == FE_TextstatFleschIndex("de").score("Ein Satz.")
    with pytest.raises(ValueError, match="'score' needs one"):
        FE_TextstatFleschIndex().score("Ein Satz.")
