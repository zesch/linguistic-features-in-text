from py_lift.annotators.pos import SE_CoarsePosTagAnnotator
from py_lift.dkpro import T_POS
from py_lift.tests.saved_input import load_saved
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_lift_typesystem


def test_coarse_postag_annotator():
    cas = load_saved("de_example")
    fine_pos_tags = [pos.PosValue for pos in cas.select(T_POS)]
    assert fine_pos_tags == ['PPER', 'VAFIN', 'ART', 'NN', 'KON', 'VVFIN', 'ADJD', 'PTKVZ', '$.']                                
    
    SE_CoarsePosTagAnnotator("de", "de-stts-pos").process(cas)

    assert len(list(cas.select("de.tudarmstadt.ukp.dkpro.core.api.lexmorph.type.pos.POS_NOUN"))) == 1
    assert len(list(cas.select("de.tudarmstadt.ukp.dkpro.core.api.lexmorph.type.pos.POS_VERB"))) == 3
    assert len(list(cas.select("de.tudarmstadt.ukp.dkpro.core.api.lexmorph.type.pos.POS_X"))) == 0
    assert len(list(cas.select(T_POS))) == 9


def test_unknown_tags_are_kept():
    cas = construct_cas(load_lift_typesystem(), ["Das", "Haus"], ["das", "Haus"], ["NEW_TAG", "NN"])
    SE_CoarsePosTagAnnotator("de", "de-stts-pos").process(cas)
    assert sorted((pos.PosValue, pos.type.name.split(".")[-1]) for pos in cas.select(T_POS)) == [("NEW_TAG", "POS"), ("NN", "POS_NOUN")]
