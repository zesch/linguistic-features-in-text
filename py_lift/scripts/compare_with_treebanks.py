"""
Compare annotators with texts that were annotated by linguists (test sets of Universal Dependencies).

Needs the spaCy models. The treebanks are downloaded on first use and are not part of LiFT.
The results are in docs/accuracy.md. Update them if they change, and run count_for_list_page.py:

    python scripts/compare_with_treebanks.py            # a table of all comparisons
    python scripts/compare_with_treebanks.py de --details  # also the most frequent differences
"""
import argparse
import logging
import random
import urllib.request
from collections import Counter
from functools import partial
from typing import Callable, NamedTuple

from cassis import Cas

from py_lift.annotators.lists import SE_AuxiliaryVerbAnnotator, SE_FiniteVerbAnnotator, SE_ModalVerbAnnotator
from py_lift.dkpro import T_POS, T_SENT, T_STRUCTURE, T_TOKEN
from py_lift.downloads import download_folder
from py_lift.preprocessing import Spacy_Preprocessor
from py_lift.utils.core import load_lift_typesystem
from py_lift.utils.pos_tags import MAPPINGS, SPACY_TAGS, coarse_tag

RELEASE = "r2.19"
TREEBANKS = {
    "de": ("German-HDT", "de_hdt"),
    "en": ("English-EWT", "en_ewt"),
    "fr": ("French-GSD", "fr_gsd"),
    "sl": ("Slovenian-SSJ", "sl_ssj"),
    "tr": ("Turkish-BOUN", "tr_boun"),
}
SENTENCES = 2000  # a random sample, if the treebank has more
PER_DOCUMENT = 100


class Word(NamedTuple):
    begin: int
    end: int
    form: str
    lemma: str
    upos: str
    tag: str
    features: dict


class Comparison(NamedTuple):
    label: str
    annotator: Callable
    expected: dict[str, Callable[[Word], bool]]  # language -> whether a linguist would mark the word
    uses_tags: bool = True  # otherwise, there is no result with the tags of the treebank


def is_verb(word: Word) -> bool:
    return word.upos in ("VERB", "AUX")


def is_finite(word: Word) -> bool:
    return word.features.get("VerbForm") == "Fin"


COMPARISONS = [
    Comparison("Finite verbs", SE_FiniteVerbAnnotator, dict.fromkeys(("de", "en", "fr", "sl"), is_finite), uses_tags=False),
    Comparison('Finite verbs, `method="tags"`', partial(SE_FiniteVerbAnnotator, method="tags"),
               dict.fromkeys(("de", "en", "sl"), is_finite)),
    Comparison('Finite verbs, `method="words"`', partial(SE_FiniteVerbAnnotator, method="words"),
               dict.fromkeys(("de", "en"), is_finite), uses_tags=False),
    # All forms of the verbs that can be auxiliaries, as the annotator does not consider the context
    Comparison("Auxiliary verbs", SE_AuxiliaryVerbAnnotator, {
        "de": lambda word: word.tag.startswith("VA"),
        "en": lambda word: is_verb(word) and word.lemma in ("be", "have", "do"),
    }),
    Comparison("Modal verbs", SE_ModalVerbAnnotator, {"de": lambda word: word.tag.startswith("VM")}),
]


def read_treebank(language: str) -> list[tuple[str, list[Word]]]:
    repository, name = TREEBANKS[language]
    path = download_folder() / "treebanks" / f"{name}-{RELEASE}.conllu"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://raw.githubusercontent.com/UniversalDependencies/UD_{repository}/{RELEASE}/{name}-ud-test.conllu"
        with urllib.request.urlopen(url, timeout=60) as response:
            path.write_bytes(response.read())
    sentences = []
    for block in path.read_text(encoding="utf-8").strip().split("\n\n"):
        lines = block.split("\n")
        text = next(line for line in lines if line.startswith("# text = ")).removeprefix("# text = ")
        sentences.append((text, place_words(text, [line.split("\t") for line in lines if not line.startswith("#")])))
    if len(sentences) > SENTENCES:
        sentences = random.Random(0).sample(sentences, SENTENCES)
    return sentences


def place_words(text: str, rows: list[list[str]]) -> list[Word]:
    """Find the words in the text. The words of a contraction, such as "don't", are parts of it."""
    words, position, contraction, last = [], 0, None, 0
    for number, form, lemma, upos, tag, features, *_ in rows:
        if "." in number:  # a word that is not in the text
            continue
        if "-" in number:
            begin = text.index(form, position)
            contraction, last, position = (begin, begin + len(form)), int(number.split("-")[1]), begin
            continue
        begin = text.find(form, position)
        end = begin + len(form)
        if contraction and (begin < 0 or end > contraction[1]):
            begin, end = contraction  # it has another spelling in the contraction
        elif begin < 0:
            raise ValueError(f"'{form}' not found in: {text}")
        else:
            position = end
        pairs = (pair.split("=", 1) for pair in features.split("|") if "=" in pair)
        words.append(Word(begin, end, form, lemma, upos, tag, dict(pairs)))
        if contraction and int(number) == last:
            position, contraction = contraction[1], None
    return words


def documents(sentences):
    """Yield texts of several sentences with their words, which are placed in this text."""
    for i in range(0, len(sentences), PER_DOCUMENT):
        text, words = "", {}
        for sentence, its_words in sentences[i:i + PER_DOCUMENT]:
            for word in its_words:
                begin, end = word.begin + len(text), word.end + len(text)
                # Two words in the same place, such as "in" and "dem" in "im": the first one has the tag of the whole
                words.setdefault((begin, end), word._replace(begin=begin, end=end))
            text += sentence + "\n\n"  # a blank line ends a sentence
        yield text, words


def with_tags_of_treebank(text: str, words, language: str) -> Cas:
    cas = Cas(load_lift_typesystem())
    cas.sofa_string, cas.document_language = text, language
    Token, POS = (cas.typesystem.get_type(name) for name in (T_TOKEN, T_POS))
    for word in words.values():
        cas.add(POS(begin=word.begin, end=word.end, PosValue=word.tag))
        cas.add(Token(begin=word.begin, end=word.end))
    return cas


def marked(comparison: Comparison, cas: Cas) -> set[tuple[int, int]]:
    before = {structure.xmiID for structure in cas.select(T_STRUCTURE)}
    comparison.annotator().process(cas)
    found = [s for s in cas.select(T_STRUCTURE) if s.xmiID not in before]
    for structure in found:  # another method would not add them again
        cas.remove(structure)
    return {(s.begin, s.end) for s in found}


def share(part: int, whole: int) -> str:
    return f"{part / whole:.1%}" if whole else "–"


def compare(language: str, details: bool) -> tuple[list[str], str]:
    """Return the rows of the two tables."""
    sentences = read_treebank(language)
    comparisons = [comparison for comparison in COMPARISONS if language in comparison.expected]
    counts = {comparison.label: Counter() for comparison in comparisons}
    differences = {comparison.label: Counter() for comparison in comparisons}
    tags, tag_differences = Counter(), Counter()
    preprocessor = Spacy_Preprocessor(language)
    for text, words in documents(sentences):
        cas = preprocessor.run(text)
        checked = with_tags_of_treebank(text, words, language)
        for place in cas.select(T_POS):
            word = words.get((place.begin, place.end))
            if word:
                expected = SPACY_TAGS.get(word.upos, word.upos)
                tags.update(compared=1, same=place.coarseValue == expected,
                            best=coarse_tag(language, word.tag, word.upos) == expected)
                if place.coarseValue != expected:
                    tag_differences[f"{word.tag} {expected} -> {place.PosValue} {place.coarseValue}"] += 1
        for comparison in comparisons:
            label = comparison.label
            right = {place for place, word in words.items() if comparison.expected[language](word)}
            found = marked(comparison, cas)
            best = marked(comparison, checked) if comparison.uses_tags else set()
            counts[label].update(right=len(right), found=len(found), both=len(found & right),
                                 best=len(best), best_both=len(best & right))
            differences[label].update(f"missed {words[place].form.lower()} {words[place].tag}" for place in right - found)
            differences[label].update(f"wrong {text[slice(*place)].lower()} {words[place].tag if place in words else '(no word)'}"
                                      for place in found - right)
    lines = []
    for label, count in counts.items():
        lines.append(f"| {label} | {language} | {count['right']:,} | {share(count['both'], count['right'])} "
                     f"| {share(count['both'], count['found'])} | {share(count['best_both'], count['right'] if count['best'] else 0)} "
                     f"| {share(count['best_both'], count['best'])} |")
        if details:
            print(f"\n{label}, {language}:", *(f"  {n:5} {what}" for what, n in differences[label].most_common(25)), sep="\n")
    coarse = f"| {language} | {tags['compared']:,} | {share(tags['same'], tags['compared'])} | {share(tags['best'], tags['compared']) if language in MAPPINGS else '–'} |"
    if details:
        print(f"\nCoarse parts of speech, {language}:", *(f"  {n:5} {what}" for what, n in tag_differences.most_common(25)), sep="\n")
    return lines, coarse


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("languages", nargs="*", metavar="language", help=", ".join(TREEBANKS))
    parser.add_argument("--details", action="store_true", help="also show the most frequent differences")
    arguments = parser.parse_args()
    logging.getLogger("py_lift").setLevel(logging.ERROR)
    results = [compare(language, arguments.details) for language in arguments.languages or TREEBANKS]
    print("\n| Annotator | Language | Words to find | Found | Right | Found with checked tags | Right with checked tags |")
    print("|---|---|---|---|---|---|---|", *sorted(line for lines, _ in results for line in lines), sep="\n")
    print("\n| Coarse parts of speech | Words | Same tag | Same tag with checked tags |")
    print("|---|---|---|---|", *(coarse for _, coarse in results), sep="\n")


if __name__ == "__main__":
    main()
