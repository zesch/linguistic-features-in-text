from py_lift.annotators.misc import SE_CoarsePosTagAnnotator
from py_lift.dkpro import T_POS
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_lift_typesystem


def test_unknown_tags_are_kept():
    cas = construct_cas(load_lift_typesystem(), ["Das", "Haus"], ["das", "Haus"], ["NEW_TAG", "NN"])
    SE_CoarsePosTagAnnotator("de", "de-stts-pos").process(cas)
    assert sorted((pos.PosValue, pos.type.name.split(".")[-1]) for pos in cas.select(T_POS)) == [("NEW_TAG", "POS"), ("NN", "POS_NOUN")]
