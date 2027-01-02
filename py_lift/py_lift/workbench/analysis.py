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
from py_lift.dkpro import T_DEP, T_FEATURE, T_LEMMA, T_MORPH_FEATURES, T_NOUN_CHUNK, T_POS, T_SENT, T_STRUCTURE, T_TOKEN
from py_lift.downloads import available_downloads
from py_lift.extractors import (
    FEL_AnnotationCounter,
    FEL_AnnotationRatio,
    FEL_BaseExtractor,
    FEL_FeatureValueCounter,
    FEL_Length,
    FEL_Min_Max_Mean,
)
from py_lift.preprocessing import Spacy_Preprocessor
from py_lift.readability import FEL_ReadabilityScore
from py_lift.syntax import FE_CasToTree
from py_lift.utils.tree import fast_udapi
from py_lift.workbench.display import views

logger = logging.getLogger(__name__)

ANNOTATOR_MODULES = [f"py_lift.annotators.{m.name}" for m in pkgutil.iter_modules(py_lift.annotators.__path__)]
FEATURE_MODULES = ["py_lift.extractors", "py_lift.extractors_specific", "py_lift.readability", "py_lift.syntax"]

# These take much longer than the others, so their results come last
SLOW = (SE_SpellErrorAnnotator, FE_CasToTree)

# Attributes that can be counted by their value
COUNTABLE = {"uima.cas.String", "uima.cas.Boolean"}
NUMERIC = {f"uima.cas.{name}" for name in ("Integer", "Long", "Float", "Double")}

# What the preprocessing finds: name, description, type, attribute to show
PREPROCESSING = [
    ("Sentences", "Where the sentences begin and end.", T_SENT, None),
    ("Tokens", "Words and punctuation marks.", T_TOKEN, None),
    ("Parts of speech", "Tag of each token, in the tagset of the language. The colors show the coarse tags, which are the same for all languages.", T_POS, "PosValue"),
    ("Lemmas", "Basic form of each token.", T_LEMMA, "value"),
    ("Morphology", "Grammatical features of each token, such as case, number and tense.", T_MORPH_FEATURES, "value"),
    ("Noun phrases", "Nouns with the words that belong to them.", T_NOUN_CHUNK, None),
]
PREPROCESSED = {**{type_name: label for label, _, type_name, _ in PREPROCESSING}, T_DEP: "Dependencies"}

# The generic extractors, which most features inherit from: name and description.
# A feature belongs to the first one that fits.
FAMILIES = {
    FEL_AnnotationCounter: ("Number of annotations", "Counts all annotations of a type."),
    FEL_FeatureValueCounter: ("Number of annotations with a value", "Counts only those with a certain value in one of their attributes."),
    FEL_AnnotationRatio: ("Ratios", "Divides one number by another."),
    FEL_Length: ("Lengths", "Minimum, mean and maximum length of the annotations of a type, in characters."),
    FEL_Min_Max_Mean: ("Values", "Minimum, mean and maximum of a number that the annotations have."),
    FEL_ReadabilityScore: ("Readability scores", "Published formulas. Each one is made for certain languages."),
    FE_CasToTree: ("Syntax", "One extractor calculates all of these from the dependency trees."),
    FEL_BaseExtractor: ("Other features", "These have a calculation of their own."),
}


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


def _generic_code(extractor: FEL_BaseExtractor) -> str:
    """Return the generic extractor that does the same, or '' if the feature has a calculation of its own."""
    def name_for(type_name):
        return name_for_counting(type_name) if "." in type_name else type_name

    if isinstance(extractor, FEL_AnnotationRatio):
        parts = [_generic_code(extractor.counter_dividend), _generic_code(extractor.counter_divisor)]
        return f"FEL_AnnotationRatio({', '.join(parts)})" if all(parts) else ""
    if isinstance(extractor, FEL_AnnotationCounter):
        return f'FEL_AnnotationCounter("{name_for(extractor.type)}"{", unique=True" if extractor.unique else ""})'
    if isinstance(extractor, FEL_FeatureValueCounter):
        return f'FEL_FeatureValueCounter("{name_for(extractor.type)}", "{extractor.feature_path}", {json.dumps(extractor.allowed_feature_values)})'
    if isinstance(extractor, FEL_Length):
        return f'FEL_Length("{name_for(extractor.annotation_type)}")'
    if isinstance(extractor, FEL_Min_Max_Mean):
        return f'FEL_Min_Max_Mean("{name_for(extractor.annotation_type)}", "{extractor.feature_path}")'
    return ""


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
            "family": next(family.__name__ for family in FAMILIES if issubclass(cls, family)), "generic": "",
        }
        if hasattr(cls, "features"):  # one class that calculates many features
            features += [
                {"id": info.name, "label": info.name.replace("_", " "), "topic": info.topic,
                 "description": info.description.replace("`", ""), **common}
                for info in cls.features
            ]
        else:
            features.append({
                "id": cls.__name__, "label": cls.label, "topic": cls.topic, "description": _description(cls),
                **common, "generic": _generic_code(cls()),
            })
    return {"kind": "plan", "language": language, "annotators": basics + annotators, "features": features, "families": [
        {"id": family.__name__, "label": label, "description": text} for family, (label, text) in sorted(
            FAMILIES.items(), key=lambda item: item[0] is FE_CasToTree  # last, because these are many
        )
    ]}


def analyse(text: str, language: str) -> Iterator[dict]:
    """
    Run all annotators and features. Every result is returned as soon as it is there.

    The results have a 'kind': first the 'plan', then 'found' for annotators, 'values' for features, and
    'type' for each type of annotation that can be used in features of one's own. 'done' comes last.
    """
    start = time.perf_counter()
    cas = _preprocessor(language).run(text)
    yield plan(language)
    yield from _basics(cas)
    origins = {}

    annotators = [cls for cls in annotator_classes() if not why_not(cls, language)]
    features = [cls for cls in feature_classes() if not why_not(cls, language)]

    def is_slow(cls):
        return cls in SLOW or any(needed in SLOW for needed in getattr(cls, "needs", ()))

    for slow in (False, True):
        for cls in annotators:
            if is_slow(cls) == slow:
                yield from _find(cls, cas, text, language, origins)
        # The syntax features take longest
        for cls in sorted((c for c in features if is_slow(c) == slow), key=lambda c: c in SLOW):
            yield from _calculate(cls, cas, language)
    yield from _countable_types(cas, origins)
    yield {"kind": "done", "seconds": round(time.perf_counter() - start, 2)}


def _basics(cas: Cas) -> Iterator[dict]:
    for label, _, type_name, attribute in PREPROCESSING:
        # Tokens without morphological features, such as most prepositions, have no value to show
        shown = [a for a in cas.select(type_name) if type_name != T_MORPH_FEATURES or a.value]
        yield _found(label, cas, shown, attribute)
    html = DependencyVisualizer(strict=False).build(cas).to_html()
    yield {"kind": "found", "id": "Dependencies", "number": None, "views": {"tree": html}}


def _find(cls: type, cas: Cas, text: str, language: str, origins: dict) -> Iterator[dict]:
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
    if not replaces_tags:
        origins.update((id(a), cls.__name__) for a in cas.select_all_annotations() if id(a) not in before)


def _found(key: str, cas: Cas, annotations: list, attribute) -> dict:
    return {"kind": "found", "id": key, "number": len(annotations), "views": views(cas, annotations, attribute)}


def _countable_types(cas: Cas, origins: dict) -> Iterator[dict]:
    """
    Describe each type in the document with everything that the generic extractors need, for features of one's own.

    :param origins: The annotator that created an annotation, by the id() of the annotation.
    """
    names = dict.fromkeys([*PREPROCESSED, *(name for cls in annotator_classes() for name in cls.creates)])
    for name in names:
        annotations = [a for a in cas.select(name) if hasattr(a, "begin")]
        if not annotations:
            continue
        short = name_for_counting(name)

        def sources(some):
            return sorted({origins.get(id(a)) or PREPROCESSED[name] for a in some})

        values, numbers = {}, {}
        for attribute in cas.typesystem.get_type(name).all_features:
            if attribute.name in ("begin", "end", "id"):
                continue
            if attribute.rangeType.name in NUMERIC:
                found = _new_values(FEL_Min_Max_Mean(short, attribute.name), cas)
                if found:
                    numbers[attribute.name] = dict(found)
            elif attribute.rangeType.name in COUNTABLE:
                groups = {}
                for annotation in annotations:
                    value = str(annotation.get(attribute.name) or "").strip()
                    if value:  # FEL_FeatureValueCounter ignores the case
                        groups.setdefault(value.lower(), (value, []))[1].append(annotation)
                if groups:
                    values[attribute.name] = [
                        {"value": value, "number": len(some), "sources": sources(some)}
                        for value, some in sorted(groups.values(), key=lambda group: -len(group[1]))
                    ]
        yield {
            "kind": "type", "type": short, "label": name.split(".")[-1], "sources": sources(annotations),
            "number": FEL_AnnotationCounter(short).count(cas), "different": FEL_AnnotationCounter(short, unique=True).count(cas),
            "length": dict(_new_values(FEL_Length(short), cas)), "values": values, "numbers": numbers,
        }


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
    # FE_CasToTree also adds structures
    before = {id(annotation): annotation for name in (T_FEATURE, T_STRUCTURE) for annotation in cas.select(name)}
    extractor.extract(cas)
    new = [feature for feature in cas.select(T_FEATURE) if id(feature) not in before]
    for annotation in [*new, *(s for s in cas.select(T_STRUCTURE) if id(s) not in before)]:
        cas.remove(annotation)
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
