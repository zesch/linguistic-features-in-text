import inspect

import streamlit as st
from cas_visualizer.visualizer import SpanVisualizer

from py_lift import extractors, extractors_specific, readability
from py_lift.annotators import frequency, lists, phonetic, pos, spelling, tree, vocabulary
from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.catalog import languages_of
from py_lift.dkpro import T_ANOMALY, T_POS, T_STRUCTURE, T_TOKEN
from py_lift.extractors import FEL_BaseExtractor
from py_lift.preprocessing import Spacy_Preprocessor
from py_lift.utils.core import detect_language, df_features, get_all_subclasses, get_constructor_params, load_lift_typesystem

# Name in the selection -> type and attribute to show
HIGHLIGHTS = {
    'Abstractness': ('org.lift.type.AbstractnessConcreteness', 'value'),
    'Frequency': ('org.lift.type.Frequency', 'frequencyBand'),
    'Spelling': (T_ANOMALY, None),
    'POS': (T_POS, 'PosValue'),
    'Token': (T_TOKEN, None),
    'Structure': (T_STRUCTURE, 'name'),
}


@st.cache_resource
def get_preprocessor(language):
    return Spacy_Preprocessor(language=language)


def get_document(text, language):
    """Return the document for the text. It is kept until the text changes, so that the results of several runs add up."""
    if st.session_state.get('document_of') != (text, language):
        st.session_state['cas'] = get_preprocessor(language).run(text)
        st.session_state['document_of'] = (text, language)
    return st.session_state['cas']


def classes_for(language, modules, base, prefix):
    """Return the annotators or extractors that work for the language, by name."""
    classes = {cls.__name__: cls for module in modules for cls in get_all_subclasses(module, base)}
    return {
        name: cls for name, cls in sorted(classes.items())
        if name.startswith(prefix) and (not languages_of(cls) or language in languages_of(cls))
    }


def can_be_entered(param):
    """Leaves out parameters such as lists, which cannot be entered in a text field."""
    if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
        return False
    return param.default is not None or param.name == 'language' or 'str' in str(param.annotation)


def ask_for_parameters(cls, language):
    """Show an input field for each parameter of the class and return the values. Empty optional ones are left out."""
    values = {}
    for param in filter(can_be_entered, get_constructor_params(cls)):
        key = f'{cls.__name__}_{param.name}_{language}'
        required = param.default is inspect.Parameter.empty
        default = language if param.name == 'language' else None if required else param.default
        if isinstance(default, bool):
            values[param.name] = st.checkbox(param.name, value=default, key=key)
        elif isinstance(default, (int, float)):
            values[param.name] = st.number_input(param.name, value=default, key=key)
        else:
            value = st.text_input(param.name, value=default or '', key=key)
            if value or required:
                values[param.name] = value
    return values


st.set_page_config(layout='wide')
st.title('LiFT Workbench')

text = st.text_area('Enter text', value="Das ist ein einfacher Beispielsatz. Hier ist ein zweiter Satz mit einem Fehler: einfcher.")
language = detect_language(text)
st.write(f'Detected language: {language or "unknown"}')

try:
    cas = get_document(text, language)
except (ValueError, OSError) as e:  # language not supported, or model not installed
    st.error(str(e))
    st.stop()

with st.sidebar:
    SEs = classes_for(language, [frequency, lists, phonetic, pos, spelling, tree, vocabulary], SEL_BaseAnnotator, 'SE_')
    selected_SE = SEs[st.selectbox('Choose an SE', SEs, key='se')]
    parameters = ask_for_parameters(selected_SE, language)
    if st.button('Run SE'):
        missing = [name for name, value in parameters.items() if value == '']
        if missing:
            st.error(f"Please enter: {', '.join(missing)}")
        else:
            try:
                selected_SE(**parameters).process(cas)
                st.success(f'{selected_SE.__name__} is done.')
            except Exception as e:
                st.error(f'{selected_SE.__name__} failed: {e}')

    if st.button('Remove all results'):
        del st.session_state['document_of']
        st.rerun()

    highlight = st.selectbox('Select type to highlight', HIGHLIGHTS, index=list(HIGHLIGHTS).index('POS'), key='highlight')

FEs = classes_for(language, [extractors, extractors_specific, readability], FEL_BaseExtractor, 'FE_')
selected_FEs = [FEs[name] for name in st.multiselect('Choose one or more FEs', FEs, key=f'fes_{language}')]
for FE in selected_FEs:
    if FE.needs:
        st.caption(f"{FE.__name__} needs the results of {', '.join(SE.__name__ for SE in FE.needs)}.")

if st.button('Run FEs'):
    for FE in selected_FEs:
        has_language = 'language' in inspect.signature(FE).parameters
        try:
            if not FE(**({'language': language} if has_language else {})).extract(cas):
                st.warning(f'{FE.__name__} did not find anything to calculate a feature from.')
        except Exception as e:
            st.error(f'{FE.__name__} failed: {e}')

col1, col2 = st.columns(2)

with col1:
    span_vis = SpanVisualizer(load_lift_typesystem())
    span_vis.selected_span_type = SpanVisualizer.UNDERLINE
    span_vis.allow_highlight_overlap = True
    type_name, attribute = HIGHLIGHTS[highlight]
    if attribute:
        span_vis.add_type(name=type_name, feature=attribute)
    else:
        span_vis.add_type(name=type_name)
    st.html(span_vis.visualize(cas))

with col2:
    st.dataframe(df_features(cas))
