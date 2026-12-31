from collections import defaultdict
from typing import Iterable, List, Sequence, Tuple


class PhraseFinder:
    """
    Finds entries of one or more words in a sequence of words.

    The longest entry wins, and matches do not overlap: with the entries "so" and "so that",
    the words "so that" give one match.

    :param entries: Words or phrases, with spaces between the words.
    """

    def __init__(self, entries: Iterable[str]):
        self._by_first_word = defaultdict(set)
        for entry in entries:
            words = tuple(entry.split())
            if words:
                self._by_first_word[words[0]].add(words)

    def find(self, words: Sequence[str]) -> List[Tuple[int, int]]:
        """Return the matches as pairs of the first index and the index after the last word."""
        matches = []
        start = 0
        while start < len(words):
            candidates = self._by_first_word.get(words[start], ())
            length = max((len(c) for c in candidates if tuple(words[start:start + len(c)]) == c), default=0)
            if length:
                matches.append((start, start + length))
            start += length or 1
        return matches
