"""
Labels that say what the annotators and features measure, and for which languages they work.

The pages "What can LiFT measure?" and "What works for my language?" of the documentation are made from them.
"""
from dataclasses import dataclass
from typing import FrozenSet, List, Mapping, Optional, Sequence

from py_lift.utils.core import get_lift_typesystem

# Topic -> what it is about. The documentation shows the topics in this order.
TOPICS = {
    "Text length": "How long the text, its sentences and its words are.",
    "Vocabulary": "Which words the text uses: how frequent, easy, abstract or varied they are.",
    "Readability": "How easy the text is to read, according to established formulas.",
    "Word classes": "How often certain kinds of words occur, such as verbs, pronouns or conjunctions.",
    "Sentence structure": "How complex the sentences are, and how their parts are connected.",
    "Verb position": "Where the verbs stand in German sentences.",
    "Spelling": "Which words are misspelled.",
    "Sound": "How words are pronounced.",
}


def _check_topic(topic: str) -> None:
    if topic not in TOPICS:
        raise ValueError(f"Unknown topic '{topic}'. Topics: {', '.join(TOPICS)}")


@dataclass(frozen=True)
class FeatureInfo:
    """Describes one feature of a class that calculates many features."""

    name: str
    topic: str
    description: str

    def __post_init__(self):
        _check_topic(self.topic)


def describes(
    topic: str,
    *,
    label: str = "",
    needs: Sequence[type] = (),
    requires: str = "",
    creates: Optional[Mapping[str, Sequence[str]]] = None,
):
    """
    Class decorator that says what an annotator or a feature is about.

    :param topic: One of ``TOPICS``.
    :param label: Short name for readers who do not know the code, such as "Finite verbs". Default: the name of the class.
    :param needs: Annotators that have to run first.
    :param requires: Anything else that is needed, such as an optional package.
    :param creates: For annotators: the types of the annotations that are added, with the attributes that are filled.
        The name of a ``Structure`` is in the class attribute ``STRUCTURE_NAME``.
    """
    _check_topic(topic)

    def decorator(cls):
        cls.topic = topic
        cls.label = label or cls.__name__
        cls.needs = tuple(needs)
        cls.requires = requires
        cls.creates = {name: tuple(attributes) for name, attributes in (creates or {}).items()}
        return cls

    return decorator


def languages_of(cls: type) -> FrozenSet[str]:
    """
    Return the languages for which the class and all annotators that it needs work.

    An empty set means any language.
    """
    declared = [frozenset(getattr(cls, "supported_languages", ()))]
    declared += [languages_of(annotator) for annotator in getattr(cls, "needs", ())]
    restricted = [languages for languages in declared if languages]
    if not restricted:
        return frozenset()
    common = frozenset.intersection(*restricted)
    if not common:
        raise ValueError(f"{cls.__name__} and the annotators it needs have no language in common.")
    return common


def requirements_of(cls: type) -> List[str]:
    """Return what the class and all annotators that it needs require, apart from annotators."""
    found = [getattr(cls, "requires", "")]
    for annotator in getattr(cls, "needs", ()):
        found += requirements_of(annotator)
    return list(dict.fromkeys(text for text in found if text))


def name_for_counting(type_name: str) -> str:
    """Return the short name of a type, or the full one if several types have the same short name, as for ``POS``."""
    short = type_name.split(".")[-1]
    same = [t.name for t in get_lift_typesystem().get_types() if t.name.split(".")[-1] == short]
    return short if same == [type_name] else type_name
