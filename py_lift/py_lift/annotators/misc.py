import polars as pl
import logging
import re
from cassis import Cas
from cassis.typesystem import TypeNotFoundError

from py_lift.catalog import describes
from py_lift.decorators import supported_languages
from py_lift.downloads import downloaded_resource
from py_lift.utils.phrases import PhraseFinder
from py_lift.utils.resources import resource_path
from py_lift.utils.core import is_digits_or_punct, load_lift_typesystem, lookup_values, require_same_typesystem
from spellchecker import SpellChecker
from cassis.typesystem import TYPE_NAME_FS_ARRAY
from py_lift.dkpro import T_TOKEN, T_ANOMALY, T_SUGGESTION, T_LEMMA, T_POS, T_RWSE, T_SENT
from py_lift.annotators.api import SEL_BaseAnnotator
from pathlib import Path
from typing import ClassVar, Mapping, Union, List

logger = logging.getLogger(__name__)

@supported_languages('en', 'es', 'fr', 'pt', 'de', 'it', 'ru', 'ar', 'eu', 'lv', 'nl')
@describes("Spelling")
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

@supported_languages('de', 'en')
@describes("Vocabulary", requires="a download on first use")
class SE_AbstractnessAnnotator(SEL_BaseAnnotator):
    """
    Adds a rating of how abstract or concrete a word is to each lemma that is in the list.

    The ratings go from 0 (abstract) to 10 (concrete). The lists are downloaded on first use, see `py_lift.downloads`.
    Their licence does not allow commercial use.
    """

    # Language -> name in downloads.tsv, column of the words, column of the ratings
    RATINGS: ClassVar[Mapping[str, tuple[str, str, str]]] = {
        'de': ('abstractness_de', 'Word', 'AbstConc'),
        'en': ('abstractness_en', 'WORD', 'RATING'),
    }

    def __init__(self, language=None):
        super().__init__(language)
        if self.language:
            # Downloaded right away, so that a problem is reported before the documents are processed
            downloaded_resource(self.RATINGS[self.language][0])
        self.AC = self.get_type("org.lift.type.AbstractnessConcreteness")

    def _process(self, cas: Cas) -> bool:
        name, word_column, rating_column = self.RATINGS[self.language_for(cas)]
        lemmas = [lemma for lemma in cas.select(T_LEMMA) if lemma.value]
        ratings = lookup_values(
            downloaded_resource(name), (lemma.value for lemma in lemmas), word_column, rating_column
        )
        for lemma in lemmas:
            if lemma.value in ratings:
                anno = self.AC(begin=lemma.get('begin'), end=lemma.get('end'), value=ratings[lemma.value])
                cas.add(anno)
        return True

@supported_languages('en')
@describes("Vocabulary", requires="your own copy of the EVP list")
class SE_EvpCefrAnnotator(SEL_BaseAnnotator):
    """
    Annotates words and phrases with their CEFR level from the English Vocabulary Profile (EVP).

    The EVP list is not part of the published package, because its terms of use do not
    allow redistribution without permission.

    The level is a number from 1 (A1) to 6 (C2). If a word has several levels for its part of speech,
    or none, the lowest level of the word counts.

    Phrases such as "on the other hand" or "give up" are marked as a whole, also when inflected ("gave up").
    Their words are not annotated separately. Phrases that are interrupted ("turn it off"), or that contain
    alternatives in the list ("at/from the outset"), are not found.

    :param evp_file: CSV file with the columns 'word', 'pos' and 'level' (1 to 6 or A1 to C2).
        Defaults to the list in the LiFT repository.
    :param phrases: If False, only single words are annotated.
    """

    CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")

    def __init__(self, language=None, evp_file: Union[str, Path, None] = None, phrases: bool = True):
        super().__init__(language)

        if not evp_file:
            try:
                evp_file = resource_path("evp/EVP.csv")
            except FileNotFoundError as exc:
                raise FileNotFoundError(
                    "The English Vocabulary Profile is not included in this package for licence reasons. "
                    "Pass your own copy as 'evp_file' (CSV with the columns 'word', 'pos' and 'level')."
                ) from exc

        df = pl.read_csv(evp_file)

        self.pos_tag_map = {

            'CC': 'none',
            'CD': 'none',
            'DT': 'determiner',
            'EX': 'adverb',
            'FW': 'none',
            'IN': 'preposition',
            'JJ': 'adjective',
            'JJR': 'adjective',
            'JJS': 'adjective',
            'LS': 'none',
            'MD': 'verb',
            'NN': 'noun',
            'NNS': 'noun',
            'NNP': 'noun',
            'NNPS': 'noun',
            'PDT': 'determiner',
            'POS': 'none',
            'PRP': 'pronoun',
            'PRP$': 'pronoun',
            'RB': 'adverb',
            'RBR': 'adverb',
            'RBS': 'adverb',
            'RP': 'none',
            'SYM': 'none',
            'TO': 'none',
            'UH': 'none',
            'VB': 'verb',
            'VBD': "verb", 
            "VBG": "verb", 
            "VBN": "verb", 
            "VBP":"verb", 
            "VBZ": "verb", 
            "WDT": "determiner", 
            "WP": "pronoun", 
            "WP$": "determiner", 
            "WRB": "adverb"
        }

        # A word can have several levels per part of speech, one for each meaning. The lowest one counts.
        cefr_words: dict[str, dict[str, int]] = {}
        for word, pos, level in zip(df['word'], df['pos'], df['level']):
            levels = cefr_words.setdefault(str(word), {})
            level = self._parse_level(level)
            levels[str(pos)] = min(level, levels.get(str(pos), level))

        self.evp_cefr_words: dict[str, dict[str, int]] = cefr_words
        self.evp_phrases = self._collect_phrases(cefr_words) if phrases else {}
        self.phrase_finder = PhraseFinder(self.evp_phrases)
        self.T_evp_cefr = self.ts.get_type("org.lift.type.EvpCefr")

    @staticmethod
    def _collect_phrases(cefr_words: dict[str, dict[str, int]]) -> dict[str, tuple[str, int]]:
        """Return the phrases that can be found word by word, in lower case, with their part of speech and level."""
        phrases: dict[str, tuple[str, int]] = {}
        for entry, levels in cefr_words.items():
            pos, level = min(levels.items(), key=lambda kv: (kv[1], kv[0]))
            # Entries can contain variants and placeholders, e.g. "turn off sth or turn sth off",
            # or several parts, e.g. "on the one hand ... on the other hand"
            has_placeholder = re.search(r"\b(sth|sb)\b", entry)
            for variant in re.split(r" or | \.\.\. " if has_placeholder else r" \.\.\. ", entry):
                variant = re.sub(r"( \(?(sth|sb|sth/sb|sb/sth|(sth/)?doing sth)\)?)+$", "", variant.strip()).lower()
                if not re.fullmatch(r"[a-z'-]+( [a-z'-]+)+", variant) or re.search(r"\b(sth|sb)\b", variant):
                    continue
                if variant not in phrases or (level, pos) < phrases[variant][::-1]:
                    phrases[variant] = (pos, level)
        return phrases

    def _find_phrases(self, tokens: list, lemmas: list[str]) -> list[tuple[int, int, str]]:
        """Return the phrases as start, end and entry. Longer ones come first, then the exact wording, without overlaps."""
        found = []
        for priority, words in enumerate(([t.get_covered_text().lower() for t in tokens], lemmas)):
            for start, end in self.phrase_finder.find(words):
                found.append((start - end, priority, start, end, " ".join(words[start:end])))
        result, used = [], set()
        for _, _, start, end, entry in sorted(found):
            if used.isdisjoint(range(start, end)):
                used.update(range(start, end))
                result.append((start, end, entry))
        return sorted(result)

    @classmethod
    def _parse_level(cls, level: Union[str, int]) -> int:
        """Return the level as a number from 1 (A1) to 6 (C2)."""
        text = str(level).strip().upper()
        if text in cls.CEFR_LEVELS:
            return cls.CEFR_LEVELS.index(text) + 1
        if text in ("1", "2", "3", "4", "5", "6"):
            return int(text)
        raise ValueError(f"'{level}' is not a CEFR level. Use 1 to 6 or A1 to C2.")

    def _process(self, cas: Cas) -> bool:
        self.language_for(cas)  # an error if the document is not in English
        changed = False

        in_phrase = set()  # start positions of the words in phrases
        if self.evp_phrases:
            tokens = list(cas.select(T_TOKEN))
            lemma_at = {lemma.begin: str(lemma.value).lower() for lemma in cas.select(T_LEMMA)}
            lemmas = [lemma_at.get(token.begin, "") for token in tokens]
            for start, end, entry in self._find_phrases(tokens, lemmas):
                pos, level = self.evp_phrases[entry]
                cas.add(self.T_evp_cefr(begin=tokens[start].begin, end=tokens[end - 1].end, level=level, pos=pos))
                in_phrase.update(token.begin for token in tokens[start:end])
                changed = True

        for lemma in cas.select(T_LEMMA):
            if lemma.begin in in_phrase:
                continue
            t_str = str(lemma.value)
            word_dict = self.evp_cefr_words.get(t_str)
            if not word_dict:
                continue

            t_pos = next(iter(cas.select_covered(T_POS, lemma)), None)
            our_pos_value = None
            if t_pos is not None:
                pos_value = t_pos.get("PosValue")
                if isinstance(pos_value, str):
                    our_pos_value = self.pos_tag_map.get(pos_value)

            if our_pos_value and our_pos_value in word_dict:
                pos = our_pos_value
                level = word_dict[pos]
            else:
                # The lowest level counts. With equal levels, the first in the alphabet, so that the result is stable.
                pos, level = min(word_dict.items(), key=lambda kv: (kv[1], kv[0]))

            lemma_begin = lemma.get("begin")
            lemma_end = lemma.get("end")
            cefr_word = self.T_evp_cefr(begin=lemma_begin, end=lemma_end, level=level, pos=pos)
            cas.add(cefr_word)
            changed = True

        return changed
    
@supported_languages('de')
@describes("Word classes")
class SE_CoarsePosTagAnnotator(SEL_BaseAnnotator):
    """
    Replaces the fine-grained POS tags by coarse-grained ones, based on a mapping file.

    :param mapping: Name of the mapping file in ``data/pos_maps``, without ``.map``.
    :param remove_old: Remove the old POS tags.
    """

    def __init__(self, language=None, mapping: str = "de-stts-pos", remove_old: bool = True):
        super().__init__(language)
        self.pmap = self.read_pos_mapping(mapping)
        self.remove_old = remove_old

    def read_pos_mapping(self, mapping) -> dict:
        pmap = {}
        filename = Path(__file__).parent.parent / "data" / "pos_maps" / f"{mapping}.map"
        with open(filename, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key, value = line.split('=', 1)
                    pmap[key.strip()] = value.strip()
        return pmap

    def _process(self, cas: Cas) -> bool:
        self.language_for(cas)  # an error if the document is not in German

        for pos in cas.select(T_POS):
            fine_tag = pos.get('PosValue')

            # if fine_tag not in self.pos_mapping, default to '*'
            mapped_tag = fine_tag if fine_tag in self.pmap else "*"
            if mapped_tag != fine_tag:
                logger.warning(
                    "fine grained POS tag '%s' not found in mapping. Using '*' as coarse tag.",
                    fine_tag,
                )

            coarse_tag = self.pmap.get(mapped_tag)
            T = cas.typesystem.get_type(self.pmap['__META_TYPE_BASE__'] + coarse_tag)
            anno = T(begin=pos.get('begin'), end=pos.get('end'), PosValue=fine_tag)
            cas.add(anno)
            if self.remove_old:
                cas.remove(pos)

        return True

# TODO add language decorator and load language-specific resources
@describes("Spelling", requires="the extra `rwse`, and a language model and confusion sets for the language")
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

                    # Ensure proper spacing around mask token
                    masked_sentence = f"{prefix.rstrip()} {self.mask} {suffix.lstrip()}"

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