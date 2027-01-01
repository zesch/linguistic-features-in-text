from importlib.resources import files as resource_files

import pytest
from cassis import load_cas_from_xmi

from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.annotators.lists import SE_FiniteVerbAnnotator
from py_lift.annotators.misc import SE_CoarsePosTagAnnotator, SE_SpellErrorAnnotator
from py_lift.annotators.phonetic import SE_PhoneticAnnotator
from py_lift.annotators.tree import SE_TreeStructureAnnotator
from py_lift.dkpro import T_FEATURE, T_POS, T_STRUCTURE, T_TOKEN
from py_lift.extractors import (
    FE_AverageTokenLength, FE_MATTR, FE_TokensPerSentence, FEL_AnnotationCounter, FEL_AnnotationRatio,
    FEL_FeatureValueCounter,
)
from py_lift.extractors_specific import FE_FreqBandRatios
from py_lift.readability import FE_TextstatFleschIndex
from py_lift.syntax import FE_CasToTree
from py_lift.tests.saved_input import load_saved
from py_lift.utils.core import load_lift_typesystem
from py_lift.utils.duplicates import skip_existing


def content(cas):
    """All annotations as text, which shows their type and all values."""
    return sorted(str(fs) for fs in cas.select_all_fs())


def reloaded(cas):
    return load_cas_from_xmi(cas.to_xmi(), typesystem=load_lift_typesystem())


def syntax(cas, method):
    extractor = FE_CasToTree("_InitialView", cas.typesystem, "de", False)
    return extractor.extract(cas) if method == "extract" else extractor.annotate(cas, "de")


RUNS = {
    "finite verbs": lambda cas: SE_FiniteVerbAnnotator("de").process(cas),
    "frequency": lambda cas: SE_TokenZipfFrequency("de").process(cas),
    "phonetic": lambda cas: SE_PhoneticAnnotator("de").process(cas),
    "trees": lambda cas: SE_TreeStructureAnnotator().process(cas),
    # Refers to other annotations
    "spelling": lambda cas: SE_SpellErrorAnnotator("de").process(cas),
    # Replaces its own input
    "coarse pos": lambda cas: SE_CoarsePosTagAnnotator("de", "de-stts-pos").process(cas),
    "coarse pos, keep old": lambda cas: SE_CoarsePosTagAnnotator("de", "de-stts-pos", remove_old=False).process(cas),
    "counter": lambda cas: FEL_AnnotationCounter("Token").extract(cas),
    "ratio": lambda cas: FE_TokensPerSentence().extract(cas),
    "length": lambda cas: FE_AverageTokenLength().extract(cas),
    "mattr": lambda cas: FE_MATTR().extract(cas),
    "frequency bands": lambda cas: SE_TokenZipfFrequency("de").process(cas) and FE_FreqBandRatios().extract(cas),
    "readability": lambda cas: FE_TextstatFleschIndex("de").extract(cas),
    "syntax features": lambda cas: syntax(cas, "extract"),
    "syntax structures": lambda cas: syntax(cas, "annotate"),
}


# The text must contain what the annotator looks for. Default: de_spelling_errors
TEXTS = {"finite verbs": "de_two_sentences", "syntax structures": "de_two_sentences"}


@pytest.mark.parametrize("save", [False, True], ids=["in memory", "saved"])
@pytest.mark.parametrize("name", RUNS)
def test_second_run_changes_nothing(name, save, caplog):
    cas = load_saved(TEXTS.get(name, "de_spelling_errors"))
    before = content(cas)
    RUNS[name](cas)
    if save:
        cas = reloaded(cas)
    first = content(cas)
    assert first != before
    caplog.clear()
    RUNS[name](cas)
    assert len(content(cas)) == len(first)
    assert content(cas) == first
    assert "already has the feature" not in caplog.text


def test_generic_extractors_add_several_features():
    cas = load_saved("de_two_sentences")
    SE_FiniteVerbAnnotator().process(cas)
    for _ in range(2):
        for name in ("Token", "Sentence", "Lemma"):
            FEL_AnnotationCounter(name).extract(cas)
        verbs = FEL_FeatureValueCounter(T_STRUCTURE, "name", "FiniteVerb")
        for name in ("Token", "Sentence"):
            FEL_AnnotationRatio(verbs, FEL_AnnotationCounter(name)).extract(cas)
    names = [feature.name for feature in cas.select(T_FEATURE)]
    assert len(names) == len(set(names)) == 5


def test_changed_value_is_added_with_a_warning(caplog):
    cas = load_saved("de_two_sentences")
    verbs = FEL_AnnotationCounter(T_STRUCTURE)
    verbs.extract(cas)
    SE_FiniteVerbAnnotator().process(cas)
    assert not caplog.text
    verbs.extract(cas)
    assert [feature.value for feature in cas.select(T_FEATURE)] == [0, 2]
    assert "already has the feature" in caplog.text


def test_other_annotations_are_kept():
    cas = load_saved("de_two_sentences")
    SE_FiniteVerbAnnotator().process(cas)
    found = list(cas.select(T_STRUCTURE))
    Structure = cas.typesystem.get_type(T_STRUCTURE)
    # Same place but another name, and same name but another place
    other = Structure(begin=found[0].begin, end=found[0].end, name="Other")
    manual = Structure(begin=0, end=3, name="FiniteVerb")
    cas.add(other)
    cas.add(manual)
    SE_FiniteVerbAnnotator().process(cas)
    assert {id(s) for s in cas.select(T_STRUCTURE)} == {id(s) for s in [*found, other, manual]}


def test_coarse_tags_are_not_lost():
    cas = load_saved("de_two_sentences")
    for _ in range(3):
        SE_CoarsePosTagAnnotator("de", "de-stts-pos").process(cas)
        assert len(cas.select(T_POS)) == len(cas.select(T_TOKEN))


def test_duplicates_within_one_run_are_kept():
    """Only results of earlier runs are compared, so a run on a new document gives the same as before."""
    cas = load_saved("de_two_sentences")
    Structure = cas.typesystem.get_type(T_STRUCTURE)
    for _ in range(2):
        with skip_existing(cas):
            for _ in range(2):
                cas.add(Structure(begin=0, end=3, name="X"))
    assert len(cas.select(T_STRUCTURE)) == 2


def test_results_in_another_view():
    path = resource_files("py_lift") / "data" / "k002_s04_cas.xmi"
    cas = load_cas_from_xmi(path.read_text(encoding="utf-8"), typesystem=load_lift_typesystem())
    view = cas.get_view("corr")
    for feature in list(view.select(T_FEATURE)):
        view.remove(feature)
    extractor = FE_CasToTree("corr", cas.typesystem, "de", False)
    sizes = []
    for _ in range(2):
        extractor.extract(cas)
        extractor.annotate(cas, "de")
        sizes.append(sum(len(view.get_all_fs()) for view in cas.views))
    assert sizes[0] == sizes[1]
    assert {"LSK", "RSK"} <= {structure.name for structure in view.select(T_STRUCTURE)} | {s.name for s in cas.select(T_STRUCTURE)}
