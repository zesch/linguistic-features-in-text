import gc
import logging

from py_lift.dkpro import T_TREE
from py_lift.annotators.tree import SE_TreeStructureAnnotator
from py_lift.tests.saved_input import load_saved

def test_tree_structure_annotator_german():
    """Test SE_TreeStructureAnnotator with German text."""
    cas = load_saved("de_two_sentences")
    
    annotator = SE_TreeStructureAnnotator()
    annotator.process(cas)
    
    # Check that tree annotations were created for each sentence
    trees = cas.select(T_TREE)
    assert len(trees) == 2
    
    assert hasattr(trees[0], 'maxDepth')
    assert trees[0].maxDepth == 3

    assert hasattr(trees[1], 'maxDepth')
    assert trees[1].maxDepth == 4


def test_trees_are_only_logged_in_debug_mode(capsys, caplog):
    with caplog.at_level(logging.INFO):
        SE_TreeStructureAnnotator().process(load_saved("de_two_sentences"))
    assert "Katze" not in caplog.text

    with caplog.at_level(logging.DEBUG, logger="py_lift.annotators.tree"):
        SE_TreeStructureAnnotator().process(load_saved("de_two_sentences"))
    assert len([r for r in caplog.records if "Dependency tree" in r.getMessage()]) == 2
    assert "Katze NN sb" in caplog.text

    assert capsys.readouterr().out == ""


def test_memory_is_not_cleaned_up_after_every_sentence(monkeypatch):
    # That took most of the time
    calls = []
    monkeypatch.setattr(gc, "collect", lambda *args: calls.append(args))
    assert gc.isenabled()
    SE_TreeStructureAnnotator().process(load_saved("de_two_sentences"))
    assert not calls
    assert gc.isenabled()
