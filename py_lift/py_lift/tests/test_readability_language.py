import logging

import pytest

from py_lift.dkpro import T_FEATURE
from py_lift.readability import FE_TextstatFleschIndex
from py_lift.tests.saved_input import load_saved


@pytest.mark.parametrize("document_language, warning", [
    ("de", True), ("en", False), ("en-US", False), ("x-unspecified", False), (None, False),
])
def test_warning_for_another_language(document_language, warning, caplog):
    cas = load_saved("en_noun_phrases")
    cas.document_language = document_language
    with caplog.at_level(logging.WARNING):
        FE_TextstatFleschIndex("en").extract(cas)
    assert ("the document is in" in caplog.text) == warning
    assert len(cas.select(T_FEATURE)) == 1
