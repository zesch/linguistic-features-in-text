import logging

from cassis import Cas
from py_lift.annotators.api import SEL_BaseAnnotator, UnsupportedLanguageError, language_of_document
from py_lift.catalog import describes
from py_lift.decorators import normalize_language, supported_languages
from py_lift.utils.core import require_same_typesystem
from textstat import textstat
from py_lift.extractors import FEL_BaseExtractor
from abc import abstractmethod
from typing import Callable, Optional

logger = logging.getLogger(__name__)

class FEL_ReadabilityScore(FEL_BaseExtractor):
    """
    Base class for readability scores, which are calculated from the text of the document.

    Without a language, the language of each document is used. The name of the feature contains the language.
    """

    supported_languages: set[str] = set()

    def __init__(self, language: Optional[str] = None, strict: Optional[bool] = None):
        super().__init__(strict=strict)
        self.language = normalize_language(language)
        if self.language and self.supported_languages and self.language not in self.supported_languages:
            raise UnsupportedLanguageError(
                f"{self.__class__.__name__}: {self.language} is not a supported language. "
                f"Supported: {sorted(self.supported_languages)}"
            )

    @abstractmethod
    def score(self, text: str) -> float:
        pass

    @abstractmethod
    def name(self) -> str:
        pass

    def extract(self, cas: Cas) -> bool:
        require_same_typesystem(cas)

        if self.language:
            self._check_language_of_document(cas)
            language = self.language
            score = self.score(cas.sofa_string)
        else:
            language = language_of_document(cas, self.__class__)
            score = self.score(cas.sofa_string, language=language)

        self._add_feature(cas, f"{self.name()}_{language}", float(score))
        return True

    def _check_language_of_document(self, cas: Cas) -> None:
        document_language = SEL_BaseAnnotator.get_cas_language(cas)
        if document_language and document_language.split('-')[0] != self.language.split('-')[0]:
            message = (
                f"{self.__class__.__name__} was created for the language '{self.language}', "
                f"but the document is in '{document_language}'. The score is not meaningful."
            )
            if self.strict:
                raise UnsupportedLanguageError(message)
            logger.warning(message)

class FEL_TextstatReadabilityScore(FEL_ReadabilityScore):
    """Base class for the readability scores of the package ``textstat``."""

    def __init__(self, language, score_func, name, **kwargs):
        super().__init__(language, **kwargs)

        if self.language:
            self._set_textstat_language(self.language)

        self._score_func: Callable[..., float] = score_func
        self._name: str = name

    def name(self):
        return self._name

    def score(self, text: str, language: Optional[str] = None) -> float:
        """Return the score of a text. The language is only needed if the class was created without one."""
        return self._textstat_score(text, language=language)

    def _textstat_score(self, text: str, *args, language: Optional[str] = None) -> float:
        language = language or self.language
        if not language:
            raise ValueError(f"{self.__class__.__name__} was created without a language, so 'score' needs one.")
        # textstat has one language for the whole program, which other features may have changed
        self._set_textstat_language(language)
        return self._score_func(text, *args)

    @staticmethod
    def _set_textstat_language(language: str) -> None:
        try:
            textstat.set_lang(language)
        except Exception as exc:
            raise ValueError(f"Textstat does not support the language '{language}'.") from exc

@supported_languages('en', 'de', 'es', 'fr', 'it', 'nl', 'ru')
@describes("Readability", label="Flesch reading ease")
class FE_TextstatFleschIndex(FEL_TextstatReadabilityScore):
    """Flesch reading ease. Higher values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.flesch_reading_ease,
            'Readability_Score_FleschReadingEase',
            **kwargs
        )

@supported_languages('en', 'pl')
@describes("Readability", label="Gunning fog index")
class FE_TextstatGunningFog(FEL_TextstatReadabilityScore):
    """Gunning fog index: years of schooling needed to understand the text."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.gunning_fog,
            'Readability_Score_GunningFog',
            **kwargs
        )

@supported_languages('en')
@describes("Readability", label="Flesch-Kincaid grade level")
class FE_TextstatFleschKincaidGrade(FEL_TextstatReadabilityScore):
    """Flesch-Kincaid grade level: US school grade needed to understand the text."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.flesch_kincaid_grade,
            'Readability_Score_FleschKincaidGrade',
            **kwargs
        )
@supported_languages('en')
@describes("Readability", label="SMOG index")
class FE_TextstatSmogIndex(FEL_TextstatReadabilityScore):
    """SMOG index: US school grade needed to understand the text. Meant for texts of at least 30 sentences."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.smog_index,
            'Readability_Score_SmogIndex',
            **kwargs
        )  
@supported_languages('en')
@describes("Readability", label="Automated readability index")
class FE_TextstatAutomatedReadabilityIndex(FEL_TextstatReadabilityScore):
    """Automated readability index: US school grade needed to understand the text."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.automated_readability_index,
            'Readability_Score_AutomatedReadabilityIndex',
            **kwargs
        )

@supported_languages('en')
@describes("Readability", label="Coleman-Liau index")
class FE_TextstatColemanLiauIndex(FEL_TextstatReadabilityScore):
    """Coleman-Liau index: US school grade needed to understand the text."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.coleman_liau_index,
            'Readability_Score_ColemanLiauIndex',
            **kwargs
        )
@supported_languages('en')
@describes("Readability", label="Linsear Write formula")
class FE_TextstatLinsearWriteFormula(FEL_TextstatReadabilityScore):
    """Linsear Write formula: US school grade needed to understand the text."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.linsear_write_formula,
            'Readability_Score_LinsearWriteFormula',
            **kwargs
        )

@supported_languages('en')
@describes("Readability", label="Dale-Chall readability score")
class FE_TextstatDaleChallReadabilityScore(FEL_TextstatReadabilityScore):
    """Dale-Chall readability score, based on a list of familiar words. Higher values mean harder texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.dale_chall_readability_score,
            'Readability_Score_DaleChallReadabilityScore',
            **kwargs
        )

@supported_languages('en')
@describes("Readability", label="Spache readability score")
class FE_TextstatSpacheReadability(FEL_TextstatReadabilityScore):
    """Spache readability score: US school grade, for texts for young children."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.spache_readability,
            'Readability_Score_SpacheReadability',
            **kwargs
        )

@supported_languages('en')
@describes("Readability", label="McAlpine EFLAW score")
class FE_TextstatMcAlpineEFLAW(FEL_TextstatReadabilityScore):
    """McAlpine EFLAW score, for readers who learn English. Lower values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.mcalpine_eflaw,
            'Readability_Score_McAlpineEFLAW',
            **kwargs
        )
@supported_languages('es')
@describes("Readability", label="Fernández Huerta index")
class FE_TextstatFernandezHuerta(FEL_TextstatReadabilityScore):
    """Fernández Huerta index for Spanish. Higher values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.fernandez_huerta,
            'Readability_Score_FernandezHuerta',
            **kwargs
        )

@supported_languages('es')
@describes("Readability", label="Szigriszt-Pazos index")
class FE_TextstatSzigrisztPazos(FEL_TextstatReadabilityScore):
    """Szigriszt-Pazos index for Spanish. Higher values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.szigriszt_pazos,
            'Readability_Score_SzigrisztPazos',
            **kwargs
        )
    
@supported_languages('es')
@describes("Readability", label="Gutiérrez de Polini index")
class FE_TextstatGutierrezPolini(FEL_TextstatReadabilityScore):
    """Gutiérrez de Polini index for Spanish. Higher values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.gutierrez_polini,
            'Readability_Score_GutierrezPolini',
            **kwargs
        )

@supported_languages('es')
@describes("Readability", label="Crawford formula")
class FE_TextstatCrawford(FEL_TextstatReadabilityScore):
    """Crawford formula for Spanish: years of schooling needed to understand the text."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.crawford,
            'Readability_Score_Crawford',
            **kwargs
        )

@supported_languages('ar')
@describes("Readability", label="Osman score")
class FE_TextstatOsman(FEL_TextstatReadabilityScore):
    """Osman score for Arabic. Higher values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.osman,
            'Readability_Score_Osman',
            **kwargs
        )
 
@supported_languages('it')
@describes("Readability", label="Gulpease index")
class FE_TextstatGulpeaseIndex(FEL_TextstatReadabilityScore):
    """Gulpease index for Italian. Higher values mean easier texts."""

    def __init__(self, language=None, **kwargs):
        super().__init__(
            language,
            textstat.gulpease_index,
            'Readability_Score_GulpeaseIndex',
            **kwargs
        )

@supported_languages('de')
@describes("Readability", label="Wiener Sachtextformel")
class FE_TextstatWienerSachtextformel_1(FEL_TextstatReadabilityScore):
    """First Wiener Sachtextformel for German: school grade for which the text is suitable, from 4 to 15."""

    def __init__(self, language='de', **kwargs):
        super().__init__(
            language,
            textstat.wiener_sachtextformel,
            'Readability_Score_WienerSachtextformel-1',
            **kwargs
        )

    # override to pass variant parameter
    def score(self, text: str, language: Optional[str] = None) -> float:
        return self._textstat_score(text, 1, language=language)
