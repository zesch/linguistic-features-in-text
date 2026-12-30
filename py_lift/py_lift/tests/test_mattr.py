import pytest

from py_lift.dkpro import T_FEATURE
from py_lift.extractors import FE_MATTR
from py_lift.tests.util import construct_cas
from py_lift.utils.core import load_lift_typesystem

# Words: a A b c | nouns: a A c a
TOKENS = ["a", "A", ",", "b", "c", "7", "a"]
TAGS = ["NN", "NN", "$,", "VV", "NE", "CARD", "NN"]


def _features(extractor, tokens=TOKENS, tags=TAGS):
    cas = construct_cas(load_lift_typesystem(), tokens, tokens, tags)
    added = extractor.extract(cas)
    features = {f.name: f.value for f in cas.select(T_FEATURE)}
    assert added == bool(features)
    return features


def test_all_words():
    # a A b | A b c | b c a
    assert _features(FE_MATTR(window_size=3)) == {
        "MATTR_3_mean": pytest.approx((2 / 3 + 1 + 1) / 3),
        "MATTR_3_stddev": pytest.approx(0.157135, abs=1e-6),
    }


def test_text_shorter_than_window():
    assert _features(FE_MATTR(window_size=50)) == {"MATTR_50_mean": 3 / 5, "MATTR_50_stddev": 0}


def test_part_of_speech_in_windows_of_tokens():
    # a A | A - | - c | c a
    features = _features(FE_MATTR(window_size=2, pos_tags=["NN", "NE"], pos_name="noun"))
    assert features["MATTR_noun_2_tokens_mean"] == pytest.approx((0.5 + 1 + 1 + 1) / 4)

    # The windows without a verb do not count
    assert _features(FE_MATTR(window_size=2, pos_tags="VV"))["MATTR_VV_2_tokens_mean"] == 1


def test_part_of_speech_in_windows_of_instances():
    # a A | A c | c a
    features = _features(FE_MATTR(window_size=2, pos_tags=["NN", "NE"], window="instances"))
    assert features["MATTR_NE_NN_2_instances_mean"] == pytest.approx((0.5 + 1 + 1) / 3)


def test_no_words():
    assert _features(FE_MATTR(pos_tags="ADJA")) == {}
    assert _features(FE_MATTR(), tokens=["1", "."], tags=["CARD", "$."]) == {}


@pytest.mark.parametrize("parameters", [{"window_size": 0}, {"window": "words"}])
def test_invalid_parameters(parameters):
    with pytest.raises(ValueError):
        FE_MATTR(**parameters)
