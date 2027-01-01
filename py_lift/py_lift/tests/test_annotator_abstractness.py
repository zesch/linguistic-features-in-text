import sys


import pytest
from py_lift.utils.core import load_lift_typesystem, lookup_values
from py_lift.tests.util import construct_cas, assert_annotations
from cassis import Cas
from py_lift.annotators.misc import SE_AbstractnessAnnotator

def test_abstractness_annotator():
    pytest.importorskip("lift_resources_lists", reason="requires the lift-resources-lists package (not on PyPI)")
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


def test_each_language_uses_its_own_list(tmp_path, monkeypatch):
    """With a small copy of the package, as the real one is not on PyPI."""
    folder = tmp_path / "lift_resources_lists" / "abstractness"
    (folder / "de").mkdir(parents=True)
    (folder / "en").mkdir()
    (tmp_path / "lift_resources_lists" / "__init__.py").touch()
    (folder / "de" / "ratings_lrec16_koeper_ssiw.txt").write_text("Word\tAbstConc\tArou\nhouse\t1.5\t3\n", encoding="utf-8")
    # A quotation mark must not swallow the following lines
    (folder / "en" / "AC_ratings_google3m_koeper_SiW.csv").write_text('WORD\tRATING\n"\t2.0\nhouse\t8.179\n', encoding="utf-8")
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "lift_resources_lists", raising=False)

    for language, rating in (("de", "1.5"), ("en", "8.179")):
        cas = construct_cas(load_lift_typesystem(), ["house"], ["house"], ["NN"])
        SE_AbstractnessAnnotator(language).process(cas)
        assert [a.value for a in cas.select("org.lift.type.AbstractnessConcreteness")] == [rating]
    del sys.modules["lift_resources_lists"]  # other tests must not find the copy


def test_lookup_values(tmp_path):
    path = tmp_path / "ratings.tsv"
    path.write_text('WORD\tOTHER\tRATING\n"\tx\t2.0\nhouse\tx\t8.10\nHouse\tx\t4\nnull\tx\t1\n12\tx\t5\n', encoding="utf-8")
    words = ["house", "house", '"', "null", "12", "unknown"]
    assert lookup_values(path, words, "WORD", "RATING") == {"house": "8.10", '"': "2.0", "null": "1", "12": "5"}
    assert lookup_values(path, [], "WORD", "RATING") == {}


def test_missing_list(tmp_path, monkeypatch):
    (tmp_path / "lift_resources_lists").mkdir()
    (tmp_path / "lift_resources_lists" / "__init__.py").touch()
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "lift_resources_lists", raising=False)
    with pytest.raises(FileNotFoundError, match="Abstractness ratings not found"):
        SE_AbstractnessAnnotator("en")
    del sys.modules["lift_resources_lists"]
