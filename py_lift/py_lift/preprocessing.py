import logging
import re
import unicodedata
from typing import Iterator

from cassis import Cas
from spacy.tokens import Doc, Span
from py_lift.dkpro import T_TOKEN, T_SENT, T_POS, T_DEP, T_LEMMA, T_MORPH_FEATURES, T_NOUN_CHUNK
from py_lift.model_setup import DEFAULT_SPACY_MODELS, ensure_spacy_model
from py_lift.utils.core import detect_language, get_lift_typesystem
from py_lift.utils.pos_tags import coarse_tag

logger = logging.getLogger(__name__)

# A line break, and at least one more with nothing but spaces in between
BLANK_LINES = re.compile(r"(?:\r\n|\n|\r(?!\n))(?:[^\S\r\n]*(?:\r\n|\n|\r(?!\n)))+")

# Morphological feature of Universal Dependencies -> attribute of MorphologicalFeatures.
# Others, such as Foreign, are only in the attribute 'value', which has all features of the token.
MORPHOLOGY = {
    "Animacy": "animacy",
    "Aspect": "aspect",
    "Case": "case",
    "Definite": "definiteness",
    "Degree": "degree",
    "Gender": "gender",
    "Mood": "mood",
    "Number": "number",
    "NumType": "numType",
    "Person": "person",
    "Polarity": "negative",
    "Poss": "possessive",
    "PronType": "pronType",
    "Reflex": "reflex",
    "Tense": "tense",
    "VerbForm": "verbForm",
    "Voice": "voice",
}

class Spacy_Preprocessor:
    """
    Creates a CAS with tokens, sentences, lemmas, parts of speech, morphological features and dependencies.

    The document contains the text with its line breaks and spaces, and all positions refer to it.
    A blank line always ends a sentence, for example after a heading. A single line break does not.

    :param language: Language of the texts, e.g. 'de'. Without it, the language of each text is detected.
    :param model_name: spaCy model to use instead of the default one. Needs a language.
    :param auto_install_models: Install missing models automatically.
    :param model_urls: Language -> URL to install the model from.
    """

    # TODO really work with small models only?
    # TODO support more languages
    # TODO support custom models?
    def __init__(
        self,
        language: str | None = None,
        model_name: str | None = None,
        auto_install_models: bool = False,
        model_urls: dict[str, str] | None = None,
    ):
        if model_name and not language:
            raise ValueError("'model_name' can only be used together with 'language'.")
        self.language = language
        self.model_name = model_name
        self.auto_install_models = auto_install_models
        self.model_urls = model_urls
        self._models = {}
        # Loaded here, so that a missing model is reported right away. None if the language is detected.
        self.nlp = self._get_model(language) if language else None
        self.ts = get_lift_typesystem()

    def _get_model(self, language: str):
        if language not in self._models:
            self._models[language] = ensure_spacy_model(
                language=language,
                model_name=self.model_name,
                auto_install=self.auto_install_models,
                model_urls=self.model_urls,
            )
        return self._models[language]

    def _detect_language(self, text: str) -> str:
        language = detect_language(text)
        if language is None:
            raise ValueError("The language of the text could not be detected. Create the preprocessor with a language.")
        if language not in DEFAULT_SPACY_MODELS:
            raise ValueError(
                f"The language of the text was detected as '{language}', which is not supported "
                f"(supported: {', '.join(sorted(DEFAULT_SPACY_MODELS))}). "
                "If this is wrong, create the preprocessor with the correct language."
            )
        return language

    @staticmethod
    def _storable(text: str) -> str:
        """
        Return the text as it is saved in the document. Line breaks, tabs and repeated spaces are kept.

        Only control characters are changed, because XMI files cannot contain them: those that separate words,
        such as a page break, become a space, and the others are removed.
        """
        keep = "\t\n\r"
        text = "".join(ch for ch in text if ch.isspace() or unicodedata.category(ch) != "Cc")
        return "".join(" " if unicodedata.category(ch) == "Cc" and ch not in keep else ch for ch in text)

    @staticmethod
    def _single_spaced(text: str) -> tuple[str, list[int]]:
        """Return the text with one space between words, and for each of its characters the position in the original."""
        words, positions = [], []
        for word in re.finditer(r"\S+", text):
            if words:
                positions.append(positions[-1] + 1)  # the space
            words.append(word.group())
            positions.extend(range(word.start(), word.end()))
        return " ".join(words), positions

    def _analyse(self, text: str, language: str) -> Doc:
        """
        Return the single-spaced text with the annotations of spaCy.

        Each paragraph is analysed on its own. A heading has no full stop, so spaCy would otherwise take it
        as part of the next sentence.
        """
        nlp = self._get_model(language)
        paragraphs = [" ".join(paragraph.split()) for paragraph in BLANK_LINES.split(text) if paragraph.strip()]
        if len(paragraphs) < 2:
            return nlp("".join(paragraphs))
        return Doc.from_docs(list(nlp.pipe(paragraphs)), ensure_whitespace=True)

    @staticmethod
    def _noun_chunks(doc: Doc) -> Iterator[Span]:
        """
        Yield the noun phrases, like ``doc.noun_chunks``, which fails for some Turkish texts.

        spaCy cuts off the conjunction at the beginning of a phrase, as in "ve Ayşe". Without a conjunction, as in
        a list with commas, the phrase can begin at its end or even after it. It then begins at its first word.
        """
        for start, end, label in doc.noun_chunks_iterator(doc):
            if start >= end:
                noun = doc[end - 1]
                while noun.dep_ == "flat":  # the second part of a name
                    noun = noun.head
                start = noun.left_edge.i
            yield Span(doc, start, end, label=label)

    def run(self, text) -> Cas:
        self.cas = Cas(self.ts)

        self.cas.sofa_string = self._storable(text)
        # spaCy makes tokens of line breaks and repeated spaces, so it gets the text without them
        cleaned, positions = self._single_spaced(self.cas.sofa_string)
        language = self.language or self._detect_language(cleaned)
        self.cas.document_language = language
        doc = self._analyse(self.cas.sofa_string, language)

        def place(begin: int, end: int) -> dict[str, int]:
            """Convert a place in the cleaned text to the place in the document."""
            return {"begin": positions[begin], "end": positions[end - 1] + 1}

        T = self.ts.get_type(T_TOKEN)
        S = self.ts.get_type(T_SENT)
        P = self.ts.get_type(T_POS)
        D = self.ts.get_type(T_DEP)
        L = self.ts.get_type(T_LEMMA)
        M = self.ts.get_type(T_MORPH_FEATURES)
        # Every token gets morphological features, even if they are empty, as for most prepositions. Without any,
        # annotators know that the model does not provide them.
        has_morphology = doc.has_annotation("MORPH")

        for sent in doc.sents:
            cas_sentence = S(**place(sent.start_char, sent.end_char))
            self.cas.add(cas_sentence)

        token_annos = []
        for token in doc:
            token_place = place(token.idx, token.idx + len(token.text))
            # TODO need to map from spacy pos tags to dkpro 
            # PosValue is in the tagset of the language, coarseValue is the same for all languages, such as NOUN
            cas_pos = P(
                **token_place,
                PosValue=token.tag_,
                coarseValue=coarse_tag(language, token.tag_, token.pos_),
            )
            self.cas.add(cas_pos)
            
            cas_lemma = L(**token_place, value=token.lemma_)
            self.cas.add(cas_lemma)

            cas_morph = None
            if has_morphology:
                features = {
                    MORPHOLOGY[name]: value for name, value in token.morph.to_dict().items() if name in MORPHOLOGY
                }
                cas_morph = M(**token_place, value=str(token.morph) or None, **features)
                self.cas.add(cas_morph)

            cas_token = T(
                **token_place,
                id=token.i,
                pos=cas_pos,
                lemma=cas_lemma,
                morph=cas_morph,
                )
            self.cas.add(cas_token)
            token_annos.append(cas_token)

        # need another loop to ensure that all tokens are already in the CAS
        for token in doc:
            token_anno = token_annos[token.i]

            # special handling for root tokens
            governor = token_annos[token.head.i]
            if token.head == token:
                governor = token_anno

            cas_dep = D(
                begin=token_anno.begin, 
                end=token_anno.end, 
                Governor=governor,
                Dependent=token_annos[token.i], 
                DependencyType=token.dep_,
                flavor='basic'
            )
            self.cas.add(cas_dep)

        # spaCy does not support noun phrases for all languages, e.g. not for Slovenian
        if doc.vocab.get_noun_chunks is not None:
            NC = self.ts.get_type(T_NOUN_CHUNK)
            for chunk in self._noun_chunks(doc):
                self.cas.add(NC(**place(chunk.start_char, chunk.end_char), chunkValue=chunk.label_))

        return self.cas
