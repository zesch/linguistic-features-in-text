import logging

import pytest

from py_lift.annotators.lists import SE_FiniteVerbAnnotator
from py_lift.dkpro import T_POS, T_STRUCTURE
from py_lift.extractors import FEL_FeatureValueCounter
from py_lift.tests.saved_input import load_saved


@pytest.mark.parametrize("type_name", ["Structure", T_STRUCTURE])
def test_warning_for_missing_structures(type_name, caplog):
    cas = load_saved("de_two_sentences")
    SE_FiniteVerbAnnotator("de").process(cas)
    with caplog.at_level(logging.WARNING):
        assert FEL_FeatureValueCounter(type_name, "name", "FiniteVerb").count(cas) == 2
        assert FEL_FeatureValueCounter(T_POS, "PosValue", "XYZ").count(cas) == 0
        assert not caplog.records
        assert FEL_FeatureValueCounter(type_name, "name", "FiniteVerbs").count(cas) == 0
    assert "Structures found: FiniteVerb" in caplog.text
