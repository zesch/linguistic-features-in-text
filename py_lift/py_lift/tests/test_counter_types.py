import logging

import pytest
from cassis.typesystem import TypeNotFoundError

from py_lift.extractors import FEL_AnnotationCounter
from py_lift.tests.saved_input import load_saved


def test_unknown_type(caplog):
    cas = load_saved("de_two_sentences")
    with caplog.at_level(logging.WARNING):
        assert FEL_AnnotationCounter("no.such.Type", strict=False).count(cas) == 0
    assert "no.such.Type" in caplog.text
    with pytest.raises(TypeNotFoundError):
        FEL_AnnotationCounter("no.such.Type", strict=True).count(cas)


def test_ambiguous_short_name_is_always_an_error():
    with pytest.raises(TypeNotFoundError, match="Multiple types"):
        FEL_AnnotationCounter("POS", strict=False).count(load_saved("de_two_sentences"))
