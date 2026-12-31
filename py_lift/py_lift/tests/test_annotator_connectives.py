import pytest
from py_lift.annotators.lists import SE_ConnectivesAnnotator
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_lift_typesystem


@pytest.mark.parametrize("language, text, expected", [
    ("de", "Er kommt , ohne dass sie es weiß , aber nicht ohne Grund . Als wenn !", ["ohne dass", "aber", "Als wenn"]),
    ("en", "On the other hand , it rains . Therefore we stay , regarding the weather .",
     ["On the other hand", "Therefore", "regarding"]),
])
def test_connectives_annotator(language, text, expected):
    tokens = text.split()
    for annotator in (SE_ConnectivesAnnotator(language), SE_ConnectivesAnnotator()):
        cas = construct_cas(load_lift_typesystem(), tokens, tokens, ["X"] * len(tokens))
        cas.document_language = language
        annotator.process(cas)
        assert [(s.get_covered_text(), s.name) for s in cas.select("org.lift.type.Structure")] == [
            (words, "Connectives") for words in expected
        ]
