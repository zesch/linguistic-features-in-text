from py_lift.utils.phrases import PhraseFinder


def _find(entries, text):
    words = text.split()
    return [" ".join(words[start:end]) for start, end in PhraseFinder(entries).find(words)]


def test_longest_entry_wins():
    assert _find(["so", "so that", "that is why"], "so that is why so") == ["so that", "so"]
    assert _find(["so", "so that is"], "so that was") == ["so"]


def test_phrase_at_the_end():
    assert _find(["on the other hand"], "but on the other hand") == ["on the other hand"]
    assert _find(["on the other hand"], "on the other") == []


def test_no_entries_or_words():
    assert _find([], "a b") == []
    assert _find(["a", ""], "") == []
