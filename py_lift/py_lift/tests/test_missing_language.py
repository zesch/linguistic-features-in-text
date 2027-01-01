import pytest

from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.annotators.lists import SE_FiniteVerbAnnotator
from py_lift.annotators.misc import SE_SpellErrorAnnotator
from py_lift.dkpro import T_STRUCTURE
from py_lift.tests.saved_input import load_saved


@pytest.mark.parametrize("annotator", [SE_SpellErrorAnnotator, SE_TokenZipfFrequency])
@pytest.mark.parametrize("language", [None, ""])
def test_annotators_that_need_a_language(annotator, language):
    with pytest.raises(ValueError, match=f"language must be set for {annotator.__name__}"):
        annotator(language)


def test_documents_with_unspecified_language():
    """The language of the annotator counts. Without one, there is an error, as for documents without a language."""
    cas = load_saved("de_two_sentences")
    cas.document_language = "x-unspecified"
    SE_FiniteVerbAnnotator("de").process(cas)
    assert len(cas.select(T_STRUCTURE)) == 2
    with pytest.raises(ValueError, match="the document has no language"):
        SE_FiniteVerbAnnotator().process(cas)
