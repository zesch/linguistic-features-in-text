"""
Saved output of Spacy_Preprocessor, so that tests of annotators and extractors do not need spaCy models.

To add a document, add its text to TEXTS and create the file (needs the spaCy models):

    python -m py_lift.tests.saved_input
"""
from pathlib import Path

from cassis import Cas

from py_lift.utils.core import load_cas_from_xmi_with_lift_ts

FOLDER = Path(__file__).parent / "data" / "preprocessed"

# Name of the file -> language and text
TEXTS = {
    "de_example": ("de", "Ich bin ein Beispiel und sehe gut aus."),
    "de_two_sentences": ("de", "Das ist ein Beispiel. Die Katze sitzt auf der Matte."),
    "de_spelling_errors": ("de", "Das iste einex Biespeil fürr Texxt mit viehle Feler."),
    "de_noun_phrases": ("de", "Der alte Mann aus Hagen kauft ein neues Buch."),
    "en_noun_phrases": ("en", "The old man buys a new book."),
    "fr_noun_phrases": ("fr", "Le vieil homme achète un livre."),
    "tr_noun_phrases": ("tr", "Yaşlı adam yeni bir kitap aldı."),
}


def load_saved(name: str) -> Cas:
    return load_cas_from_xmi_with_lift_ts(FOLDER / f"{name}.xmi")


def preprocess(name: str) -> Cas:
    from py_lift.preprocessing import Spacy_Preprocessor

    language, text = TEXTS[name]
    return Spacy_Preprocessor(language).run(text)


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name in TEXTS:
        path = FOLDER / f"{name}.xmi"
        # With a line break at the end, and the same line breaks on all systems
        path.write_bytes(preprocess(name).to_xmi(pretty_print=True).strip().encode("utf-8") + b"\n")
        print(f"Saved {path}")


if __name__ == "__main__":
    main()
