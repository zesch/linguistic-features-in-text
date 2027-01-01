import pytest

from py_lift.annotators import api, misc, pos, spelling, vocabulary
from py_lift.utils import core


@pytest.mark.parametrize("module, name", [
    (pos, "SE_CoarsePosTagAnnotator"),
    (spelling, "SE_RWSE_Annotator"),
    (spelling, "SE_SpellErrorAnnotator"),
    (vocabulary, "SE_AbstractnessAnnotator"),
    (vocabulary, "SE_EvpCefrAnnotator"),
])
def test_old_imports_still_work(module, name):
    assert getattr(misc, name) is getattr(module, name)


def test_wrong_typesystem_raises_the_same_error_everywhere():
    assert api.TypeSystemMismatchError is core.TypeSystemMismatchError
