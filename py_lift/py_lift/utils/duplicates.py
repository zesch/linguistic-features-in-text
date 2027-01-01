"""Running an annotator or extractor again must not add the same results a second time."""
import logging
from contextlib import contextmanager
from functools import wraps
from typing import Iterator

from cassis import Cas
from cassis.typesystem import FeatureStructure

from py_lift.dkpro import T_FEATURE

logger = logging.getLogger(__name__)

_NUMERIC = {f"uima.cas.{name}" for name in ("Byte", "Short", "Integer", "Long", "Float", "Double")}


def _content(value, numeric: bool = False, parents: tuple = ()):
    """Everything that makes an annotation what it is: type, position and all values, but not its internal number."""
    if isinstance(value, FeatureStructure):
        if id(value) in parents:
            return "cycle"
        parents += (id(value),)
        return (value.type.name,) + tuple(
            _content(getattr(value, feature.name, None), feature.rangeType.name in _NUMERIC, parents)
            for feature in value.type.all_features
            if feature.name != "sofa"
        )
    if isinstance(value, (list, tuple)):
        return tuple(_content(element, numeric, parents) for element in value)
    if numeric and value is not None:
        # Numbers may have been added as text, and are only converted when the document is saved and loaded.
        # As text, because 'nan' is not equal to itself.
        try:
            return str(float(value))
        except ValueError:
            pass
    return value


def _warn_if_value_differs(new: FeatureStructure, existing: list) -> None:
    others = [fs.value for fs in existing if fs.name == new.name]
    if others:
        logger.warning(
            "The document already has the feature '%s' with the value %s. It now also has the value %s.",
            new.name, ", ".join(map(str, others)), new.value,
        )


def add_if_new(cas: Cas, fs: FeatureStructure) -> bool:
    """Add an annotation, unless exactly the same one is already in the document."""
    existing = [other for other in cas.select(fs.type) if other.type.name == fs.type.name]
    content = _content(fs)
    if any(_content(other) == content for other in existing):
        return False
    if fs.type.name == T_FEATURE:
        _warn_if_value_differs(fs, existing)
    cas.add(fs)
    return True


@contextmanager
def skip_existing(cas: Cas) -> Iterator[None]:
    """
    Within this block, annotations that were already in the document before are not added again.

    Only exactly equal annotations count. Annotations with other values or names are kept, and
    nothing that was in the document before is removed.
    """
    # The annotations themselves are kept, so that Python cannot use the id of one for another
    before = {id(fs): fs for view in cas.views for fs in view.get_all_fs()}
    try:
        yield
    finally:
        for view in cas.views:
            for fs_of_type in list(view.type_index.values()):
                new = [fs for fs in fs_of_type if id(fs) not in before]
                if not new:
                    continue
                # Not 'before', as the block may have removed some of them to replace them
                existing = [fs for fs in fs_of_type if id(fs) in before]
                contents = {_content(fs) for fs in existing}
                for fs in new:
                    if _content(fs) in contents:
                        view.remove_fs_from_indexes(fs)
                    elif fs.type.name == T_FEATURE:
                        _warn_if_value_differs(fs, existing)


def no_duplicates(method):
    """Decorator for methods with the document as first argument, see `skip_existing`."""
    @wraps(method)
    def wrapper(self, cas: Cas, *args, **kwargs):
        with skip_existing(cas):
            return method(self, cas, *args, **kwargs)
    return wrapper
