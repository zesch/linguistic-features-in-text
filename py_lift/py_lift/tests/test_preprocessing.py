
import pytest
import spacy
from spacy.tokens import Doc
from py_lift.utils.core import load_lift_typesystem
from cassis import Cas, load_cas_from_xmi
from py_lift.preprocessing import BLANK_LINES, Spacy_Preprocessor
from py_lift.dkpro import T_TOKEN, T_POS, T_DEP, T_SENT, T_MORPH_FEATURES, T_NOUN_CHUNK, T_FEATURE
from py_lift.extractors import FE_NounPhrasesPerSentence, FEL_AnnotationCounter, FEL_Length
from py_lift.utils.conllu import cas_to_str
from py_lift.tests.saved_input import FOLDER, TEXTS, load_saved, preprocess

def test_undetected_language_is_reported():
    with pytest.raises(ValueError, match="could not be detected"):
        Spacy_Preprocessor().run("123 456")

def test_detected_language_without_model_is_reported():
    with pytest.raises(ValueError, match="detected as 'nl', which is not supported"):
        Spacy_Preprocessor().run("Dit is een kleine test van de taal.")

def test_model_name_needs_a_language():
    with pytest.raises(ValueError, match="together with 'language'"):
        Spacy_Preprocessor(model_name="de_core_news_sm")

@pytest.mark.parametrize("text, expected", [
    ("Der Titel\nDas ist gut.", "Der Titel Das ist gut."),
    ("eine Zeile\r\nnoch eine", "eine Zeile noch eine"),
    ("Absatz eins.\n\n\tAbsatz  zwei.\n", "Absatz eins. Absatz zwei."),
    (" \n ", ""),
])
def test_single_spaced_text_knows_its_positions(text, expected):
    cleaned, positions = Spacy_Preprocessor._single_spaced(text)
    assert cleaned == expected
    assert len(positions) == len(cleaned)
    assert all(char == " " or text[position] == char for char, position in zip(cleaned, positions))


@pytest.mark.parametrize("text, expected", [
    ("Titel\r\n\n\tText  mit\nZeilen ", "Titel\r\n\n\tText  mit\nZeilen "),
    ("ohne\x00 Steuer\x07zeichen", "ohne Steuerzeichen"),
    ("Seite eins\x0cSeite zwei", "Seite eins Seite zwei"),
])
def test_stored_text_survives_saving(text, expected):
    cas = Cas(load_lift_typesystem())
    cas.sofa_string = Spacy_Preprocessor._storable(text)
    assert cas.sofa_string == expected
    assert load_cas_from_xmi(cas.to_xmi(), cas.typesystem).sofa_string == expected


TEXT_WITH_LINES = "Mein  Ferientag\n\nIch war mit meiner\nFamilie am Meer.\r\n\tEs war sehr schön.\n"


@pytest.mark.requires_models
def test_positions_refer_to_the_original_text():
    cas = Spacy_Preprocessor("de").run(TEXT_WITH_LINES)
    assert cas.sofa_string == TEXT_WITH_LINES
    tokens = [token.get_covered_text() for token in cas.select(T_TOKEN)]
    assert tokens == ["Mein", "Ferientag", "Ich", "war", "mit", "meiner", "Familie", "am", "Meer", ".",
                      "Es", "war", "sehr", "schön", "."]
    assert [s.get_covered_text() for s in cas.select(T_SENT)][-1] == "Es war sehr schön."
    assert "meiner\nFamilie" in [chunk.get_covered_text() for chunk in cas.select(T_NOUN_CHUNK)]


@pytest.mark.requires_models
def test_single_line_breaks_do_not_change_the_analysis():
    preprocessor = Spacy_Preprocessor("de")
    results = []
    text_with_lines = TEXT_WITH_LINES.replace("\n\n", "\n")
    for text in (text_with_lines, " ".join(text_with_lines.split())):
        cas = preprocessor.run(text)
        for extractor in (FEL_Length(T_SENT), FEL_Length(T_NOUN_CHUNK), FEL_AnnotationCounter(T_NOUN_CHUNK, unique=True)):
            extractor.extract(cas)
        results.append((
            [(pos.PosValue, pos.get_covered_text()) for pos in cas.select(T_POS)],
            [(dep.DependencyType, dep.Governor.id, dep.Dependent.id) for dep in cas.select(T_DEP)],
            [(feature.name, feature.value) for feature in cas.select(T_FEATURE)],
            [cas_to_str(cas, sentence).splitlines()[1] for sentence in cas.select(T_SENT)],
        ))
    assert results[0] == results[1]


@pytest.mark.parametrize("between, expected", [
    ("\n\n", True), ("\r\n\r\n", True), ("\n \t\n", True), ("\n\n\n", True), ("\r\r", True),
    ("\n", False), ("\r\n", False), (" \n\t", False), ("  ", False),
])
def test_blank_line(between, expected):
    assert bool(BLANK_LINES.search(between)) == expected


@pytest.mark.requires_models
@pytest.mark.parametrize("language, sentences", [
    ("de", ["Mein schönster Ferientag", "Gestern war ich am Meer.", "Das Wasser war sehr warm."]),
    ("en", ["My best holiday", "Yesterday I was at the sea.", "The water was very warm."]),
    ("fr", ["Mes plus belles vacances", "Hier, j'étais à la mer.", "L'eau était très chaude."]),
    ("sl", ["Moj najlepši dan", "Včeraj sem bil na morju.", "Voda je bila zelo topla."]),
    ("tr", ["En güzel tatilim", "Dün denize gittim.", "Su çok sıcaktı."]),
])
def test_blank_line_ends_a_sentence(language, sentences):
    heading, first, second = sentences
    first_lines = first.replace(" ", "\n", 1)
    cas = Spacy_Preprocessor(language).run(f"{heading}\n\n{first_lines} {second}")
    assert [s.get_covered_text() for s in cas.select(T_SENT)] == [heading, first_lines, second]
    # No word depends on a word of another sentence
    for sentence in cas.select(T_SENT):
        for dep in cas.select_covered(T_DEP, sentence):
            assert sentence.begin <= dep.Governor.begin < sentence.end


@pytest.mark.requires_models
def test_language_is_detected_for_each_text():
    preprocessor = Spacy_Preprocessor()
    texts = {"de": "Das ist ein kurzer Text.", "en": "This is a short text.", "fr": "Ceci est un texte court."}
    for language, text in texts.items():
        cas = preprocessor.run(text)
        assert cas.document_language == language
        pos = [p.PosValue for p in cas.select(T_POS)]
        assert pos == [p.PosValue for p in Spacy_Preprocessor(language).run(text).select(T_POS)]

@pytest.mark.requires_models
def test_spacy_preprocessing():
    ts = load_lift_typesystem()
    text = "Demokratie ist eher abstrakt. Leben ist konkret."
    spacy = Spacy_Preprocessor(language='de')
    cas = spacy.run(text)

    gold_tokens = ["Demokratie", "ist", "eher", "abstrakt", ".", "Leben", "ist", "konkret", "."]
    gold_lemmas = ["Demokratie", "sein", "eher", "abstrakt", ".", "Leben", "sein", "konkret", "."]
    gold_pos = ["NN", "VAFIN", "ADV", "ADJD", "$.", "NN", "VAFIN", "ADJD", "$."]
    gold_sentences = [[0, 29], [30, 48]]
    gold_tok_index = [[0, 10], [11, 14], [15, 19], [20, 28], [28, 29], [30, 35], [36, 39], [40, 47], [47, 48]]
    gold_dep = [
                [gold_tokens[1], gold_tokens[0], 'nsubj', 'basic'],
                [gold_tokens[1], gold_tokens[1], 'ROOT', 'basic'],
                [gold_tokens[3], gold_tokens[2], 'cop', 'basic'],
                [gold_tokens[1], gold_tokens[3], 'advmod', 'basic'],
                [gold_tokens[1], gold_tokens[4], 'punct', 'basic'],
                [gold_tokens[6], gold_tokens[5], 'nsubj', 'basic'],
                [gold_tokens[6], gold_tokens[6], 'ROOT', 'basic'],
                [gold_tokens[6], gold_tokens[7], 'cop', 'basic'],
                [gold_tokens[6], gold_tokens[8], 'punct', 'basic']]
    
    assert all([a.get_covered_text() == b for a, b in zip(cas.select(T_TOKEN), gold_tokens)])
    assert all([a.get('PosValue') == b for a, b in zip(cas.select(T_POS), gold_pos)])

    found_sents = []
    for sent in cas.select(T_SENT):
        print([sent.begin, sent.end])
        found_sents.append([sent.begin, sent.end])
    for i in range(len(found_sents)):
        assert found_sents[i] == gold_sentences[i]



    # TODO really check all deps
    found_dep = []
    for dep in cas.select(T_DEP):
        print(dep)
        found_dep.append([cas.sofa_string[dep.Governor.begin: dep.Governor.end],
                                 cas.sofa_string[dep.Dependent.begin: dep.Dependent.end],
                                 #TODO spacy dependencytype mapping to dkpro dependencytype
                                 #dep.DependencyType,
                                 dep.flavor])
        #assert dep.get('Dependent') is not None
        #assert dep.get('Governor') is not None
    for i in range(len(found_dep)):
        assert found_dep[i] == [gold_dep[i][0], gold_dep[i][1], gold_dep[i][3]]

@pytest.mark.requires_models
def test_spacy_tr():
    ts = load_lift_typesystem()
    text = "Okulda Türkçe öğrendim ama çok kötü konuşuyorum."
    spacy = Spacy_Preprocessor(language='tr')
    cas = spacy.run(text)

@pytest.mark.requires_models
def test_spacy_prepro_en():
    text = 'This is a test. A small one.'
    ts = load_lift_typesystem()
    spacy = Spacy_Preprocessor(language='en')
    cas = spacy.run(text)

    expected_token = [[0,4], [5,7], [8,9], [10,14], [14,15], [16,17], [18,23], [24,27], [27,28]]
    expected_sentences = [[0,15], [16,28]]
    expected_pos = [
        ['DT', 0, 4],
        ['VBZ', 5, 7],
        ['DT', 8, 9],
        ['NN', 10, 14],
        ['.', 14, 15],
        ['DT', 16, 17],
        ['JJ', 18, 23],
        ['NN', 24, 27],
        ['.', 27, 28]]
    expected_dependencies = [
        ['is', 'This', 'nsubj', 'basic'],
        ['is', 'is', 'ROOT', 'basic'],
        ['test', 'a', 'det', 'basic'],
        ['is', 'test','attr','basic'],
        ['is', '.', 'punct', 'basic'],
        ['one', 'A', 'det', 'basic'],
        ['one', 'small', 'amod', 'basic'],
        ['one', 'one', 'ROOT', 'basic'],
        ['one', '.', 'punct', 'basic']]
    actual_token = []
    actual_sentences = []
    actual_pos = []
    actual_dependencies = []

    for token in cas.select(T_TOKEN):
        actual_token.append([token.begin, token.end])
    for sent in cas.select(T_SENT):
        actual_sentences.append([sent.begin, sent.end])
    for pos in cas.select(T_POS):
        actual_pos.append([pos.PosValue, pos.begin, pos.end])
    for dep in cas.select(T_DEP):
        print(dep)
        actual_dependencies.append([dep.Governor.get_covered_text(), dep.Dependent.get_covered_text(), dep.DependencyType, dep.flavor])

    assert len(expected_token) == len(actual_token)
    assert len(expected_sentences) == len(actual_sentences)
    assert len(expected_pos) == len(actual_pos)
    assert len(expected_dependencies) == len(actual_dependencies)

    for i in range(len(actual_token)):
        assert expected_token[i] == actual_token[i]
    for i in range(len(actual_sentences)):
        assert expected_sentences[i] == actual_sentences[i]
    for i in range(len(actual_pos)):
        assert expected_pos[i] == actual_pos[i]
    for i in range(len(actual_dependencies)):
        assert expected_dependencies[i] == actual_dependencies[i]

NOUN_PHRASES = [
    ("de_noun_phrases", ["Der alte Mann", "Hagen", "ein neues Buch"]),
    ("en_noun_phrases", ["The old man", "a new book"]),
    ("fr_noun_phrases", ["Le vieil homme", "un livre"]),
    ("tr_noun_phrases", ["Yaşlı adam", "yeni bir kitap"]),
]

@pytest.mark.requires_models
@pytest.mark.parametrize("name, expected", NOUN_PHRASES)
def test_noun_phrases(name, expected):
    assert [nc.get_covered_text() for nc in preprocess(name).select(T_NOUN_CHUNK)] == expected

def turkish_doc(words, heads, deps, pos):
    return Doc(spacy.blank("tr").vocab, words=words, heads=heads, deps=deps, pos=pos)

@pytest.mark.parametrize("doc, expected", [
    # Lists without a conjunction: spaCy returns an empty phrase, and one that ends before it begins
    (lambda: turkish_doc(["Ali", "elma", "aldı"], [2, 0, 2], ["nsubj", "conj", "ROOT"], ["PROPN", "NOUN", "VERB"]), ["Ali", "elma"]),
    (lambda: turkish_doc(["Ali", "elma", "var", "aldı"], [3, 0, 1, 3], ["nsubj", "conj", "acl", "ROOT"],
                         ["PROPN", "NOUN", "VERB", "VERB"]), ["Ali", "elma"]),
    (lambda: turkish_doc(["Ali", "Ayşe", "Kaya", "aldı"], [3, 0, 1, 3], ["nsubj", "conj", "flat", "ROOT"],
                         ["PROPN", "PROPN", "PROPN", "VERB"]), ["Ali", "Ayşe Kaya"]),
    # With a conjunction
    (lambda: turkish_doc(["Ali", "ve", "Ayşe", "aldı"], [3, 2, 0, 3], ["nsubj", "cc", "conj", "ROOT"],
                         ["PROPN", "CCONJ", "PROPN", "VERB"]), ["Ali", "Ayşe"]),
])
def test_turkish_noun_phrases_in_lists(doc, expected):
    assert sorted(chunk.text for chunk in Spacy_Preprocessor._noun_chunks(doc())) == expected

@pytest.mark.requires_models
def test_turkish_text_with_list():
    # Failed before, from the treebank UD Turkish BOUN
    cas = Spacy_Preprocessor("tr").run("İçimize doya doya çekerdik bu var oluşun kokusunu.")
    chunks = [chunk.get_covered_text() for chunk in cas.select(T_NOUN_CHUNK)]
    assert all(chunks)
    assert any("oluşun" in chunk for chunk in chunks)

@pytest.mark.parametrize("name, expected", NOUN_PHRASES)
def test_noun_phrases_per_sentence(name, expected):
    cas = load_saved(name)
    assert FE_NounPhrasesPerSentence().extract(cas)
    assert [f.value for f in cas.select(T_FEATURE)] == [len(expected)]

@pytest.mark.requires_models
@pytest.mark.parametrize("name", TEXTS)
def test_saved_input_is_up_to_date(name):
    assert preprocess(name).to_xmi() == load_saved(name).to_xmi(), (
        "The preprocessing has changed. Run 'python -m py_lift.tests.saved_input' and check the differences."
    )

def test_saved_input_matches_texts():
    assert {path.stem for path in FOLDER.glob("*.xmi")} == set(TEXTS)
    for name, (language, text) in TEXTS.items():
        cas = load_saved(name)
        assert (cas.document_language, cas.sofa_string) == (language, text)

@pytest.mark.parametrize("name", TEXTS)
def test_every_token_has_morphological_features(name):
    cas = load_saved(name)
    tokens = cas.select(T_TOKEN)
    assert [token.morph for token in tokens] == cas.select(T_MORPH_FEATURES)
    assert tokens[-1].morph.verbForm is None
    assert any(token.morph.number == "Sing" and "Number=Sing" in token.morph.value for token in tokens)


@pytest.mark.parametrize("has_morphology", [True, False])
def test_morphological_features_of_a_model(has_morphology):
    nlp = spacy.blank("sl")  # needs no dependencies, because it has no noun phrases
    if has_morphology:
        ruler = nlp.add_pipe("attribute_ruler")
        ruler.add([[{"LOWER": "gre"}]], {"MORPH": "Foreign=Yes|Polarity=Neg|VerbForm=Fin"})
    nlp.add_pipe("sentencizer")
    preprocessor = Spacy_Preprocessor()
    preprocessor.language, preprocessor._models["sl"] = "sl", nlp
    words = preprocessor.run("Ona gre").select(T_MORPH_FEATURES)
    if has_morphology:
        assert [(w.get_covered_text(), w.value, w.verbForm, w.negative) for w in words] == [
            ("Ona", None, None, None), ("gre", "Foreign=Yes|Polarity=Neg|VerbForm=Fin", "Fin", "Neg"),
        ]
    else:
        assert not words

@pytest.mark.requires_models
def test_no_noun_phrases_for_slovenian():
    cas = Spacy_Preprocessor("sl").run("Stari mož kupi novo knjigo.")
    assert not cas.select(T_NOUN_CHUNK)
