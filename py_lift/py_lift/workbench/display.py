"""Shows annotations in the text, with the CAS visualizer."""
from dataclasses import replace
from html import escape
from typing import Iterable, List, Optional, Tuple

from cas_visualizer.span import Span, SpanView
from cassis import Cas
from cassis.typesystem import FeatureStructure

from py_lift.dkpro import T_ABSTRACTNESS, T_ANOMALY, T_FREQUENCY, T_POS, T_SENT, T_STRUCTURE, T_TREE

# Groups of word classes with their coarse tags. The colors can be told apart with color blindness as well.
WORD_CLASSES = {
    "Nouns": ("#1a4fa0", ("NOUN", "PROPN")),
    "Verbs": ("#b3261e", ("VERB", "AUX")),
    "Adjectives": ("#f2a600", ("ADJ",)),
    "Adverbs": ("#00a888", ("ADV",)),
    "Pronouns and articles": ("#9b6fe0", ("PRON", "DET")),
    "Prepositions, conjunctions and particles": ("#5a6570", ("ADP", "CCONJ", "SCONJ", "CONJ", "PART")),
}
OTHER_WORDS = ("Other", "#b4bdc5")

WHOLE_SENTENCES = (T_SENT, T_TREE)

# In characters
PART_LENGTH = 500

COLOR = "#1f7a4d"
NEXT_COLOR = "#66b88f"  # where one annotation directly follows another
WARNING = "#b3261e"
# From rare to frequent, or from abstract to concrete
SCALE = ["#08306b", "#08519c", "#2171b5", "#3787c0", "#5ba3d0", "#7ab6d9", "#9ac8e0"]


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


def spans_as_html(cas: Cas, annotations: Iterable[FeatureStructure], attribute: Optional[str] = None) -> str:
    """
    Return the text with the annotations underlined, and the values of an attribute as labels.

    Every few sentences are a <div> of their own, because the time for one grows with the square of its length.
    The page shows them as running text.
    """
    text = cas.sofa_string or ""
    annotations = list(annotations)
    if annotations and all(a.type.name in WHOLE_SENTENCES for a in annotations):
        return _as_list(text, annotations, attribute)
    spans = sorted((Span(a.begin, a.end, *_label_and_color(a, attribute)) for a in annotations), key=lambda s: (s.begin, s.end))
    for i in range(1, len(spans)):
        before, span = spans[i - 1], spans[i]
        if span.color == COLOR == before.color and not span.label and span.begin == before.end:
            spans[i] = replace(span, color=NEXT_COLOR)
    parts, position = [_legend(annotations)] if annotations and _is_pos(annotations[0]) else [], 0
    for end in [*_places_to_split(cas, spans), len(text)]:
        part = []
        while spans and spans[0].begin < end:
            span = spans.pop(0)
            part.append(Span(span.begin - position, span.end - position, span.label, span.color))
        parts.append(SpanView(text[position:end], tuple(part)).to_html())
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
