import logging

from cassis import Cas
from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.catalog import describes
from py_lift.decorators import supported_languages
from py_lift.dkpro import T_FEATURE
from py_lift.utils.core import require_same_typesystem
from textstat import textstat
from py_lift.extractors import FEL_BaseExtractor
from abc import abstractmethod
from typing import Callable, Optional

logger = logging.getLogger(__name__)

class FEL_ReadabilityScore(FEL_BaseExtractor):
    """Base class for readability scores, which are calculated from the text of the document."""

    supported_languages: set[str] = set()
    
    def __init__(self, language, strict: Optional[bool] = None):
        super().__init__(strict=strict)
        self.language: str = language
        if hasattr(self, 'supported_languages'):
            if self.supported_languages and self.language not in self.supported_languages:
                raise ValueError(
                    f"{self.language} is not a supported language."
                )

    @abstractmethod
    def score(self, text: str) -> float:
        pass

    @abstractmethod
    def name(self) -> str:
        pass

    def extract(self, cas: Cas) -> bool:
        require_same_typesystem(cas)

        document_language = SEL_BaseAnnotator.get_cas_language(cas)
        if document_language and document_language != 'x-unspecified':
            if document_language.split('-')[0] != self.language.split('-')[0]:
                logger.warning(
                    "%s was created for the language '%s', but the document is in '%s'. The score is not meaningful.",
                    self.__class__.__name__, self.language, document_language,
                )

        readability_score = float(self.score(cas.sofa_string))
        feature_name: str = self.name() + '_' + self.language

        F = cas.typesystem.get_type(T_FEATURE)
        feature = F(name=feature_name, value=readability_score, begin=0, end=0)
        cas.add(feature)

        return True 

class FEL_TextstatReadabilityScore(FEL_ReadabilityScore):
    """Base class for the readability scores of the package ``textstat``."""

    def __init__(self, language, score_func, name, **kwargs):
        super().__init__(language, **kwargs)
        
        try:
            textstat.set_lang(self.language)
        except Exception:
            raise ValueError(f"Textstat does not support the language '{self.language}'.")

        self._score_func: Callable[..., float] = score_func
        self._name: str = name

    def name(self):
        return self._name

    def score(self, text: str) -> float:
        return self._textstat_score(text)

    def _textstat_score(self, text: str, *args) -> float:
        # textstat has one language for the whole program, which other features may have changed
        textstat.set_lang(self.language)
        return self._score_func(text, *args)

@supported_languages('en', 'de', 'es', 'fr', 'it', 'nl', 'ru')
@describes("Readability")
class FE_TextstatFleschIndex(FEL_TextstatReadabilityScore):
    """Flesch reading ease. Higher values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.flesch_reading_ease,
            'Readability_Score_FleschReadingEase',
            **kwargs
        )

@supported_languages('en', 'pl')
@describes("Readability")
class FE_TextstatGunningFog(FEL_TextstatReadabilityScore):
    """Gunning fog index: years of schooling needed to understand the text."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.gunning_fog,
            'Readability_Score_GunningFog',
            **kwargs
        )

@supported_languages('en')
@describes("Readability")
class FE_TextstatFleschKincaidGrade(FEL_TextstatReadabilityScore):
    """Flesch-Kincaid grade level: US school grade needed to understand the text."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.flesch_kincaid_grade,
            'Readability_Score_FleschKincaidGrade',
            **kwargs
        )
@supported_languages('en')
@describes("Readability")
class FE_TextstatSmogIndex(FEL_TextstatReadabilityScore):
    """SMOG index: US school grade needed to understand the text. Meant for texts of at least 30 sentences."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.smog_index,
            'Readability_Score_SmogIndex',
            **kwargs
        )  
@supported_languages('en')
@describes("Readability")
class FE_TextstatAutomatedReadabilityIndex(FEL_TextstatReadabilityScore):
    """Automated readability index: US school grade needed to understand the text."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.automated_readability_index,
            'Readability_Score_AutomatedReadabilityIndex',
            **kwargs
        )

@supported_languages('en')
@describes("Readability")
class FE_TextstatColemanLiauIndex(FEL_TextstatReadabilityScore):
    """Coleman-Liau index: US school grade needed to understand the text."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.coleman_liau_index,
            'Readability_Score_ColemanLiauIndex',
            **kwargs
        )
@supported_languages('en')
@describes("Readability")
class FE_TextstatLinsearWriteFormula(FEL_TextstatReadabilityScore):
    """Linsear Write formula: US school grade needed to understand the text."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.linsear_write_formula,
            'Readability_Score_LinsearWriteFormula',
            **kwargs
        )

@supported_languages('en')
@describes("Readability")
class FE_TextstatDaleChallReadabilityScore(FEL_TextstatReadabilityScore):
    """Dale-Chall readability score, based on a list of familiar words. Higher values mean harder texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.dale_chall_readability_score,
            'Readability_Score_DaleChallReadabilityScore',
            **kwargs
        )

@supported_languages('en')
@describes("Readability")
class FE_TextstatSpacheReadability(FEL_TextstatReadabilityScore):
    """Spache readability score: US school grade, for texts for young children."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.spache_readability,
            'Readability_Score_SpacheReadability',
            **kwargs
        )

@supported_languages('en')
@describes("Readability")
class FE_TextstatMcAlpineEFLAW(FEL_TextstatReadabilityScore):
    """McAlpine EFLAW score, for readers who learn English. Lower values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.mcalpine_eflaw,
            'Readability_Score_McAlpineEFLAW',
            **kwargs
        )
@supported_languages('es')
@describes("Readability")
class FE_TextstatFernandezHuerta(FEL_TextstatReadabilityScore):
    """Fernández Huerta index for Spanish. Higher values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.fernandez_huerta,
            'Readability_Score_FernandezHuerta',
            **kwargs
        )

@supported_languages('es')
@describes("Readability")
class FE_TextstatSzigrisztPazos(FEL_TextstatReadabilityScore):
    """Szigriszt-Pazos index for Spanish. Higher values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.szigriszt_pazos,
            'Readability_Score_SzigrisztPazos',
            **kwargs
        )
    
@supported_languages('es')
@describes("Readability")
class FE_TextstatGutierrezPolini(FEL_TextstatReadabilityScore):
    """Gutiérrez de Polini index for Spanish. Higher values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.gutierrez_polini,
            'Readability_Score_GutierrezPolini',
            **kwargs
        )

@supported_languages('es')
@describes("Readability")
class FE_TextstatCrawford(FEL_TextstatReadabilityScore):
    """Crawford formula for Spanish: years of schooling needed to understand the text."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.crawford,
            'Readability_Score_Crawford',
            **kwargs
        )

@supported_languages('ar')
@describes("Readability")
class FE_TextstatOsman(FEL_TextstatReadabilityScore):
    """Osman score for Arabic. Higher values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.osman,
            'Readability_Score_Osman',
            **kwargs
        )
 
@supported_languages('it')
@describes("Readability")
class FE_TextstatGulpeaseIndex(FEL_TextstatReadabilityScore):
    """Gulpease index for Italian. Higher values mean easier texts."""

    def __init__(self, language, **kwargs):
        super().__init__(
            language,
            textstat.gulpease_index,
            'Readability_Score_GulpeaseIndex',
            **kwargs
        )

@supported_languages('de')
@describes("Readability")
class FE_TextstatWienerSachtextformel_1(FEL_TextstatReadabilityScore):
    """First Wiener Sachtextformel for German: school grade for which the text is suitable, from 4 to 15."""

    def __init__(self, **kwargs):
        super().__init__(
            'de',
            textstat.wiener_sachtextformel,
            'Readability_Score_WienerSachtextformel-1',
            **kwargs
        )

    # override to pass variant parameter
    def score(self, text: str) -> float:
        return self._textstat_score(text, 1)