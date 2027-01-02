"""
Create the numbers for the page "How far does a list get?" (docs/lists.md) from the treebanks.

For each tag and each word, the files say how often spaCy finds it and how often it is right to mark it.
They contain no sentences. Needs the spaCy models. Run it again if the lists or the models change:

    python scripts/count_for_list_page.py
"""
import json
import logging
import re
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path

from cassis import Cas

from compare_with_treebanks import COMPARISONS, TREEBANKS, Word, documents, read_treebank
from py_lift.annotators.lists import SE_AuxiliaryVerbAnnotator, SE_FiniteVerbAnnotator
from py_lift.dkpro import T_TOKEN
from py_lift.preprocessing import Spacy_Preprocessor

FOLDER = Path(__file__).resolve().parents[2] / "docs" / "_static" / "lists"
LANGUAGES = ("de", "en", "fr", "sl")
# Name of the comparison -> method -> annotator with the list of LiFT
TASKS = {
    "Finite verbs": {
        "tags": partial(SE_FiniteVerbAnnotator, method="tags"),
        "words": partial(SE_FiniteVerbAnnotator, method="words"),
    },
    "Auxiliary verbs": {"words": SE_AuxiliaryVerbAnnotator},
}
# Words with letters, also "e-mail" and "'ll". No numbers and no addresses.
WORD = re.compile(r"['’]?[^\W\d_]+(?:['’-][^\W\d_]+)*['’]?")
EXAMPLES = 4


def words_of_spacy(cas: Cas) -> dict[tuple[int, int], Word]:
    words = {}
    for token in cas.select(T_TOKEN):
        features = dict(pair.split("=", 1) for pair in (token.morph.value or "").split("|") if pair)
        words[token.begin, token.end] = Word(token.begin, token.end, token.get_covered_text(), token.lemma.value,
                                             token.pos.coarseValue, token.pos.PosValue, features)
    return words


def list_of(annotator, language: str, method: str) -> list[str]:
    try:
        return sorted(annotator(language).read_list(lowercase=method == "words"))
    except ValueError:  # no list for this language
        return []


def count(language: str) -> dict:
    expected = {c.label: c.expected[language] for c in COMPARISONS if c.label in TASKS and language in c.expected}
    tags, forms = Counter(), Counter()
    total, found, right = Counter(), Counter(), Counter()
    by_tag, by_form = defaultdict(Counter), defaultdict(Counter)
    examples = defaultdict(lambda: (Counter(), Counter()))
    preprocessor = Spacy_Preprocessor(language)
    for text, checked in documents(read_treebank(language)):
        words = words_of_spacy(preprocessor.run(text))
        tags.update(word.tag for word in words.values())
        forms.update(word.form.lower() for word in words.values())
        for task, is_right in expected.items():
            places = {place for place, word in checked.items() if is_right(word)}
            # The reference: the same question, but answered by spaCy instead of the linguists
            marked = {place for place, word in words.items() if is_right(word)}
            total[task] += len(places)
            found[task] += len(marked)
            right[task] += len(marked & places)
            for place, word in words.items():
                by_tag[task][word.tag] += place in places
                by_form[task][word.form.lower()] += place in places
                examples[task, word.tag][place in places][word.form.lower()] += 1

    def best(counter: Counter) -> list[str]:
        readable = [(form, n) for form, n in counter.items() if WORD.fullmatch(form)]
        return [form for form, _ in sorted(readable, key=lambda item: (-item[1], item[0]))[:EXAMPLES]]

    result = {"treebank": TREEBANKS[language][0], "tasks": {}}
    shown = {form for form in forms if WORD.fullmatch(form)}
    for task in expected:
        lists = {method: list_of(annotator, language, method) for method, annotator in TASKS[task].items()}
        shown |= {form for form, n in by_form[task].items() if n and WORD.fullmatch(form)} | set(lists["words"]) & set(forms)
        result["tasks"][task] = {
            "total": total[task], "reference": [found[task], right[task]], "lists": lists,
            "words": {form: n for form, n in sorted(by_form[task].items()) if n and WORD.fullmatch(form)},
        }
        if "tags" in lists:
            result["tasks"][task]["tags"] = {
                tag: [n, by_tag[task][tag], best(examples[task, tag][True]), best(examples[task, tag][False])]
                for tag, n in sorted(tags.items())
            }
    # Most words are rare, so they are grouped by how often they occur
    groups = defaultdict(list)
    for form in sorted(shown):
        groups[forms[form]].append(form)
    result["words"] = {str(n): " ".join(group) for n, group in sorted(groups.items())}
    return result


def main() -> None:
    logging.getLogger("py_lift").setLevel(logging.ERROR)
    FOLDER.mkdir(parents=True, exist_ok=True)
    for language in LANGUAGES:
        # A script instead of JSON, so that the page also works if it is opened as a file
        data = json.dumps(count(language), ensure_ascii=False, separators=(",", ":"))
        path = FOLDER / f"{language}.js"
        path.write_bytes(
            f"// Created by py_lift/scripts/count_for_list_page.py from UD {TREEBANKS[language][0]}, licence CC BY-SA 4.0\n"
            f"listData.{language} = {data};\n".encode()
        )
        print(f"{path}: {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
