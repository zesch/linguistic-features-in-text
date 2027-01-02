"""The page "How far does a list get?" has to fit to the lists and to the table in docs/accuracy.md."""
import json
import re
from functools import partial
from pathlib import Path

import pytest

from py_lift.annotators.lists import SE_AuxiliaryVerbAnnotator, SE_FiniteVerbAnnotator

DOCS = Path(__file__).parents[3] / "docs"
LANGUAGES = {"de": "German", "en": "English", "fr": "French", "sl": "Slovenian"}
ANNOTATORS = {
    ("Finite verbs", "tags"): partial(SE_FiniteVerbAnnotator, method="tags"),
    ("Finite verbs", "words"): partial(SE_FiniteVerbAnnotator, method="words"),
    ("Auxiliary verbs", "words"): SE_AuxiliaryVerbAnnotator,
}
RUN_AGAIN = "Run scripts/count_for_list_page.py and scripts/compare_with_treebanks.py again"

pytestmark = pytest.mark.skipif(not DOCS.exists(), reason="the documentation is only in the repository")


def read(language):
    script = (DOCS / "_static" / "lists" / f"{language}.js").read_text(encoding="utf-8")
    return json.loads(script.split(" = ", 1)[1].rstrip().removesuffix(";"))


def row_of_the_table(name, language):
    table = (DOCS / "accuracy.md").read_text(encoding="utf-8")
    cells = re.search(rf"^\| {re.escape(name)} \| {LANGUAGES[language]} \| (.*) \|$", table, re.MULTILINE).group(1).split(" | ")
    return int(cells[0].replace(",", "")), *cells[1:3]


def percent(part, whole):
    return f"{part / whole:.1%}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_numbers_fit_to_the_lists_and_the_table(language):
    data = read(language)
    counts = {word: int(n) for n, words in data["words"].items() for word in words.split()}
    for task, numbers in data["tasks"].items():
        total = numbers["total"]
        if task == "Finite verbs":
            found, right = numbers["reference"]
            assert row_of_the_table(task, language) == (total, percent(right, total), percent(right, found)), RUN_AGAIN
        for method, entries in numbers["lists"].items():
            if not entries:  # LiFT has no list for this language
                with pytest.raises(ValueError):
                    ANNOTATORS[task, method](language)
                continue
            assert set(entries) == ANNOTATORS[task, method](language).read_list(lowercase=method == "words"), RUN_AGAIN
            if method == "tags":
                found, right = (sum(numbers["tags"].get(entry, [0, 0])[i] for entry in entries) for i in (0, 1))
            else:
                found = sum(counts.get(entry, 0) for entry in entries)
                right = sum(numbers["words"].get(entry, 0) for entry in entries)
            name = task if task == "Auxiliary verbs" else f'{task}, `method="{method}"`'
            assert row_of_the_table(name, language) == (total, percent(right, total), percent(right, found)), RUN_AGAIN


@pytest.mark.parametrize("language", LANGUAGES)
def test_data_contains_no_addresses(language):
    assert not re.search(r"@|://|www\.", json.dumps(read(language), ensure_ascii=False))
