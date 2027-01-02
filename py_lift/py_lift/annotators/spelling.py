from pathlib import Path
from typing import List, Union

from cassis import Cas
from cassis.typesystem import TYPE_NAME_FS_ARRAY
from spellchecker import SpellChecker

from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.catalog import describes
from py_lift.decorators import supported_languages
from py_lift.dkpro import T_ANOMALY, T_RWSE, T_SENT, T_SUGGESTION, T_TOKEN
from py_lift.utils.core import is_digits_or_punct, single_spaced


@supported_languages('en', 'es', 'fr', 'pt', 'de', 'it', 'ru', 'ar', 'eu', 'lv', 'nl')
@describes("Spelling", label="Spelling errors", creates={T_ANOMALY: ["suggestions"], T_SUGGESTION: ["replacement"]})
class SE_SpellErrorAnnotator(SEL_BaseAnnotator):
    """Marks misspelled tokens as ``SpellingAnomaly`` and adds a suggested correction."""

    def __init__(self, language=None):
        super().__init__(language)
        self._spell_checkers = {}
        if self.language:
            self._spell_checker_for(self.language)

        self.A = self.get_type(T_ANOMALY)
        self.S = self.get_type(T_SUGGESTION)
        self.FSArray = self.get_type(TYPE_NAME_FS_ARRAY)

    def _spell_checker_for(self, language: str) -> SpellChecker:
        # Kept, because loading the dictionary of a language takes long
        if language not in self._spell_checkers:
            self._spell_checkers[language] = SpellChecker(language=language, case_sensitive=True)
        return self._spell_checkers[language]

    def _process(self, cas: Cas) -> bool:
        spell = self._spell_checker_for(self.language_for(cas))

        for token in cas.select(T_TOKEN):
            t_str = token.get_covered_text()
            if is_digits_or_punct(t_str):
                continue
            if t_str in spell.unknown([t_str]):
                suggested_action = self.S(
                    replacement=spell.correction(t_str),
                    begin=token.get('begin'),
                    end=token.get('end')
                )
                cas.add(suggested_action)
                anomaly = self.A(
                    begin=token.get('begin'),
                    end=token.get('end'), 
                    suggestions=self.FSArray(elements=[suggested_action])
                ) 
                cas.add(anomaly)

        return True


# TODO add language decorator and load language-specific resources
@describes(
    "Spelling",
    label="Real-word spelling errors",
    requires="the extra `rwse`, and a language model and confusion sets for the language",
    creates={T_RWSE: ["suggestion", "certainty"]},
)
class SE_RWSE_Annotator(SEL_BaseAnnotator):
    """
        Finds real-word spelling errors, such as "form" instead of "from", and suggests corrections.

        Tokens from the confusion sets are checked with a language model and marked as ``RWSE``.

        Requires the optional package 'rwse-checker' (extra 'rwse').
    """

    def __init__(self, language: str, model_name: str, confusion_sets: Union[str, Path, List[List[str]]], magnitude: int = 10, case_sensitive=False):
        super().__init__(language=None)
        # Imported here, as it is optional and loads torch and transformers
        try:
            from rwse_checker import MASK, RWSE_Checker
        except ImportError as exc:
            raise ImportError(
                "SE_RWSE_Annotator requires the optional package 'rwse-checker'. "
                "Install it with: pip install \"lift-linguistic-features-py[rwse]\""
            ) from exc

        self.mask = MASK
        self.checker = RWSE_Checker(
            confusion_sets=confusion_sets, 
            model_name=model_name,
            case_sensitive=case_sensitive
        )
        self.magnitude = magnitude

    def _process(self, cas: Cas) -> bool:
        RWSE = self.get_type(T_RWSE)

        # Iterate over sentences
        for sentence in cas.select(T_SENT):
            tokens = list(cas.select_covered(T_TOKEN, sentence))
            for i, token in enumerate(tokens):
                token_str = token.get_covered_text()
                if (self.checker.in_confusion_sets(token_str)):
                    # Only the sentence, as the language model cannot process long texts
                    text_str = sentence.get_covered_text()

                    begin = tokens[i].get('begin') - sentence.begin
                    end = tokens[i].get('end') - sentence.begin

                    prefix = text_str[:begin]
                    suffix = text_str[end:]

                    # One space around the mask token, and no line breaks
                    masked_sentence = single_spaced(f"{prefix} {self.mask} {suffix}")

                    corrected, certainty, _ = self.checker.correct(token_str, masked_sentence, self.magnitude)

                    # if correction suggested (case-insensitive comparison)
                    if token_str.lower() != corrected.lower():
                        # create new RWSE annotation
                        anno = RWSE(
                            begin=token.get('begin'),
                            end=token.get('end'),
                            suggestion=corrected,
                            certainty=certainty
                        )
                        cas.add(anno)

        return True
