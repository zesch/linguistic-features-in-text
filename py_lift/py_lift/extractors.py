import logging
from cassis import Cas
from py_lift.dkpro import T_FEATURE
from py_lift.utils.core import get_lift_typesystem
from typing import Callable, Any, Optional, List, Dict, Union, Tuple
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

_DEFAULT_EXTRACTOR_STRICT = False


def set_default_extractor_strict(strict: bool) -> None:
    """Configure the default strict mode for all extractors."""
    global _DEFAULT_EXTRACTOR_STRICT
    _DEFAULT_EXTRACTOR_STRICT = strict


def get_default_extractor_strict() -> bool:
    """Return the currently configured default strict mode for extractors."""
    return _DEFAULT_EXTRACTOR_STRICT

class FEL_BaseExtractor(ABC):
    """Marker base class for all extractors."""

    @property
    def ts(self):
        return get_lift_typesystem()

    def __init__(self, strict: Optional[bool] = None):
        self.strict = get_default_extractor_strict() if strict is None else strict

    @abstractmethod
    def extract(self, cas: Cas) -> bool:
        pass

    def _feature_type(self, cas: Cas):
        return cas.typesystem.get_type(T_FEATURE)

    def _add_feature(self, cas: Cas, name: str, value: Union[int, float, str]):
        F = self._feature_type(cas)
        cas.add(F(name=name, value=value, begin=0, end=0))

class FEL_BaseCounter(ABC):
    """Marker base class for all counters."""
    
    @abstractmethod
    def count(self, cas: Cas) -> int:
        pass

    @abstractmethod
    def feature_name(self) -> str:
        pass

class FEL_AnnotationCounter(FEL_BaseExtractor, FEL_BaseCounter):
    """Counts annotations of a specific type.
    For unique counts, a custom function can be provided to convert
    an annotation to a string representation.
    By default, the covered text is used."""

    def __init__(
        self,
        _type: str,
        unique: bool = False,
        custom_to_string: Optional[Callable[[Any], str]] = None,
        strict: Optional[bool] = None
    ):
        super().__init__(strict=strict)
        self.type = _type
        self.unique = unique
        self.to_string = custom_to_string or self._default_to_string

    def _default_to_string(self, x: Any) -> str:
        try:
            return x.get_covered_text()
        except Exception:
            return str(x) if x is not None else ''

    def feature_name(self) -> str:
        return f"{self.type}_COUNT" + ("_UNIQUE" if self.unique else "")

    def count(self, cas: Cas) -> int:
        try:
            if not self.unique:
                return sum(1 for _ in cas.select(self.type))
            seen = set()
            for anno in cas.select(self.type):
                try:
                    s = self.to_string(anno)
                except Exception as e:
                    if self.strict:
                        raise
                    logger.debug("to_string failed: %s", e)
                    continue
                seen.add(s)
            return len(seen)
        except KeyError as e:
            # type not found in type system
            if self.strict:
                raise
            logger.warning("Type '%s' not found in CAS type system: %s", self.type, e)
            return 0

    def extract(self, cas: Cas) -> bool:
        count = self.count(cas)
        self._add_feature(cas, self.feature_name(), count)
        return True

def _sanitize(values: List[str]) -> List[str]:
    return [v.strip().lower() for v in values]

class FEL_FeatureValueCounter(FEL_BaseExtractor, FEL_BaseCounter):
    """Counts the annotations of a type that have certain values in one of their attributes."""

    allowed_feature_values: List[str]

    def __init__(
        self,
        _type: str,
        feature_path: str,
        feature_values: Optional[Union[str, List[str]]] = None,
        count_only_if_feature_present: bool = False,
        strict: Optional[bool] = None
    ):
        super().__init__(strict=strict)
        self.type = _type
        self.feature_path = feature_path
        self.count_only_if_feature_present = count_only_if_feature_present

        if feature_values is None:
            self.allowed_feature_values = []
        elif isinstance(feature_values, str):
            self.allowed_feature_values = _sanitize([feature_values])
        else:
            self.allowed_feature_values = _sanitize(list(feature_values))

    def feature_name(self) -> str:
        name = f"{self.type}"
        if self.allowed_feature_values:
            name += "_" + "_".join(self.allowed_feature_values)
        name += "_FEATURECOUNT"
        return name

    def _get_feature_value(self, anno) -> Optional[str]:
        try:
            v = anno.get(self.feature_path)
        except Exception:
            if self.strict:
                raise
            v = None
        if v is None:
            return None
        return str(v).strip().lower()

    def count(self, cas: Cas) -> int:
        cnt = 0
        for anno in cas.select(self.type):
            fv = self._get_feature_value(anno)
            if self.allowed_feature_values:
                if fv in self.allowed_feature_values:
                    cnt += 1
            else:
                # if no allowed feature values specified, count all
                if self.count_only_if_feature_present:
                    if fv is not None:
                        cnt += 1
                else:
                    cnt += 1
        return cnt

    def extract(self, cas: Cas) -> bool:
        self._add_feature(cas, self.feature_name(), self.count(cas))
        return True

class FEL_AnnotationRatio(FEL_BaseExtractor):
    """
    Divides the result of one counter by that of another.

    :param zero_division_policy: What to do if the divisor is 0: ``zero``, ``nan``, ``skip`` or ``raise``.
    """

    def __init__(
        self,
        counter_dividend: FEL_BaseCounter,
        counter_divisor: FEL_BaseCounter,
        strict: Optional[bool] = None,
        zero_division_policy: str = "zero"  # "zero", "nan", "skip", "raise"
    ):
        super().__init__(strict=strict)
        self.counter_dividend = counter_dividend
        self.counter_divisor = counter_divisor
        self.zero_division_policy = zero_division_policy

    def feature_name(self) -> str:
        return f"{self.counter_dividend.feature_name()}_PER_{self.counter_divisor.feature_name()}"

    def extract(self, cas: Cas) -> bool:
        a = self.counter_dividend.count(cas)
        b = self.counter_divisor.count(cas)

        if b == 0:
            if self.zero_division_policy == "raise" or self.strict:
                raise ZeroDivisionError(f"Division by zero for {self.feature_name()}")
            elif self.zero_division_policy == "nan":
                value = float('nan')
            elif self.zero_division_policy == "skip":
                logger.info("Skipping ratio %s due to zero divisor", self.feature_name())
                return False
            else:
                value = 0.0
        else:
            value = a / b

        self._add_feature(cas, self.feature_name(), value)
        return True

class FEL_Length(FEL_BaseExtractor):
    """Minimum, maximum and mean length of the annotations of a type, in characters."""

    def __init__(self, annotation_type: str, strict: Optional[bool] = None):
        super().__init__(strict=strict)
        self.annotation_type = annotation_type

    def extract(self, cas: Cas) -> bool:
        lengths = []
        for anno in cas.select(self.annotation_type):
            try:
                l = int(anno.end) - int(anno.begin)
                if l >= 0:
                    lengths.append(l)
            except Exception as e:
                if self.strict:
                    raise
                logger.debug("Invalid begin/end for %s: %s", self.annotation_type, e)

        if not lengths:
            logger.info("No values found for annotation: %s", self.annotation_type)
            # Optional: bei leerer Menge keine Features hinzufügen oder definierte Defaults
            return False

        min_val = min(lengths)
        max_val = max(lengths)
        mean = sum(lengths) / len(lengths)

        self._add_feature(cas, f"{self.annotation_type}_length_mean", mean)
        self._add_feature(cas, f"{self.annotation_type}_length_min", min_val)
        self._add_feature(cas, f"{self.annotation_type}_length_max", max_val)
        return True

class FEL_Min_Max_Mean(FEL_BaseExtractor):
    """Minimum, maximum and mean of a numeric attribute of the annotations of a type."""

    def __init__(self, annotation_type: str, feature_path: str, strict: Optional[bool] = None):
        super().__init__(strict=strict)
        self.annotation_type = annotation_type
        self.feature_path = feature_path

    def _get_feature_value(self, anno) -> Optional[float]:
        try:
            v = anno.get(self.feature_path)
            if v is None or v == '':
                return None
            return float(v)
        except Exception as e:
            if self.strict:
                raise 
            logger.debug("Non-numeric feature at %s.%s: %s", self.annotation_type, self.feature_path, e)
            return None

    def collect_values(self, cas: Cas) -> List[int | float]:
        vals = []
        for anno in cas.select(self.annotation_type):
            fv = self._get_feature_value(anno)
            if fv is not None:
                vals.append(fv)
        return vals

    def extract(self, cas: Cas) -> bool:
        vals = self.collect_values(cas)
        if not vals:
            logger.info("No numeric values found for %s.%s", self.annotation_type, self.feature_path)
            return False

        min_val = min(vals)
        max_val = max(vals)
        mean = sum(vals) / len(vals)

        self._add_feature(cas, f"{self.annotation_type}_{self.feature_path}_mean", mean)
        self._add_feature(cas, f"{self.annotation_type}_{self.feature_path}_min", min_val)
        self._add_feature(cas, f"{self.annotation_type}_{self.feature_path}_max", max_val)
        return True












class FE_NumberOfSpellingAnomalies(FEL_AnnotationCounter):
    """Number of spelling errors. Needs `SE_SpellErrorAnnotator`."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__('SpellingAnomaly', strict=strict)

class FE_NounPhrasesPerSentence(FEL_AnnotationRatio):
    """
    Noun phrases per sentence.

    Without noun phrases in a document whose language is not in ``LANGUAGES``, no feature is added,
    because the preprocessing cannot find them. In strict mode, this raises an error.
    """

    # Languages for which Spacy_Preprocessor annotates noun phrases
    LANGUAGES = frozenset({'de', 'en', 'fr', 'tr'})

    def __init__(self, strict: Optional[bool] = None):
        super().__init__(
            FEL_AnnotationCounter('NC', strict=strict),
            FEL_AnnotationCounter('Sentence', strict=strict),
            strict=strict
        )

    def extract(self, cas: Cas) -> bool:
        language = cas.document_language
        known = language and language != 'x-unspecified'
        if known and language.split('-')[0] not in self.LANGUAGES and not self.counter_dividend.count(cas):
            message = f"Noun phrases are not annotated for language '{language}', so they cannot be counted."
            if self.strict:
                raise ValueError(message)
            logger.warning(message)
            return False
        return super().extract(cas)

class FE_TokensPerSentence(FEL_AnnotationRatio):
    """Number of tokens per sentence."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__(
            FEL_AnnotationCounter('Token', strict=strict),
            FEL_AnnotationCounter('Sentence', strict=strict),
            strict=strict
        )

class FE_EasyWordRatio(FEL_AnnotationRatio):
    """Number of easy words per token. Needs `SE_EasyWordAnnotator`."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__(
            FEL_AnnotationCounter('EasyWord', strict=strict),
            FEL_AnnotationCounter('Token', strict=strict),
            strict=strict
        )

class FE_AbstractnessStats(FEL_Min_Max_Mean):
    """Minimum, maximum and mean of the abstractness ratings. Needs `SE_AbstractnessAnnotator`."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__('org.lift.type.AbstractnessConcreteness', 'value', strict=strict)


class FE_AverageTokenLength(FEL_Length):
    """Minimum, maximum and mean token length, in characters."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__('Token', strict=strict)
    # Das Feature heißt: 'Token_length_mean'

class FE_SentenceCount(FEL_AnnotationCounter):
    """Number of sentences."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__('Sentence', strict=strict)
    # Das Feature heißt: 'Sentence_COUNT'

class FE_TokenCount(FEL_AnnotationCounter):
    """Number of tokens."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__('Token', strict=strict)
    # Das Feature heißt: 'Sentence_COUNT'

class FE_TreeMaxDepthStats(FEL_Min_Max_Mean):
    """Minimum, maximum and mean depth of the dependency trees. Needs `SE_TreeStructureAnnotator`."""

    def __init__(self, strict: Optional[bool] = None):
        super().__init__('org.lift.type.TreeStructure', 'maxDepth', strict=strict)