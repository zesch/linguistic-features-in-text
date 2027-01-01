"""Shows annotations in the text, with the CAS visualizer."""
from dataclasses import replace
from html import escape
from typing import Iterable, List, Optional, Tuple

from cas_visualizer.span import Span, SpanView
from cassis import Cas
from cassis.typesystem import FeatureStructure

from py_lift.dkpro import T_ABSTRACTNESS, T_ANOMALY, T_FREQUENCY, T_SENT, T_STRUCTURE, T_TREE

WHOLE_SENTENCES = (T_SENT, T_TREE)

# In characters
PART_LENGTH = 500

COLOR = "#1f7a4d"
NEXT_COLOR = "#66b88f"  # where one annotation directly follows another
WARNING = "#b3261e"
# From rare to frequent, or from abstract to concrete
SCALE = ["#08306b", "#08519c", "#2171b5", "#3787c0", "#5ba3d0", "#7ab6d9", "#9ac8e0"]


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
    parts, position = [], 0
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
