import http.client
import inspect
import json
import re
import threading

import pytest

pytest.importorskip("cas_visualizer", reason="requires the extra 'workbench'")

from py_lift import extractors
from py_lift.catalog import TOPICS
from py_lift.dkpro import T_FEATURE, T_STRUCTURE, T_TOKEN
from py_lift.extractors import FEL_AnnotationCounter, FEL_FeatureValueCounter
from py_lift.tests.saved_input import TEXTS, load_saved
from py_lift.tests.test_catalog import classes
from py_lift.workbench import analysis, display, server

TEXT_LANGUAGES = {"de", "en", "fr", "sl", "tr"}
DE, EN = "de_spelling_errors", "en_noun_phrases"


@pytest.fixture(autouse=True)
def saved_documents(monkeypatch, tmp_path):
    """Use saved documents instead of spaCy models, and no lists that were downloaded before."""
    documents = {text: name for name, (_, text) in TEXTS.items()}

    class SavedPreprocessor:
        def __init__(self, language):
            pass

        def run(self, text):
            return load_saved(documents.get(text, "de_example"))

    monkeypatch.setattr(analysis, "_preprocessor", SavedPreprocessor)
    monkeypatch.setenv("PY_LIFT_DOWNLOADS", str(tmp_path))


def run(name):
    language, text = TEXTS[name]
    return list(analysis.analyse(text, language))


def of_kind(results, kind):
    return [result for result in results if result["kind"] == kind]


@pytest.mark.parametrize("name", TEXTS)
def test_everything_that_is_available_gets_a_result(name):
    results = run(name)
    plan, done = results[0], results[-1]
    assert (plan["kind"], done["kind"]) == ("plan", "done")
    assert not of_kind(results, "failed")
    available = [entry["id"] for entry in plan["annotators"] + plan["features"] if not entry["unavailable"]]
    assert sorted(available) == sorted(r["id"] for r in results if r["kind"] in ("found", "values"))
    json.dumps(results, allow_nan=False)
    assert {entry["family"] for entry in plan["features"]} <= {family["id"] for family in plan["families"]}


def test_all_annotators_and_features_are_listed_separately():
    plan = run(DE)[0]
    annotators = {entry["id"] for entry in plan["annotators"]}
    features = {entry["id"] for entry in plan["features"]}
    assert {cls.__name__ for cls in classes("SE_")} <= annotators
    assert {cls.__name__ for cls in classes("FE_") if not hasattr(cls, "features")} <= features
    assert not annotators & features
    assert {entry["topic"] for entry in plan["annotators"] + plan["features"]} <= {"", *TOPICS}


def test_reasons_why_something_is_not_available():
    reasons = {entry["id"]: entry["unavailable"] for entry in run(DE)[0]["annotators"]}
    assert reasons["SE_ModalVerbAnnotator"] == ""
    assert reasons["SE_EasyWordAnnotator"] == "language"
    assert "py_lift.downloads abstractness_de" in reasons["SE_AbstractnessAnnotator"]
    assert "rwse" in reasons["SE_RWSE_Annotator"]


def test_result_of_an_annotator():
    found = {result["id"]: result for result in of_kind(run(DE), "found")}
    assert found["SE_SpellErrorAnnotator"]["number"] == 4
    assert "→" in found["SE_SpellErrorAnnotator"]["views"]["highlight"]


def test_replaced_tags_do_not_change_other_results():
    verbs = {r["id"]: r["number"] for r in of_kind(run("de_example"), "found")}
    assert verbs["SE_FiniteVerbAnnotator"] == 2


def test_one_problem_does_not_hide_the_other_results(monkeypatch):
    from py_lift.annotators.lists import SE_FiniteVerbAnnotator

    def fail(self, cas):
        raise ValueError("broken")

    monkeypatch.setattr(SE_FiniteVerbAnnotator, "_process", fail)
    results = run(DE)
    assert [(r["id"], r["message"]) for r in of_kind(results, "failed")] == [("SE_FiniteVerbAnnotator", "broken")]
    assert results[-1]["kind"] == "done"


@pytest.mark.parametrize("name", ["de_example", EN])
def test_shown_code_gives_the_shown_results(name):
    results = run(name)
    values = {r["id"]: [value for _, value in r["values"]] for r in of_kind(results, "values")}
    for feature in results[0]["features"]:
        if feature["unavailable"]:
            continue
        cas = load_saved(name)
        exec(feature["code"], {"cas": cas})
        calculated = {f.name: f.value for f in cas.select(T_FEATURE)}
        if feature["id"] in calculated:
            calculated = {feature["id"]: calculated[feature["id"]]}
        assert sorted(values[feature["id"]]) == pytest.approx(sorted(calculated.values())), feature["id"]


@pytest.mark.parametrize("name", ["de_example", EN])
def test_generic_extractors_give_the_same_results(name):
    results = run(name)
    values = {r["id"]: sorted(value for _, value in r["values"]) for r in of_kind(results, "values")}
    features = [f for f in results[0]["features"] if f["generic"] and not f["unavailable"]]
    assert {"FE_TokenCount", "FE_TokensPerSentence", "FE_AverageTokenLength", "FE_TreeMaxDepthStats"} <= {f["id"] for f in features}
    for feature in features:
        cas = load_saved(name)
        for needed in feature["needs"]:
            exec(next(e["code"] for e in results[0]["annotators"] if e["id"] == needed), {"cas": cas})
        eval(feature["generic"], vars(extractors)).extract(cas)
        assert sorted(f.value for f in cas.select(T_FEATURE)) == pytest.approx(values[feature["id"]]), feature["id"]


@pytest.mark.parametrize("name", ["de_example", DE, EN])
def test_numbers_for_own_features_are_those_of_the_generic_extractors(name):
    results = run(name)
    cas = load_saved(name)
    annotators = {entry["id"]: entry for entry in results[0]["annotators"]}
    types = of_kind(results, "type")
    for source in sorted({source for t in types for source in t["sources"]}):
        exec(annotators[source]["code"], {"cas": cas})
    for t in types:
        assert t["number"] == FEL_AnnotationCounter(t["type"]).count(cas)
        assert t["different"] == FEL_AnnotationCounter(t["type"], unique=True).count(cas)
        for attribute, values in t["values"].items():
            for value in values:
                assert value["number"] == FEL_FeatureValueCounter(t["type"], attribute, value["value"]).count(cas), value
    structures = next(t for t in types if t["type"] == "Structure")["values"]["name"]
    assert {"FiniteVerb"} <= {s["value"] for s in structures} or name == DE
    # FE_CasToTree adds these, but they belong to no annotator
    assert not {"LSK", "RSK"} & {s["value"] for s in structures}


@pytest.mark.parametrize("name", TEXTS)
def test_parts_of_speech_have_the_color_of_their_word_class(name):
    html = next(r["views"]["highlight"] for r in of_kind(run(name), "found") if r["id"] == "Parts of speech")
    assert display.WORD_CLASSES["Nouns"][0] in html
    assert ">Nouns</li>" in html


def test_sentences_are_shown_as_a_list():
    found = {result["id"]: result["views"] for result in of_kind(run("de_two_sentences"), "found")}
    assert found["Sentences"]["list"].count("<li>") == 2
    assert "<b>maxDepth " in found["SE_TreeStructureAnnotator"]["list"]


def test_default_style():
    found = {result["id"]: list(result["views"]) for result in of_kind(run("de_example"), "found")}
    assert found["Tokens"] == ["highlight", "underline"]
    assert found["Lemmas"] == ["underline", "highlight"]
    assert found["Dependencies"] == ["tree"]


def test_overlapping_annotations_are_only_underlined():
    cas = load_saved("de_example")
    assert display.views(cas, cas.select(T_TOKEN))["highlight"].count("<mark") == len(cas.select(T_TOKEN))
    cas.add(cas.typesystem.get_type(T_STRUCTURE)(begin=0, end=7, name="A"))
    cas.add(cas.typesystem.get_type(T_STRUCTURE)(begin=4, end=11, name="B"))
    assert list(display.views(cas, cas.select(T_STRUCTURE))) == ["underline"]


def test_long_texts_are_shown_completely(monkeypatch):
    def text_of(html):
        return re.sub(r"<[^>]*>", "", html)

    cas = load_saved("de_two_sentences")
    annotations = list(cas.select(T_TOKEN))
    whole = display.spans_as_html(cas, annotations)
    monkeypatch.setattr(display, "PART_LENGTH", 1)
    parts = display.spans_as_html(cas, annotations)
    assert (whole.count("<div"), parts.count("<div")) == (1, 2)
    assert text_of(whole) == text_of(parts) == cas.sofa_string

    # An annotation across both sentences must not be split
    cas.add(cas.typesystem.get_type(T_STRUCTURE)(begin=0, end=len(cas.sofa_string), name="Both"))
    assert display.spans_as_html(cas, cas.select(T_STRUCTURE)).count("<div") == 1


def test_short_names():
    assert analysis._short_names(["Token_length_min", "Token_length_max"]) == ["min", "max"]
    assert analysis._short_names(["Ratio_F1_PER_Token", "Ratio_OOV_PER_Token"]) == ["F1", "OOV"]
    assert analysis._short_names(["Token_COUNT"]) == [""]


def test_page_knows_all_kinds_of_results():
    page = (inspect.getfile(server).removesuffix("server.py") + "page.html")
    with open(page, encoding="utf-8") as file:
        text = file.read()
    assert text.count("/*SETTINGS*/null") == 1
    assert set(re.findall(r'(?:src|href)="(.*?)"', text)) == {"logo.png"}, "The page must work without internet access"


@pytest.fixture
def address():
    running = server.create_server(0)
    thread = threading.Thread(target=running.serve_forever)
    thread.start()
    yield "127.0.0.1", running.server_port
    running.shutdown()
    running.server_close()
    thread.join()


def ask(address, method, path, body=None, **headers):
    connection = http.client.HTTPConnection(*address, timeout=30)
    connection.request(method, path, body, headers)
    response = connection.getresponse()
    content = response.read().decode("utf-8")
    connection.close()
    return response.status, content


def analyse(address, **request):
    status, content = ask(address, "POST", "/analyse", json.dumps(request), **{"Content-Type": "application/json"})
    assert status == 200
    return [json.loads(line) for line in content.splitlines()]


def test_server_returns_the_page_and_results(address):
    status, page = ask(address, "GET", "/")
    assert status == 200 and '"Vocabulary"' in page
    assert ask(address, "GET", "/other")[0] == 404
    connection = http.client.HTTPConnection(*address, timeout=30)
    connection.request("GET", "/logo.png")
    assert connection.getresponse().read().startswith(b"\x89PNG")
    connection.close()

    results = analyse(address, text=TEXTS["de_noun_phrases"][1])
    assert results[0]["language"] == "de" and results[-1]["kind"] == "done"


@pytest.mark.parametrize("request_, message", [
    ({"text": "  "}, "enter a text"),
    ({"text": "x" * (server.MAX_CHARACTERS + 1)}, "too long"),
    ({"text": "123 ???"}, "could not be detected"),
    ({"text": "Een tekst.", "language": "nl"}, "no preprocessing"),
])
def test_server_explains_problems(address, request_, message):
    [result] = analyse(address, **request_)
    assert result["kind"] == "error" and message in result["message"]


def test_unsupported_language_is_mentioned(address):
    note, plan, *_ = analyse(address, text="Dit is een Nederlandse zin over het weer en de zon.")
    assert note == {"kind": "note", "detected": "nl"}
    assert plan["language"] in TEXT_LANGUAGES


def test_server_rejects_other_websites(address):
    body = json.dumps({"text": "Ein Text."})
    json_type = {"Content-Type": "application/json"}
    assert ask(address, "POST", "/analyse", body, **{"Content-Type": "text/plain"})[0] == 404
    assert ask(address, "POST", "/analyse", body, Host="example.org", **json_type)[0] == 403
    assert ask(address, "GET", "/", Host="example.org:8501")[0] == 403
    assert ask(address, "POST", "/analyse", "no json", **json_type)[0] == 400
