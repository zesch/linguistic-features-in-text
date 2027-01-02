"""The label 'creates' of every annotator has to match what it really adds."""
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.annotators.lists import (
    SE_AuxiliaryVerbAnnotator,
    SE_ConnectivesAnnotator,
    SE_EasyWordAnnotator,
    SE_FiniteVerbAnnotator,
    SE_ModalVerbAnnotator,
    SE_NominalizationAnnotator,
)
from py_lift.annotators.spelling import SE_RWSE_Annotator, SE_SpellErrorAnnotator
from py_lift.annotators.pos import SE_CoarsePosTagAnnotator
from py_lift.annotators.stage import SE_StageAnnotator
from py_lift.annotators.vocabulary import SE_AbstractnessAnnotator, SE_EvpCefrAnnotator
from py_lift.catalog import name_for_counting
from py_lift.dkpro import T_FEATURE, T_MORPH_FEATURES, T_POS, T_SENT, T_STRUCTURE
from py_lift.extractors import FEL_AnnotationCounter, FEL_Min_Max_Mean
from py_lift.tests.saved_input import load_saved
from py_lift.tests.stage_fixtures import build_german_ctok_cas
from py_lift.tests.test_catalog import classes
from py_lift.tests.util import construct_cas
from py_lift.utils.core import get_lift_typesystem

TUTORIAL = Path(__file__).parents[3] / "docs" / "tutorial.md"


def words(text, tags=None):
    """Return a document with one sentence."""
    tokens = text.split()
    cas = construct_cas(get_lift_typesystem(), tokens, tokens, tags.split() if tags else ["X"] * len(tokens))
    cas.add(cas.typesystem.get_type(T_SENT)(begin=0, end=len(text)))
    cas.document_language = "de"
    return cas


# Documents in which the annotators find something, if the default does not work
DOCUMENTS = {
    SE_FiniteVerbAnnotator: lambda: load_saved("de_example"),
    SE_AuxiliaryVerbAnnotator: lambda: load_saved("de_example"),
    SE_EasyWordAnnotator: lambda: load_saved("en_noun_phrases"),
    SE_EvpCefrAnnotator: lambda: load_saved("en_noun_phrases"),
    SE_ModalVerbAnnotator: lambda: words("Ich kann schwimmen", "PPER VMFIN VVINF"),
    SE_NominalizationAnnotator: lambda: words("Die Freiheit", "ART NN"),
    SE_ConnectivesAnnotator: lambda: words("Ich bleibe weil es regnet"),
    SE_RWSE_Annotator: lambda: words("Ich sehe glut aus"),
    SE_StageAnnotator: build_german_ctok_cas,
}


@pytest.fixture
def create(tmp_path, monkeypatch):
    """Create an annotator. Resources that are not part of the package are replaced."""

    class Checker:
        def __init__(self, **kwargs):
            pass

        def in_confusion_sets(self, token):
            return token == "glut"

        def correct(self, token, masked_sentence, magnitude):
            return "gut", 1.0, True

    def create(cls):
        if cls is SE_RWSE_Annotator:
            monkeypatch.setitem(sys.modules, "rwse_checker", SimpleNamespace(MASK="[MASK]", RWSE_Checker=Checker))
            return cls(language="de", model_name="unused", confusion_sets=[["gut", "glut"]])
        if cls is SE_EvpCefrAnnotator:
            evp_file = tmp_path / "evp.csv"
            evp_file.write_text("word,pos,level\nbook,noun,1\n", encoding="utf-8")
            return cls(evp_file=evp_file)
        return cls()

    return create


def annotations(cas):
    return {id(a): a for sofa in cas.sofas for a in cas.get_view(sofa.sofaID).select_all_annotations()}


def check(annotator, cas):
    cls = type(annotator)
    before = annotations(cas)
    annotator.process(cas)
    new = [a for key, a in annotations(cas).items() if key not in before]
    assert new

    found = {}
    for annotation in new:
        # A label can name the general type, such as POS for POS_NOUN
        names = [t for t in cls.creates if annotation.type.name == t or annotation.type.supertype.name == t]
        assert names, f"{cls.__name__} adds {annotation.type.name}, which is not in its label"
        filled = {f.name for f in annotation.type.all_features if annotation.get(f.name) is not None}
        found.setdefault(names[0], set()).update(filled - {"begin", "end", "sofa"})
        if names[0] == T_STRUCTURE:
            assert annotation.name == cls.STRUCTURE_NAME
    assert found == {name: set(attributes) for name, attributes in cls.creates.items()}


@pytest.mark.parametrize("cls", [c for c in classes("SE_") if c is not SE_AbstractnessAnnotator], ids=lambda c: c.__name__)
def test_annotators_add_what_their_label_says(cls, create):
    cas = DOCUMENTS.get(cls, lambda: load_saved("de_spelling_errors"))()
    check(create(cls), cas)


@pytest.mark.requires_downloads
def test_abstractness_adds_what_its_label_says(downloads):
    check(SE_AbstractnessAnnotator(), load_saved("de_noun_phrases"))


@pytest.mark.parametrize("cls", classes("SE_"), ids=lambda c: c.__name__)
def test_types_can_be_counted_by_the_documented_name(cls):
    for name in cls.creates:
        assert get_lift_typesystem().get_type(name_for_counting(name)).name == name


def test_full_name_only_if_the_short_one_is_ambiguous():
    assert name_for_counting(T_STRUCTURE) == "Structure"
    assert name_for_counting(T_POS) == T_POS


def test_coarse_tags_can_be_counted():
    cas = load_saved("de_example")
    SE_CoarsePosTagAnnotator().process(cas)
    assert FEL_AnnotationCounter("POS_NOUN").count(cas) == 1
    assert FEL_AnnotationCounter("POS_VERB").count(cas) == 3


@pytest.mark.skipif(not TUTORIAL.exists(), reason="the documentation is only in the repository")
def test_ratio_example_of_the_tutorial():
    section = TUTORIAL.read_text(encoding="utf-8").split("## Count what you need")[1]
    code = re.search(r"```python\n(.*?)```", section, re.DOTALL).group(1)
    cas = words("Das ist einex Beispiel .", "PDS VAFIN ART NN $.")
    cas.add(cas.typesystem.get_type(T_MORPH_FEATURES)(begin=4, end=7, verbForm="Fin"))
    SE_SpellErrorAnnotator().process(cas)
    exec(code, {"cas": cas})

    values = {feature.name: feature.value for feature in cas.select(T_FEATURE)}
    assert values == {
        "Structure_name_finiteverb_FEATURECOUNT_PER_Sentence_COUNT": 1,
        "SpellingAnomaly_COUNT_PER_Token_COUNT": 1 / 5,
    }


def test_numbers_of_annotations_can_be_summarised_with_short_names():
    cas = load_saved("de_example")
    SE_TokenZipfFrequency().process(cas)
    FEL_Min_Max_Mean("Frequency", "value").extract(cas)
    assert {feature.name for feature in cas.select(T_FEATURE)} == {f"Frequency_value_{x}" for x in ("min", "max", "mean")}
