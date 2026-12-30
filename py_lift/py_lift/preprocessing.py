import logging
import unicodedata
from cassis import Cas
from py_lift.dkpro import T_TOKEN, T_SENT, T_POS, T_DEP, T_LEMMA, T_NOUN_CHUNK
from py_lift.model_setup import ensure_spacy_model
from py_lift.utils.core import get_lift_typesystem

logger = logging.getLogger(__name__)

class Spacy_Preprocessor:
    # TODO really work with small models only?
    # TODO support more languages
    # TODO support custom models?
    def __init__(
        self,
        language: str,
        model_name: str | None = None,
        auto_install_models: bool = False,
        model_urls: dict[str, str] | None = None,
    ):
        self.language = language
        self.nlp = ensure_spacy_model(
            language=language,
            model_name=model_name,
            auto_install=auto_install_models,
            model_urls=model_urls,
        )
        self.ts = get_lift_typesystem()

    def _clean_string(self, text: str) -> str:
        ''' Remove control characters and extra whitespace '''
        cleaned = ''.join(ch for ch in text if unicodedata.category(ch) != "Cc")
        unstretched = ' '.join(cleaned.split())
        return unstretched

    def run(self, text) -> Cas:
        self.cas = Cas(self.ts)

        # converting from spaCy to DKPro is challenging
        # we discard control characters and multiple whitespaces here to make handling offsets easier
        cleaned = self._clean_string(text)
        self.cas.sofa_string = cleaned
        self.cas.document_language = self.language
        doc = self.nlp(cleaned)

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
            cas_pos = P(begin=token.idx, end=token.idx+len(token.text), PosValue=token.tag_)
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
