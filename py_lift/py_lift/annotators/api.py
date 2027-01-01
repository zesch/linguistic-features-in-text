from __future__ import annotations

import logging
from typing import ClassVar, FrozenSet, Optional, Sequence

from cassis import Cas
from abc import ABC, abstractmethod
from py_lift.utils.core import get_lift_typesystem
from py_lift.decorators import normalize_language
from py_lift.utils.duplicates import skip_existing

logger = logging.getLogger(__name__)

class UnsupportedLanguageError(ValueError):
    pass

class TypeSystemMismatchError(TypeError):
    pass

def language_of_document(cas: Cas, cls: type) -> str:
    """Return the language of the document. Raises an error if it is missing or not supported by the class."""
    language = SEL_BaseAnnotator.get_cas_language(cas)
    if not language:
        raise ValueError(
            f"{cls.__name__}: the document has no language. "
            f"Set 'cas.document_language' or create {cls.__name__} with a language."
        )
    supported = getattr(cls, "supported_languages", None)
    if supported and language not in supported:
        raise UnsupportedLanguageError(
            f"{cls.__name__}: the language of the document, '{language}', is not supported. Supported: {sorted(supported)}"
        )
    return language


class SEL_BaseAnnotator(ABC):
    """Marker base class for all annotators that operate on the LIFT TypeSystem.

    Notes:
    - supported_languages: empty frozenset means 'no restriction'.
    - language is optional. Without it, annotators use the language of each document, see language_for.
    - language is normalized (e.g., 'en_US' -> 'en-US').
    - The CAS MUST use the same TypeSystem instance as self.ts.
    """

    @property
    def ts(self):
        return get_lift_typesystem()

    supported_languages: ClassVar[FrozenSet[str]] = frozenset()
    requires_types: ClassVar[Sequence[str]] = ()

    def __init__(self, language: Optional[str] = None, strict: bool = True):
        self.strict = strict

        # Language normalization and check
        self.language = normalize_language(language) if language else None
        if self.supported_languages and self.language:
            if self.language not in self.supported_languages:
                msg = (
                    f"{self.__class__.__name__}: language '{self.language}' is not supported. "
                    f"Supported: {sorted(self.supported_languages)}"
                )
                if self.strict:
                    raise UnsupportedLanguageError(msg)
                logger.warning(msg)

    def require_same_typesystem(self, cas: Cas) -> None:
        """Ensure the CAS uses the exact same TypeSystem instance as this annotator."""
        if cas.typesystem is not self.ts:
            msg = (
                f"{self.__class__.__name__}: CAS TypeSystem is not the LIFT TypeSystem "
                f"instance used by this annotator. "
                f"Create the CAS with Cas(typesystem=self.ts) or provide the same ts everywhere."
            )
            # Strictly enforce, because adding FS created from a different TS will fail in cassis.
            raise TypeSystemMismatchError(msg)

    def ensure_required_types(self, cas: Cas) -> None:
        missing = []
        for t in self.requires_types:
            try:
                self.get_type(t)
            except Exception:
                missing.append(t)
        if missing:
            msg = f"{self.__class__.__name__}: missing required types in LIFT TS: {missing}"
            if self.strict:
                raise TypeError(msg)
            logger.warning(msg)

    @staticmethod
    def get_cas_language(cas: Cas) -> Optional[str]:
        """Try to read document language from common metadata annotations."""
        for tname in (
            "de.tudarmstadt.ukp.dkpro.core.api.metadata.type.DocumentMetaData",
            "uima.tcas.DocumentAnnotation",
        ):
            try:
                for fs in cas.select(tname):
                    lang = getattr(fs, "language", None)
                    if lang and lang != "x-unspecified":  # UIMA's value for an unknown language
                        return normalize_language(lang)
            except Exception:
                continue
        return None

    def language_for(self, cas: Cas) -> str:
        """Return the language of this annotator, or that of the document if it was created without one."""
        return self.language or language_of_document(cas, self.__class__)

    def validate_language_against_cas(self, cas: Cas) -> None:
        cas_lang = self.get_cas_language(cas)
        if self.language and cas_lang and self.language != cas_lang:
            msg = (
                f"{self.__class__.__name__}: language mismatch: annotator={self.language}, CAS={cas_lang}"
            )
            if self.strict:
                raise UnsupportedLanguageError(msg)
            logger.warning(msg)

    def get_type(self, typename: str):
        """Convenience accessor against the LIFT TS."""
        return self.ts.get_type(typename)

    def process(self, cas: Cas) -> bool:
            """Annotate the document. Annotations that are already there are not added again."""
            self.require_same_typesystem(cas)
            self.ensure_required_types(cas)
            self.validate_language_against_cas(cas)

            with skip_existing(cas):
                return self._process(cas)

    @abstractmethod
    def _process(self, cas: Cas) -> bool:
        """Annotate the CAS. Return True if something was added."""
        pass