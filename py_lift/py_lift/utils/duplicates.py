"""Running an annotator or extractor again must not add the same results a second time, and must update features."""
from contextlib import contextmanager
from functools import wraps
from typing import Iterator

from cassis import Cas
from cassis.typesystem import FeatureStructure

from py_lift.dkpro import T_FEATURE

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


def set_feature(cas: Cas, fs: FeatureStructure) -> None:
    """Add a feature, so that it is the only one with this name. An old value is replaced."""
    remove_features(cas, fs.name)
    cas.add(fs)


def remove_features(cas: Cas, *names: str) -> None:
    """Remove features by name, for example because they cannot be calculated any more."""
    for feature in list(cas.select(T_FEATURE)):
        if feature.name in names:
            cas.remove(feature)


@contextmanager
def skip_existing(cas: Cas) -> Iterator[None]:
    """
    Within this block, annotations that were already in the document before are not added again.

    Only exactly equal annotations count. Annotations with other values or names are kept, and
    nothing that was in the document before is removed. The exception are features: a document has
    only one value for each name, so a new value replaces the old one.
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
                if new[0].type.name == T_FEATURE:
                    names = {fs.name for fs in new}
                    outdated = [fs for fs in existing if fs.name in names]
                else:
                    contents = {_content(fs) for fs in existing}
                    outdated = [fs for fs in new if _content(fs) in contents]
                for fs in outdated:
                    view.remove_fs_from_indexes(fs)


def no_duplicates(method):
    """Decorator for methods with the document as first argument, see `skip_existing`."""
    @wraps(method)
    def wrapper(self, cas: Cas, *args, **kwargs):
        with skip_existing(cas):
            return method(self, cas, *args, **kwargs)
    return wrapper
