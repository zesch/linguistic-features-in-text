import logging

from cassis import Cas
from py_lift.catalog import describes
from py_lift.decorators import supported_languages
from py_lift.dkpro import T_EASY_WORD, T_TOKEN, T_POS, T_STRUCTURE, T_LEMMA, T_MORPH_FEATURES, T_SENT
from py_lift.annotators.api import SEL_BaseAnnotator, UnsupportedLanguageError
from pathlib import Path
from functools import lru_cache
from typing import ClassVar, FrozenSet, Iterable, Literal, Mapping, Optional, TextIO, Union
import gzip
import zipfile
import io
from py_lift.utils.phrases import PhraseFinder
from py_lift.utils.resources import resource_path
from py_lift.utils.core import is_digits_or_punct, contains_punct_except_apostrophe

logger = logging.getLogger(__name__)

def _open_text(filename: Path) -> TextIO:
    suffix = filename.suffix.lower()
    if suffix == '.gz':
        return gzip.open(filename, 'rt', encoding='utf-8')
    if suffix == '.zip':
        with zipfile.ZipFile(filename) as archive:
            names = archive.namelist()
            if not names:
                raise ValueError(f"Zip file is empty: {filename}")
            # The file stays readable after the archive object is closed
            return io.TextIOWrapper(archive.open(names[0]), encoding='utf-8')
    return filename.open('r', encoding='utf-8')


@lru_cache(maxsize=None)
def _load_list(filename: Path, modified: int, lowercase: bool) -> FrozenSet[str]:
    # 'modified' is only part of the cache key, so that a changed file is read again
    with _open_text(filename) as lines:
        entries = (line.strip() for line in lines)
        return frozenset(entry.lower() if lowercase else entry for entry in entries if entry)


class SEL_ListReader:
    """Reader for text lists from plain text, gzip, or zip files."""

    def __init__(self, filename: Union[str, Path]):
        self.filename = Path(filename)
        if not self.filename.exists():
            raise FileNotFoundError(f"File not found: {self.filename}")

    def read_list(self, lowercase: bool = False) -> FrozenSet[str]:
        """
        Return the non-empty lines of the file, stripped of whitespace.

        The file is read on first use. The result is shared by all readers of the same file
        and is read again if the file changes.
        """
        filename = self.filename.resolve()
        return _load_list(filename, filename.stat().st_mtime_ns, lowercase)


class SEL_ListAnnotator(SEL_BaseAnnotator, SEL_ListReader):
    """
    Base class for annotators that use one list per language.

    Without a language, the list is chosen by the language of each document.

    :param entries: Entries to use instead of the list of LiFT.
    """

    # Language -> path of the list, relative to shared_resources/resources
    LIST_FILES: ClassVar[Mapping[str, str]] = {}

    def __init__(self, language=None, entries: Optional[Iterable[str]] = None):
        SEL_BaseAnnotator.__init__(self, language)
        if isinstance(entries, str):
            raise TypeError("'entries' has to be a list, not a single text.")
        self.entries = None if entries is None else frozenset(entries)
        self.filename = None
        if self.language and self.entries is None:
            SEL_ListReader.__init__(self, self._get_list_file(self.language))

    def _list_files(self) -> Mapping[str, str]:
        return self.LIST_FILES

    def _get_list_file(self, language: str) -> Path:
        files = self._list_files()
        if language not in files:
            raise UnsupportedLanguageError(
                f"{self.__class__.__name__}: no list for language '{language}'. Supported: {sorted(files)}"
            )
        return resource_path(files[language])

    def read_list(self, lowercase: bool = False) -> FrozenSet[str]:
        if self.entries is not None:
            return frozenset(entry.lower() for entry in self.entries) if lowercase else self.entries
        if self.filename is None:
            raise ValueError(f"{self.__class__.__name__} was created without a language. Use read_list_for(cas).")
        return super().read_list(lowercase)

    def read_list_for(self, cas: Cas, lowercase: bool = False) -> FrozenSet[str]:
        """Return the list of this annotator, or the one for the language of the document if it has none."""
        if self.entries is not None or self.filename is not None:
            return self.read_list(lowercase)

        return SEL_ListReader(self._get_list_file(self.language_for(cas))).read_list(lowercase)

    def _mark_words(self, cas: Cas) -> None:
        """Mark all words in the list as a structure, ignoring case."""
        words = self.read_list_for(cas, lowercase=True)
        Structure = self.get_type(T_STRUCTURE)
        for token in cas.select(T_TOKEN):
            if token.get_covered_text().lower() in words:
                cas.add(Structure(begin=token.begin, end=token.end, name=self.STRUCTURE_NAME))


class SEL_PosListAnnotator(SEL_ListAnnotator):
    """Base class for annotators that mark all tokens whose POS tag is in a list."""

    STRUCTURE_NAME: ClassVar[str]

    def __init__(self, language=None, ts=None, entries: Optional[Iterable[str]] = None):
        super().__init__(language, entries)
        self.S = self.get_type(T_STRUCTURE)

    def _process(self, cas: Cas) -> bool:
        postags = self.read_list_for(cas)
        for token in cas.select(T_TOKEN):
            t_pos = cas.select_covered(type_=T_POS, covering_annotation=token)[0]
            if t_pos.get('PosValue') in postags:
                structure = self.S(
                    begin=token.get('begin'),
                    end=token.get('end'),
                    name=self.STRUCTURE_NAME
                )
                cas.add(structure)

        return True


@supported_languages('de', 'en', 'fr', 'sl')
@describes("Word classes", label="Finite verbs", creates={T_STRUCTURE: ["name"]})
class SE_FiniteVerbAnnotator(SEL_PosListAnnotator):
    """
    Marks finite verbs as ``FiniteVerb``, including modal and auxiliary verbs.

    There are three methods:

    - ``"morphology"``, the default: the verbs that are finite according to the morphological features of the
      preprocessing. This includes imperatives, if the spaCy model recognizes them.
    - ``"tags"``: all words whose POS tag is in a list, for German, English and Slovenian. The lists do not include
      imperatives.
    - ``"words"``: all words that are in a list themselves, for German and English. The lists contain the forms of
      auxiliary and modal verbs that are always or nearly always finite. Most marked words are therefore right, but
      many finite verbs are missing.

    :param language: Language of the texts. Without it, the language of each document is used.
    :param method: ``"morphology"``, ``"tags"`` or ``"words"``.
    :param entries: Tags or words to use instead of the list of LiFT.
    """

    STRUCTURE_NAME = "FiniteVerb"
    LIST_FILES = {
        'en': 'finite_verb_postags/finite_verb_postags_en_ptb.txt',
        'de': 'finite_verb_postags/finite_verb_postags_de_stts.txt',
        'sl': 'finite_verb_postags/sl_MULText-East_finite_verb_postags.txt',
    }
    WORD_FILES = {
        'en': 'finite_verbs/finite_verbs_en.txt',
        'de': 'finite_verbs/finite_verbs_de.txt',
    }

    def __init__(
        self,
        language=None,
        method: Literal["morphology", "tags", "words"] = "morphology",
        entries: Optional[Iterable[str]] = None,
    ):
        if method not in ("morphology", "tags", "words"):
            raise ValueError(f"Unknown method '{method}'. Methods: 'morphology', 'tags', 'words'")
        if method == "morphology" and entries is not None:
            raise ValueError("'entries' can only be used with method='tags' or method='words'.")
        self.method = method
        super().__init__(entries=entries)
        SEL_BaseAnnotator.__init__(self, language)
        # The morphology works without a list, and there is none for French
        if self.language and entries is None and (method != "morphology" or self.language in self.LIST_FILES):
            self.filename = self._get_list_file(self.language)

    def _list_files(self) -> Mapping[str, str]:
        return self.WORD_FILES if self.method == "words" else self.LIST_FILES

    def _process(self, cas: Cas) -> bool:
        if self.method == "tags":
            return super()._process(cas)
        if self.method == "words":
            self._mark_words(cas)
            return True

        self.language_for(cas)  # raises an error if the language is not supported
        words = cas.select(T_MORPH_FEATURES)
        if not words and cas.select(T_TOKEN):
            raise ValueError(
                f"{self.__class__.__name__}: the document has no morphological features. Create it with "
                f"Spacy_Preprocessor and a model that provides them, or use method='tags' or method='words'."
            )
        for word in words:
            if word.verbForm == "Fin":
                cas.add(self.S(begin=word.begin, end=word.end, name=self.STRUCTURE_NAME))
        return True


@supported_languages('de')
@describes("Word classes", label="Modal verbs", creates={T_STRUCTURE: ["name"]})
class SE_ModalVerbAnnotator(SEL_PosListAnnotator):
    """Marks modal verbs as ``ModalVerb``, based on their POS tag."""

    STRUCTURE_NAME = "ModalVerb"
    LIST_FILES = {
        'de': 'modal_verb_postags/modal_verb_postags_de_stts.txt',
    }


@supported_languages('de', 'en')
@describes("Word classes", label="Auxiliary verbs", creates={T_STRUCTURE: ["name"]})
class SE_AuxiliaryVerbAnnotator(SEL_ListAnnotator):
    """
    Marks all forms of the verbs that can be auxiliaries.

    These are "sein", "haben" and "werden", or "be", "have" and "do". The context is not considered, so "habe" is
    also marked in "Ich habe ein Auto". The short forms "'s" and "'d" are not marked, because they are mostly
    something else, as in "Anna's book" or "I'd like".

    :param language: Language of the texts. Without it, the language of each document is used.
    :param entries: Words to use instead of the list of LiFT.
    """

    STRUCTURE_NAME = "AuxiliaryVerb"
    LIST_FILES = {
        'de': 'auxiliary_verbs/auxiliary_verbs_de.txt',
        'en': 'auxiliary_verbs/auxiliary_verbs_en.txt',
    }

    def _process(self, cas: Cas) -> bool:
        self._mark_words(cas)
        return True


@supported_languages('de', 'en')
@describes("Sentence structure", label="Connectives", creates={T_STRUCTURE: ["name"]})
class SE_ConnectivesAnnotator(SEL_ListAnnotator):
    """
    Marks connectives such as "because" or "on the other hand", ignoring case.

    A connective of several words is marked as one structure. The context is not considered,
    so words that can also have another function, such as "as", are always marked.
    """

    STRUCTURE_NAME = "Connectives"
    LIST_FILES = {
        'de': 'connectives/connectives_de.txt',
        'en': 'connectives/connectives_en.txt',
    }

    def __init__(self, language=None):
        super().__init__(language)
        self.S = self.get_type(T_STRUCTURE)

    def _process(self, cas: Cas) -> bool:
        finder = PhraseFinder(self.read_list_for(cas, lowercase=True))
        tokens = list(cas.select(T_TOKEN))
        for start, end in finder.find([token.get_covered_text().lower() for token in tokens]):
            cas.add(self.S(begin=tokens[start].begin, end=tokens[end - 1].end, name=self.STRUCTURE_NAME))
        return True


@supported_languages('en')
@describes("Vocabulary", label="Easy words", creates={T_EASY_WORD: []})
class SE_EasyWordAnnotator(SEL_ListAnnotator):
    """Marks words as ``EasyWord`` if their lemma is among the 1,000 most frequent words of the British National Corpus."""

    LIST_FILES = {
        'en': 'easy_words/en_BNC_easy_words.txt',
    }

    def __init__(self, language=None, ts=None):
        super().__init__(language)
        self.EW = self.get_type(T_EASY_WORD)

    def _process(self, cas: Cas) -> bool:
        easy_words = self.read_list_for(cas)
        for lemma in cas.select(T_LEMMA):
            l_str = lemma.value
            # TODO punctuation currently counted as not easy word
            if l_str in easy_words:
                easy_word = self.EW(begin=lemma.get('begin'), end=lemma.get('end'))
                cas.add(easy_word)
                logger.debug("Found easy word: %s", l_str)
            else:
                logger.debug("Found not so easy word: %s", l_str)
        return True


@supported_languages('de')
@describes("Word classes", label="Nominalizations", creates={T_STRUCTURE: ["name"]})
class SE_NominalizationAnnotator(SEL_ListAnnotator):
    """
    Marks nouns whose lemma ends in a typical suffix of nominalizations, such as "Freiheit" or "Bewegung".

    Only the suffix counts, so nouns such as "Sprung" are marked as well.
    """

    STRUCTURE_NAME = "Nominalizations"
    LIST_FILES = {
        'de': 'nominalizations/nominalization_suffixes_de.txt',
    }
    # Common nouns only, no proper names
    NOUN_TAGS = {
        'de': 'NN',
    }

    def __init__(self, language=None):
        super().__init__(language)
        self.S = self.get_type(T_STRUCTURE)

    def _process(self, cas: Cas) -> bool:
        suffixes = tuple(self.read_list_for(cas))
        noun_tag = self.NOUN_TAGS[self.language_for(cas)]
        nouns = {(pos.begin, pos.end) for pos in cas.select(T_POS) if pos.PosValue == noun_tag}
        for lemma in cas.select(T_LEMMA):
            # [1:] because a suffix alone is not a nominalization
            if (lemma.begin, lemma.end) in nouns and str(lemma.value)[1:].endswith(suffixes):
                cas.add(self.S(begin=lemma.begin, end=lemma.end, name=self.STRUCTURE_NAME))
        return True


@supported_languages('de')
@describes("Vocabulary", label="Unknown words", creates={T_STRUCTURE: ["name"]})
class SE_OOV_Annotator(SEL_ListAnnotator):
    """
    Marks tokens that are not in the word list of the language (out of vocabulary) as ``OOV_Token``.

    Single letters, digits and tokens with punctuation are left out.

    :param case_sensitive: Compare the exact spelling. The first word of a sentence may still be capitalised.
    :param verbose: Print the tokens that are found.
    :param extra_known_tokens: Tokens that are accepted in addition to the list.
    """

    STRUCTURE_NAME = "OOV_Token"
    LIST_FILES = {
        'de': 'full_form/hunspell_dict_de.txt.zip',
    }

    def __init__(self, language=None, case_sensitive = False, verbose = False, extra_known_tokens=None):
        super().__init__(language)
        self.S = self.get_type(T_STRUCTURE)
        self.verbose = verbose
        self.case_sensitive = case_sensitive
        self.extra_known_tokens = set(extra_known_tokens) if extra_known_tokens else set()

    def _process(self, cas: Cas) -> bool:

        # store all sentence start offsets to speed up checks
        sentence_starts = {sentence.get('begin') for sentence in cas.select(T_SENT)}

        known_tokens = self.read_list_for(cas, lowercase=not self.case_sensitive)
        extra_known_tokens = self.extra_known_tokens
        if not self.case_sensitive:
            extra_known_tokens = {token.lower() for token in extra_known_tokens}

        for token in cas.select(T_TOKEN):
            token_begin = token.get('begin')
            token_end = token.get('end')
            token_text = token.get_covered_text()
            check_token = token_text if self.case_sensitive else token_text.lower()

            # single letter tokens are not considered OOV
            if len(check_token) < 2:
                continue

            # tokens only containing digits or punctuation are not considered OOV
            if is_digits_or_punct(check_token):
                continue

            # tokens containing punctuation (except apostrophes) are not considered OOV
            if contains_punct_except_apostrophe(check_token):
                continue

            if self.case_sensitive and token_begin in sentence_starts and token_text[:1].isupper():
                # the first word of a sentence is capitalized, so its lowercase form counts as well
                lowercased = token_text.lower()
                if lowercased in known_tokens or lowercased in extra_known_tokens:
                    continue

            if check_token not in known_tokens and check_token not in extra_known_tokens:
                if (self.verbose):
                    print(check_token)
                feature = self.S(name=self.STRUCTURE_NAME, begin=token_begin, end=token_end)
                cas.add(feature)

        return True
