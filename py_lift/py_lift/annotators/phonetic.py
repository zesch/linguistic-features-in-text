import unicodedata

import cologne_phonetics
from cassis import Cas

from py_lift.annotators.api import SEL_BaseAnnotator, UnsupportedLanguageError
from py_lift.catalog import describes
from py_lift.decorators import match_language, requires_types, supported_languages
from py_lift.dkpro import T_PHONETIC, T_TOKEN

_SOUNDEX_DIGITS = {
    letter: digit
    for digit, letters in {"1": "bfpv", "2": "cgjkqsxz", "3": "dt", "4": "l", "5": "mn", "6": "r"}.items()
    for letter in letters
}


def soundex(word: str) -> str:
    """
    Return the American Soundex code of an English word, e.g. 'R163' for 'Robert' and 'Rupert'.

    Accents are ignored. The code is empty if the word contains no letters.
    """
    letters = [c for c in unicodedata.normalize("NFD", word.lower()) if "a" <= c <= "z"]
    if not letters:
        return ""
    code = letters[0].upper()
    previous = _SOUNDEX_DIGITS.get(letters[0])
    for letter in letters[1:]:
        if letter in "hw":
            continue  # letters with the same digit still count once if only h or w is between them
        digit = _SOUNDEX_DIGITS.get(letter)
        if digit and digit != previous:
            code += digit
        previous = digit
    return code[:4].ljust(4, "0")


def cologne(word: str) -> str:
    """
    Return the Cologne phonetics code of a German word, e.g. '862' for 'Schmidt' and 'Schmitt'.

    The code is empty if the word contains no letters that count.
    """
    return cologne_phonetics.encode(word, concat=True)[0][1]


@supported_languages('de', 'en')
@requires_types(T_PHONETIC)
@describes("Sound")
class SE_PhoneticAnnotator(SEL_BaseAnnotator):
    """
    Adds a phonetic code to each token. Words that sound similar have the same code.

    German uses Cologne phonetics, English uses Soundex. Tokens without letters get no code.
    Without a language, the language of each document is used.
    """

    ENCODERS = {
        'de': ('cologne', cologne),
        'en': ('soundex', soundex),
    }

    def __init__(self, language=None):
        super().__init__(language)
        self.P = self.get_type(T_PHONETIC)

    def _process(self, cas: Cas) -> bool:
        language = self.language or self.get_cas_language(cas)
        matching = match_language(language, self.ENCODERS)
        if matching is None:
            raise UnsupportedLanguageError(
                f"{self.__class__.__name__}: no phonetic code for language '{language}'. "
                f"Supported: {sorted(self.ENCODERS)}"
            )
        name, encode = self.ENCODERS[matching]
        for token in cas.select(T_TOKEN):
            code = encode(token.get_covered_text())
            if code:
                cas.add(self.P(begin=token.begin, end=token.end, transcription=code, name=name))
        return True
