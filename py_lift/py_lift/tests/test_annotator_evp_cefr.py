import pytest
from py_lift.utils.core import load_lift_typesystem
from py_lift.tests.util import construct_cas
from py_lift.annotators.vocabulary import SE_EvpCefrAnnotator
from py_lift.utils import resources

def test_evp_cefr_annotator():
    cas = construct_cas(
        load_lift_typesystem(),
        "This is a test . A minimal metaphor . fake . fake .".split(),
        "this be a test . a minimal metaphor . fake . fake .".split(),
        "DT VBZ DT NN . DT JJ NN . JJ . NN .".split(),
    )

    SE_EvpCefrAnnotator("en").process(cas)

    assert [(a.get_covered_text(), a.level) for a in cas.select("org.lift.type.EvpCefr")] == [
        ("This", 1), ("is", 1), ("a", 1), ("test", 1),
        ("A", 1), ("minimal", 5), ("metaphor", 6),
        ("fake", 5), ("fake", 6),
    ]


def test_evp_file_can_be_passed(tmp_path):
    evp_file = tmp_path / "evp.csv"
    evp_file.write_text("word,pos,level\ntest,noun,3\n", encoding="utf-8")
    SE_EvpCefrAnnotator("en", evp_file=evp_file)


def test_missing_evp_list_is_explained(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "_REPO_DIR", tmp_path)
    monkeypatch.setattr(resources, "_BUNDLED_DIR", tmp_path)
    with pytest.raises(FileNotFoundError, match="evp_file"):
        SE_EvpCefrAnnotator("en")


def _annotate(tmp_path, rows, words, pos_tags):
    evp_file = tmp_path / "evp.csv"
    evp_file.write_text("word,pos,level\n" + "\n".join(rows) + "\n", encoding="utf-8")
    cas = construct_cas(load_lift_typesystem(), words, words, pos_tags)
    SE_EvpCefrAnnotator("en", evp_file=evp_file).process(cas)
    return [(a.get_covered_text(), a.level, a.pos) for a in cas.select("org.lift.type.EvpCefr")]


@pytest.mark.parametrize("rows", [
    ["light,verb,4", "light,noun,1", "light,adjective,2"],
    ["light,verb,B2", "light,noun,A1", "light,adjective,A2"],
])
def test_level_by_part_of_speech_or_lowest(tmp_path, rows):
    words = ["light", "light", "light"]
    assert _annotate(tmp_path, rows, words, ["VB", "JJ", "RB"]) == [
        ("light", 4, "verb"),
        ("light", 2, "adjective"),
        ("light", 1, "noun"),  # no adverb in the list, so the lowest level counts
    ]


def test_lowest_level_of_several_meanings(tmp_path):
    assert _annotate(tmp_path, ["run,verb,5", "run,verb,1", "run,verb,3"], ["run"], ["VB"]) == [("run", 1, "verb")]


def test_equal_levels_give_a_stable_result(tmp_path):
    assert _annotate(tmp_path, ["fast,verb,2", "fast,adverb,2"], ["fast"], ["NN"]) == [("fast", 2, "adverb")]


def test_unknown_level_is_reported(tmp_path):
    with pytest.raises(ValueError, match="'7' is not a CEFR level"):
        _annotate(tmp_path, ["run,verb,7"], ["run"], ["VB"])


PHRASES = [
    "on the one hand ... on the other hand,phrase,3", "hand,noun,1", "other,adjective,2",
    "give up,phrasal verb,4", "give up,phrasal verb,3", "give,verb,1",
    "turn off sth or turn sth off,phrasal verb,2", "turn,verb,1",
    "look forward to sth/doing sth,phrasal verb,3",
    "at/from the outset,phrase,6", "outset,noun,6",
]


def _annotate_phrases(tmp_path, text, lemmas, **parameters):
    evp_file = tmp_path / "evp.csv"
    evp_file.write_text("word,pos,level\n" + "\n".join(PHRASES) + "\n", encoding="utf-8")
    tokens = text.split()
    cas = construct_cas(load_lift_typesystem(), tokens, lemmas.split(), ["X"] * len(tokens))
    SE_EvpCefrAnnotator("en", evp_file=evp_file, **parameters).process(cas)
    return [(a.get_covered_text(), a.level) for a in cas.select("org.lift.type.EvpCefr")]


@pytest.mark.parametrize("text, lemmas, expected", [
    ("On the other hand , my hand", "on the other hand , my hand", [("On the other hand", 3), ("hand", 1)]),
    ("They gave up", "they give up", [("gave up", 3)]),  # inflected, lowest of two levels
    ("Turn off the light", "turn off the light", [("Turn off", 2)]),
    ("Looking forward to it", "look forward to it", [("Looking forward to", 3)]),
    ("Turn it off", "turn it off", [("Turn", 1)]),  # interrupted phrases are not found
    ("from the outset", "from the outset", [("outset", 6)]),  # neither are alternatives in the list
])
def test_phrases(tmp_path, text, lemmas, expected):
    assert _annotate_phrases(tmp_path, text, lemmas) == expected


def test_phrases_can_be_switched_off(tmp_path):
    text = "On the other hand"
    assert _annotate_phrases(tmp_path, text, text.lower(), phrases=False) == [("other", 2), ("hand", 1)]
