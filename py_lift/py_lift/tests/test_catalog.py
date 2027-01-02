import importlib
import inspect
import pkgutil

import pytest

import py_lift.annotators
from py_lift.annotators.lists import SE_EasyWordAnnotator, SE_FiniteVerbAnnotator
from py_lift.catalog import TOPICS, FeatureInfo, describes, languages_of, requirements_of
from py_lift.decorators import supported_languages
from py_lift.dkpro import T_FEATURE
from py_lift.extractors import FE_AbstractnessStats, FE_EasyWordRatio, FE_TokenCount
from py_lift.tests.saved_input import load_saved

MODULES = [f"py_lift.annotators.{m.name}" for m in pkgutil.iter_modules(py_lift.annotators.__path__)]
MODULES += ["py_lift.extractors", "py_lift.extractors_specific", "py_lift.readability", "py_lift.syntax"]


def classes(prefix):
    return [
        cls
        for name in MODULES
        for cls in vars(importlib.import_module(name)).values()
        if inspect.isclass(cls) and cls.__module__ == name and cls.__name__.startswith(prefix)
    ]


FEATURES = [cls for cls in classes("FE_") if not hasattr(cls, "features")]


@pytest.mark.parametrize("cls", classes("SE_") + classes("FE_"), ids=lambda cls: cls.__name__)
def test_every_class_has_a_label(cls):
    # In __dict__, as a subclass also has the label of its base class
    assert "topic" in cls.__dict__ or "features" in cls.__dict__, f"Add @describes(...) to {cls.__name__}"
    assert (cls.__doc__ or "").strip()
    if "topic" in cls.__dict__:
        assert cls.label != cls.__name__, f"Add a label to @describes(...) of {cls.__name__}"
    languages_of(cls)


def create(cls, language):
    """Create an annotator or a feature. Some take a language, others do not."""
    parameters = inspect.signature(cls).parameters
    return cls(language=language) if "language" in parameters else cls()


def values(cls, document, annotators):
    cas = load_saved(document)
    for annotator in annotators:
        create(annotator, cas.document_language).process(cas)
    language = cas.document_language
    if languages_of(cls) and language not in languages_of(cls):
        language = min(languages_of(cls))  # readability of other languages: only the text matters
    create(cls, language).extract(cas)
    return {feature.name: feature.value for feature in cas.select(T_FEATURE)}


@pytest.mark.parametrize("cls", [cls for cls in FEATURES if cls is not FE_AbstractnessStats], ids=lambda cls: cls.__name__)
def test_features_work_with_the_annotators_they_need(cls):
    check_needs(cls)


@pytest.mark.requires_downloads
def test_abstractness_works_with_the_annotators_it_needs(downloads):
    check_needs(FE_AbstractnessStats)


def check_needs(cls):
    document = "en_noun_phrases" if cls is FE_EasyWordRatio else "de_spelling_errors"
    if cls is FE_AbstractnessStats:
        document = "de_noun_phrases"

    result = values(cls, document, cls.needs)
    assert any(result.values())
    for left_out in cls.needs:
        others = [annotator for annotator in cls.needs if annotator is not left_out]
        assert values(cls, document, others) != result, f"{cls.__name__} does not need {left_out.__name__}"


def test_languages_are_limited_by_the_annotators():
    assert languages_of(FE_TokenCount) == frozenset()
    assert languages_of(FE_EasyWordRatio) == {"en"}

    @supported_languages("de", "en", "fr")
    @describes("Vocabulary", needs=[SE_FiniteVerbAnnotator])
    class Both:
        pass

    assert languages_of(Both) == {"de", "en"}

    @supported_languages("fr")
    @describes("Vocabulary", needs=[SE_EasyWordAnnotator])
    class Nothing:
        pass

    with pytest.raises(ValueError, match="no language in common"):
        languages_of(Nothing)


def test_requirements_include_those_of_the_annotators():
    assert requirements_of(FE_AbstractnessStats) == ["a download on first use"]
    assert requirements_of(FE_TokenCount) == []


def test_unknown_topics_are_rejected():
    assert "Vocabulary" in TOPICS
    with pytest.raises(ValueError, match="Unknown topic"):
        describes("Vocabluary")
    with pytest.raises(ValueError, match="Unknown topic"):
        FeatureInfo("Name", "Vocabluary", "Description")
