"""Shows annotations in the text, with the CAS visualizer."""
from html import escape
from typing import Dict, Iterable, List, Optional, Tuple

from cas_visualizer.span import Span, SpanView
from cassis import Cas
from cassis.typesystem import FeatureStructure

from py_lift.dkpro import T_ABSTRACTNESS, T_ANOMALY, T_FREQUENCY, T_LEMMA, T_POS, T_SENT, T_STRUCTURE, T_TREE

# Groups of word classes with their coarse tags. The colors can be told apart with color blindness as well.
WORD_CLASSES = {
    "Nouns": ("#3f93dd", ("NOUN", "PROPN")),
    "Verbs": ("#de606a", ("VERB",)),
    "Adjectives": ("#f9ad26", ("ADJ",)),
    "Adverbs": ("#6ff0b6", ("ADV",)),
    "Pronouns and articles": ("#dfb9fc", ("PRON", "DET")),
    "Prepositions, conjunctions and particles": ("#b3b9bf", ("ADP", "CONJ", "PART")),
}
OTHER_WORDS = ("Other", "#eef1f3")

WHOLE_SENTENCES = (T_SENT, T_TREE)
# Their labels are whole words, which are hard to tell from the text if they are in the same line
UNDERLINED = (T_LEMMA,)

# In characters
PART_LENGTH = 500

COLOR = "#9fdcb9"
WARNING = "#f7a8a1"
# From rare to frequent, or from abstract to concrete
SCALE = ["#08306b", "#08519c", "#2171b5", "#4f9bd1", "#86bce0", "#b5d5ee", "#deebf7"]


def _word_class(annotation: FeatureStructure) -> Tuple[str, str]:
    for label, (color, tags) in WORD_CLASSES.items():
        if annotation.coarseValue in tags:
            return label, color
    return OTHER_WORDS


def _legend(annotations: List[FeatureStructure]) -> str:
    found = {_word_class(a) for a in annotations}
    classes = [(label, color) for label, (color, _) in WORD_CLASSES.items()] + [OTHER_WORDS]
    items = [f'<li><i style="background: {color}"></i>{label}</li>' for label, color in classes if (label, color) in found]
    return f'<ul class="legend">{"".join(items)}</ul>'


def _is_pos(annotation: FeatureStructure) -> bool:
    return T_POS in (annotation.type.name, annotation.type.supertype.name)


def _label_and_color(annotation: FeatureStructure, attribute: Optional[str]) -> Tuple[Optional[str], str]:
    name = annotation.type.name
    if name == T_STRUCTURE or not attribute:
        return None, COLOR
    if name == T_FREQUENCY:
        band = annotation.frequencyBand
        return band, WARNING if band == "oov" else SCALE[int(band[1:]) - 1]
    if name == T_ABSTRACTNESS:
        value = float(annotation.value)  # 0 to 10
        return f"{value:.1f}", SCALE[min(6, max(0, int(value / 10 * 7)))]
    if name == T_ANOMALY:
        return f"→ {annotation.suggestions.elements[0].replacement or '?'}", WARNING
    if _is_pos(annotation):
        return str(annotation.get(attribute) or "?"), _word_class(annotation)[1]
    return str(annotation.get(attribute)), COLOR


def views(cas: Cas, annotations: Iterable[FeatureStructure], attribute: Optional[str] = None) -> Dict[str, str]:
    """
    Return the text with the annotations as HTML, in the styles that are possible. The default comes first.

    The styles are 'highlight' and 'underline', or only 'list' for whole sentences.
    """
    annotations = list(annotations)
    if annotations and all(a.type.name in WHOLE_SENTENCES for a in annotations):
        return {"list": _as_list(cas.sofa_string or "", annotations, attribute)}
    places = sorted((a.begin, a.end) for a in annotations)
    if any(after[0] < before[1] for before, after in zip(places, places[1:])):
        styles = ["underline"]  # a word cannot have two colors
    elif annotations and annotations[0].type.name in UNDERLINED:
        styles = ["underline", "highlight"]
    else:
        styles = ["highlight", "underline"]
    return {style: spans_as_html(cas, annotations, attribute, style) for style in styles}


def spans_as_html(
    cas: Cas, annotations: Iterable[FeatureStructure], attribute: Optional[str] = None, style: str = "highlight"
) -> str:
    """
    Return the text with the annotations colored or underlined, and the values of an attribute as labels.

    Every few sentences are a <div> of their own, because the time for one grows with the square of its length.
    The page shows them as running text.
    """
    text = cas.sofa_string or ""
    annotations = list(annotations)
    spans = sorted((Span(a.begin, a.end, *_label_and_color(a, attribute)) for a in annotations), key=lambda s: (s.begin, s.end))
    parts, position = [_legend(annotations)] if annotations and _is_pos(annotations[0]) else [], 0
    for end in [*_places_to_split(cas, spans), len(text)]:
        part = []
        while spans and spans[0].begin < end:
            span = spans.pop(0)
            part.append(Span(span.begin - position, span.end - position, span.label, span.color))
        parts.append(SpanView(text[position:end], tuple(part)).to_html(style=style))
        position = end
    return "".join(parts)


def _as_list(text: str, annotations: List[FeatureStructure], attribute: Optional[str]) -> str:
    """One line for each annotation. Underlining would mark the whole text and hide where a sentence ends."""
    items = []
    for a in annotations:
        value = f"<b>{escape(attribute)} {escape(str(a.get(attribute)))}</b> " if attribute else ""
        items.append(f"<li>{value}{escape(text[a.begin:a.end])}</li>")
    return f'<ol class="sentences">{"".join(items)}</ol>'


def _places_to_split(cas: Cas, spans: List[Span]) -> List[int]:
    """Beginnings of sentences that are far enough apart and not within an annotation."""
    places, last = [], 0
    for sentence in cas.select(T_SENT):
        begin = sentence.begin
        if begin - last >= PART_LENGTH and not any(span.begin < begin < span.end for span in spans):
            places.append(begin)
            last = begin
    return places
