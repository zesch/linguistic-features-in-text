"""
Runs everything that LiFT offers for a text, and describes the results for the page.

Annotators and features are found by their labels, see `py_lift.catalog`, so new ones appear without changes here.
"""
import importlib
import inspect
import json
import logging
import math
import pkgutil
import time
from functools import lru_cache
from typing import Iterator, List

from cas_visualizer import DependencyVisualizer
from cassis import Cas

import py_lift.annotators
from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.annotators.spelling import SE_SpellErrorAnnotator
from py_lift.annotators.vocabulary import SE_AbstractnessAnnotator, SE_EvpCefrAnnotator
from py_lift.catalog import languages_of, name_for_counting, requirements_of
from py_lift.dkpro import T_FEATURE, T_LEMMA, T_NOUN_CHUNK, T_POS, T_SENT, T_STRUCTURE, T_TOKEN
from py_lift.downloads import available_downloads
from py_lift.extractors import (
    FEL_AnnotationCounter,
    FEL_BaseExtractor,
    FEL_FeatureValueCounter,
    FEL_Length,
    FEL_Min_Max_Mean,
)
from py_lift.preprocessing import Spacy_Preprocessor
from py_lift.syntax import FE_CasToTree
from py_lift.utils.tree import fast_udapi
from py_lift.workbench.display import spans_as_html

logger = logging.getLogger(__name__)

ANNOTATOR_MODULES = [f"py_lift.annotators.{m.name}" for m in pkgutil.iter_modules(py_lift.annotators.__path__)]
FEATURE_MODULES = ["py_lift.extractors", "py_lift.extractors_specific", "py_lift.readability", "py_lift.syntax"]

# These take much longer than the others, so their results come last
SLOW = (SE_SpellErrorAnnotator, FE_CasToTree)

NUMERIC = {f"uima.cas.{name}" for name in ("Integer", "Long", "Float", "Double")}

# What the preprocessing finds: name, description, type, attribute to show
PREPROCESSING = [
    ("Sentences", "Where the sentences begin and end.", T_SENT, None),
    ("Tokens", "Words and punctuation marks.", T_TOKEN, None),
    ("Parts of speech", "Tag of each token, in the tagset of the language.", T_POS, "PosValue"),
    ("Lemmas", "Basic form of each token.", T_LEMMA, "value"),
    ("Noun phrases", "Nouns with the words that belong to them.", T_NOUN_CHUNK, None),
]


def _classes(modules: List[str], prefix: str) -> List[type]:
    return [
        cls
        for name in modules
        for cls in vars(importlib.import_module(name)).values()
        if inspect.isclass(cls) and cls.__module__ == name and cls.__name__.startswith(prefix)
    ]


@lru_cache(maxsize=None)
def annotator_classes() -> List[type]:
    return _classes(ANNOTATOR_MODULES, "SE_")


@lru_cache(maxsize=None)
def feature_classes() -> List[type]:
    return _classes(FEATURE_MODULES, "FE_")


@lru_cache(maxsize=None)
def _preprocessor(language: str) -> Spacy_Preprocessor:
    return Spacy_Preprocessor(language)


@lru_cache(maxsize=None)
def _annotator(cls: type) -> SEL_BaseAnnotator:
    # Kept, because some annotators load dictionaries. They use the language of each document.
    return cls()


def _description(cls: type) -> str:
    text = inspect.cleandoc(cls.__doc__ or "").split("\n\n")[0]
    return " ".join(text.split()).replace("`", "")


def why_not(cls: type, language: str) -> str:
    """Return why an annotator or a feature cannot be used for a text in this language, or '' if it can."""
    languages = languages_of(cls)
    if languages and language not in languages:
        return "language"
    for needed in (cls, *getattr(cls, "needs", ())):
        if needed is SE_AbstractnessAnnotator:
            name = needed.RATINGS[language][0]
            if not available_downloads()[name].path.is_file():
                return f"Needs a list that is downloaded with: python -m py_lift.downloads {name}"
        elif needed is SE_EvpCefrAnnotator:
            try:
                _annotator(needed)
            except FileNotFoundError:
                return f"Needs {requirements_of(needed)[0]}"
        elif getattr(needed, "requires", ""):
            return f"Needs {needed.requires}".replace("`", "")
    return ""


def _annotator_code(cls: type) -> str:
    return f"from {cls.__module__} import {cls.__name__}\n\n{cls.__name__}().process(cas)"


def _feature_code(cls: type, language: str) -> str:
    imports = [f"from {c.__module__} import {c.__name__}" for c in (*getattr(cls, "needs", ()), cls)]
    calls = [f"{c.__name__}().process(cas)" for c in getattr(cls, "needs", ())]
    if cls is FE_CasToTree:
        calls.append(f'{cls.__name__}("_InitialView", cas.typesystem, "{language}", False).extract(cas)')
    else:
        calls.append(f"{cls.__name__}().extract(cas)")
    return "\n".join(imports) + "\n\n" + "\n".join(calls)


def plan(language: str) -> dict:
    """Describe everything that LiFT offers, before anything is calculated."""
    annotators = [
        {
            "id": cls.__name__, "label": cls.label, "topic": cls.topic, "description": _description(cls),
            "languages": sorted(languages_of(cls)), "unavailable": why_not(cls, language), "code": _annotator_code(cls),
        }
        for cls in annotator_classes()
    ]
    basics = [
        {"id": label, "label": label, "topic": "", "description": text, "languages": [], "unavailable": "", "code": ""}
        for label, text, _, _ in PREPROCESSING
    ]
    basics.append({
        "id": "Dependencies", "label": "Dependencies", "topic": "", "languages": [], "unavailable": "", "code": "",
        "description": "How the words of a sentence depend on each other.",
    })

    features = []
    for cls in feature_classes():
        common = {
            "languages": sorted(languages_of(cls)), "unavailable": why_not(cls, language),
            "needs": [needed.__name__ for needed in getattr(cls, "needs", ())], "code": _feature_code(cls, language),
        }
        if hasattr(cls, "features"):  # one class that calculates many features
            features += [
                {"id": info.name, "label": info.name.replace("_", " "), "topic": info.topic,
                 "description": info.description.replace("`", ""), **common}
                for info in cls.features
            ]
        else:
            features.append({
                "id": cls.__name__, "label": cls.label, "topic": cls.topic, "description": _description(cls), **common,
            })
    return {"kind": "plan", "language": language, "annotators": basics + annotators, "features": features}


def analyse(text: str, language: str) -> Iterator[dict]:
    """
    Run all annotators and features. Every result is returned as soon as it is there.

    The results have a 'kind': first the 'plan', then 'found' for annotators, 'values' for features, and
    'countable' and 'numbers' for what can be counted in features of one's own. 'done' comes last.
    """
    start = time.perf_counter()
    cas = _preprocessor(language).run(text)
    yield plan(language)
    yield from _basics(cas)

    annotators = [cls for cls in annotator_classes() if not why_not(cls, language)]
    features = [cls for cls in feature_classes() if not why_not(cls, language)]

    def is_slow(cls):
        return cls in SLOW or any(needed in SLOW for needed in getattr(cls, "needs", ()))

    for slow in (False, True):
        for cls in annotators:
            if is_slow(cls) == slow:
                yield from _find(cls, cas, text, language)
        # The syntax features take longest
        for cls in sorted((c for c in features if is_slow(c) == slow), key=lambda c: c in SLOW):
            yield from _calculate(cls, cas, language)
    yield {"kind": "done", "seconds": round(time.perf_counter() - start, 2)}


def _basics(cas: Cas) -> Iterator[dict]:
    for label, _, type_name, attribute in PREPROCESSING:
        annotations = cas.select(type_name)
        yield _found(label, cas, annotations, attribute)
        if annotations and type_name in (T_SENT, T_TOKEN, T_NOUN_CHUNK):
            yield _countable(label, label, cas, name_for_counting(type_name))
    html = DependencyVisualizer(strict=False).build(cas).to_html()
    yield {"kind": "found", "id": "Dependencies", "number": None, "html": html}

    for tag in sorted({pos.PosValue for pos in cas.select(T_POS) if pos.PosValue}):
        yield _countable(tag, "Parts of speech", cas, T_POS, "PosValue", tag)
    yield from _numbers("Length of the tokens", "Tokens", cas, FEL_Length("Token"), 'FEL_Length("Token")')


def _find(cls: type, cas: Cas, text: str, language: str) -> Iterator[dict]:
    replaces_tags = T_POS in cls.creates
    if replaces_tags:
        # Other annotators need the original tags, so it gets a document of its own
        cas = _preprocessor(language).run(text)
    before = {id(annotation): annotation for annotation in cas.select_all_annotations()}
    try:
        _annotator(cls).process(cas)
    except Exception as error:  # one problem must not hide the other results
        logger.exception("%s failed", cls.__name__)
        yield {"kind": "failed", "id": cls.__name__, "message": str(error)}
        return

    # Other types only belong to the first one, such as the suggestions for spelling errors
    type_name, attributes = next(iter(cls.creates.items()))
    new = [
        annotation for annotation in cas.select_all_annotations()
        if id(annotation) not in before and type_name in (annotation.type.name, annotation.type.supertype.name)
    ]
    yield _found(cls.__name__, cas, new, next(iter(attributes), None))
    if not new or replaces_tags:
        return

    short = name_for_counting(type_name)
    types = {feature.name: feature.rangeType.name for feature in cas.typesystem.get_type(type_name).all_features}
    numeric = [attribute for attribute in attributes if types[attribute] in NUMERIC]
    for attribute in numeric:
        extractor = FEL_Min_Max_Mean(short, attribute)
        yield from _numbers(cls.label, cls.__name__, cas, extractor, f'FEL_Min_Max_Mean("{short}", "{attribute}")')
    if type_name == T_STRUCTURE:
        yield _countable(cls.label, cls.__name__, cas, short, "name", cls.STRUCTURE_NAME)
    elif not numeric:  # with a number, nearly every word is annotated, so counting them says nothing
        yield _countable(cls.label, cls.__name__, cas, short)


def _found(key: str, cas: Cas, annotations: list, attribute) -> dict:
    return {"kind": "found", "id": key, "number": len(annotations), "html": spans_as_html(cas, annotations, attribute)}


def _countable(label: str, source: str, cas: Cas, *arguments: str) -> dict:
    """Something that can be counted: all annotations of a type, or those with a value of an attribute."""
    counter = FEL_AnnotationCounter if len(arguments) == 1 else FEL_FeatureValueCounter
    code = f"{counter.__name__}({', '.join(json.dumps(a, ensure_ascii=False) for a in arguments)})"
    return {"kind": "countable", "label": label, "source": source, "number": counter(*arguments).count(cas), "code": code}


def _numbers(label: str, source: str, cas: Cas, extractor: FEL_BaseExtractor, code: str) -> Iterator[dict]:
    values = _new_values(extractor, cas)
    if values:
        yield {"kind": "numbers", "label": label, "source": source, "values": dict(values), "code": code}


def _calculate(cls: type, cas: Cas, language: str) -> Iterator[dict]:
    try:
        extractor = cls("_InitialView", cas.typesystem, language, False) if cls is FE_CasToTree else cls()
        with fast_udapi():  # the syntax features read one sentence after the other
            values = _new_values(extractor, cas)
    except Exception as error:
        logger.exception("%s failed", cls.__name__)
        for key in [info.name for info in cls.features] if hasattr(cls, "features") else [cls.__name__]:
            yield {"kind": "failed", "id": key, "message": str(error)}
        return
    if hasattr(cls, "features"):
        values = dict(values)
        for info in cls.features:
            yield {"kind": "values", "id": info.name, "values": [["", values[info.name]]] if info.name in values else []}
    else:
        yield {"kind": "values", "id": cls.__name__, "values": values}


def _new_values(extractor: FEL_BaseExtractor, cas: Cas) -> List[list]:
    """Run a feature extractor and return the names and values. The document stays as it was."""
    before = {id(feature): feature for feature in cas.select(T_FEATURE)}
    extractor.extract(cas)
    new = [feature for feature in cas.select(T_FEATURE) if id(feature) not in before]
    for feature in new:
        cas.remove(feature)
    names = [feature.name for feature in new]
    if not hasattr(extractor, "features"):
        names = _short_names(names)
    # JSON has no infinite numbers
    values = [float(feature.value) for feature in new]
    return [[name, value if math.isfinite(value) else None] for name, value in zip(names, values)]


def _short_names(names: List[str]) -> List[str]:
    """Leave out what all names have in common, such as 'Token_length_' in 'Token_length_min' and 'Token_length_max'."""
    parts = [name.split("_") for name in names]
    if len(parts) == 1:
        return [""]
    while parts and len({p[0] for p in parts}) == 1:
        parts = [p[1:] for p in parts]
    while parts and len({p[-1] for p in parts}) == 1:
        parts = [p[:-1] for p in parts]
    return [" ".join(p) for p in parts]
