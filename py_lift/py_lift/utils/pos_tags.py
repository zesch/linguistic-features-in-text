"""Coarse POS tags, which are the same for all languages."""
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

FOLDER = Path(__file__).parent.parent / "data" / "pos_maps"

# Mapping files for the languages that have one
MAPPINGS = {"de": "de-stts-pos"}

# spaCy distinguishes more than the mapping files. Without this, VERB would include auxiliaries only in German.
SPACY_TAGS = {"AUX": "VERB", "CCONJ": "CONJ", "SCONJ": "CONJ", "SPACE": None, "": None}


@lru_cache(maxsize=None)
def read_pos_mapping(name: str) -> Dict[str, str]:
    """Read a mapping from the tags of a language to the coarse types, such as ``POS_NOUN``."""
    mapping = {}
    with open(FOLDER / f"{name}.map", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                mapping[key.strip()] = value.strip()
    return mapping


def name_of_type(pos_type: str) -> Optional[str]:
    """Return the coarse tag of a type, such as ``NOUN`` for ``POS_NOUN``. ``POS`` is the type of unknown tags."""
    return None if pos_type == "POS" else pos_type.removeprefix("POS_")


def coarse_tag(language: str, tag: str, spacy_tag: str) -> Optional[str]:
    """
    Return the coarse tag of a token, or None if it has none.

    :param tag: Tag in the tagset of the language.
    :param spacy_tag: Coarse tag of spaCy, used for languages without a mapping file.
    """
    if language in MAPPINGS:
        mapping = read_pos_mapping(MAPPINGS[language])
        return name_of_type(mapping.get(tag, mapping["*"]))
    return SPACY_TAGS.get(spacy_tag, spacy_tag)
