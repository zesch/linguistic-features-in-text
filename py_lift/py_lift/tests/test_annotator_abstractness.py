
import pytest
from py_lift.utils.core import load_lift_typesystem
from py_lift.tests.util import construct_cas, assert_annotations
from cassis import Cas
from py_lift.annotators.vocabulary import SE_AbstractnessAnnotator

@pytest.mark.requires_downloads
def test_abstractness_annotator(downloads):
    ts = load_lift_typesystem()

    tokens = ["Demokratie", "ist", "eher", "abstrakt", ".", "Leben", "ist", "konkret", "."]
    lemmas = ["Demokratie", "sein", "eher", "abstrakt", ".", "Leben", "sein", "konkret", "."]
    pos_tags = ["NN", "AUX", "ADV", "ADJ", "PUNCT", "NN", "AUX", "ADJ", "PUNCT"]

    cas = construct_cas(ts, tokens, lemmas, pos_tags)

    SE_AbstractnessAnnotator("de").process(cas)

    # TODO why are double values returned as strings?
    results = [
        ("Demokratie", "4.036"),
        ("ist", "3.731"),
        ("eher", "2.502"),
        ("abstrakt", "3.181"),
        ("ist", "3.731"),
        ("konkret", "2.848")
    ]    
    
    assert_annotations(
        expected=results,
        annotations=cas.select("org.lift.type.AbstractnessConcreteness"),
        key_attr="get_covered_text",
        value_attr="value"
    )


@pytest.mark.requires_downloads
def test_english_ratings(downloads):
    cas = construct_cas(load_lift_typesystem(), ["Houses", "love"], ["house", "love"], ["NNS", "NN"])
    SE_AbstractnessAnnotator("en").process(cas)
    assert_annotations([("Houses", "8.179"), ("love", "0.39")], cas.select("org.lift.type.AbstractnessConcreteness"), "get_covered_text", "value")
