import inspect

import pytest

from py_lift import extractors, extractors_specific, readability
from py_lift.extractors import FEL_BaseExtractor

FEATURES = [
    cls
    for module in (extractors, extractors_specific, readability)
    for cls in vars(module).values()
    if inspect.isclass(cls) and issubclass(cls, FEL_BaseExtractor) and cls.__name__.startswith("FE_") and cls.__module__ == module.__name__
]


@pytest.mark.parametrize("cls", FEATURES, ids=lambda cls: cls.__name__)
def test_every_feature_accepts_strict(cls):
    arguments = {"language": min(cls.supported_languages)} if "language" in inspect.signature(cls).parameters else {}
    assert cls(**arguments, strict=True).strict is True
    assert cls(**arguments).strict is extractors.get_default_extractor_strict()
