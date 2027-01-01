import logging
import unicodedata
from cassis import Cas
from py_lift.dkpro import T_TOKEN, T_SENT, T_POS, T_DEP, T_LEMMA, T_NOUN_CHUNK
from py_lift.model_setup import DEFAULT_SPACY_MODELS, ensure_spacy_model
from py_lift.utils.core import detect_language, get_lift_typesystem
from py_lift.utils.pos_tags import coarse_tag

logger = logging.getLogger(__name__)

class Spacy_Preprocessor:
    """
    Creates a CAS with tokens, sentences, lemmas, parts of speech and dependencies.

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

    def _clean_string(self, text: str) -> str:
        ''' Replace line breaks, tabs and repeated spaces by one space, and remove other control characters '''
        # Line breaks and tabs are control characters as well, but they separate words
        text = ''.join(ch for ch in text if ch.isspace() or unicodedata.category(ch) != "Cc")
        return ' '.join(text.split())

    def run(self, text) -> Cas:
        self.cas = Cas(self.ts)

        # converting from spaCy to DKPro is challenging
        # we discard control characters and multiple whitespaces here to make handling offsets easier
        cleaned = self._clean_string(text)
        self.cas.sofa_string = cleaned
        language = self.language or self._detect_language(cleaned)
        self.cas.document_language = language
        doc = self._get_model(language)(cleaned)

        T = self.ts.get_type(T_TOKEN)
        S = self.ts.get_type(T_SENT)
        P = self.ts.get_type(T_POS)
        D = self.ts.get_type(T_DEP)
        L = self.ts.get_type(T_LEMMA)

        for sent in doc.sents:
            cas_sentence = S(begin=sent.start_char, end=sent.end_char)
            self.cas.add(cas_sentence)

        token_annos = []
        for token in doc:
            # TODO need to map from spacy pos tags to dkpro 
            # PosValue is in the tagset of the language, coarseValue is the same for all languages, such as NOUN
            cas_pos = P(
                begin=token.idx,
                end=token.idx+len(token.text),
                PosValue=token.tag_,
                coarseValue=coarse_tag(language, token.tag_, token.pos_),
            )
            self.cas.add(cas_pos)
            
            cas_lemma = L(begin=token.idx, end=token.idx+len(token.text), value=token.lemma_)
            self.cas.add(cas_lemma)

            cas_token = T(
                begin=token.idx, 
                end=token.idx+len(token.text), 
                id=token.i,
                pos=cas_pos,
                lemma=cas_lemma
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
            for chunk in doc.noun_chunks:
                self.cas.add(NC(begin=chunk.start_char, end=chunk.end_char, chunkValue=chunk.label_))

        return self.cas
