# Tutorial

LiFT works in three steps:

1. **Preprocessing** turns a text into a document with tokens, sentences, lemmas, parts of speech and dependencies. The document is a [CAS](https://github.com/dkpro/dkpro-cassis), which stores all annotations together with the text.
2. **Annotators** (`SE_...`) add linguistic structures to the document, such as spelling errors.
3. **Extractors** (`FE_...` and `FEL_...`) calculate features from the document and its annotations.

This example finds spelling errors in an English text, and calculates how easy it is to read. It is the file `py_lift/examples/pure_python_pipeline.py`.

```{literalinclude} pure_python_pipeline.py
:language: python
```

Some points to note:

- Extractors only see what is in the document. `FEL_AnnotationCounter("SpellingAnomaly")` would report 0 without `SE_SpellErrorAnnotator`.
- `df_features` returns all features of a document as a table.
- You can run an annotator or extractor again, for example in a notebook. Annotations that are already in the document are not added a second time, and a new value of a feature replaces the old one.
- If the text itself changes, create a new document with the preprocessor. Annotations refer to positions in the text, which would not fit any more.
- The language is optional: `SE_SpellErrorAnnotator()` uses the language of each document, so the same annotator works for texts in several languages.
- `auto_install_models=True` installs a missing spaCy model automatically.

To look at the annotations instead of counting them, select them from the document:

```python
from py_lift.dkpro import T_ANOMALY

for error in cas.select(T_ANOMALY):
    print(error.get_covered_text())
```

## Count what you need

Most ratios, such as "connectives per sentence", have no class of their own. You can build them from two counts. "Creates" in the tables of [What can LiFT measure?](overview.md) shows what to count:

| The annotator creates | Use |
| --- | --- |
| a type of its own, such as `SpellingAnomaly` | `FEL_AnnotationCounter("SpellingAnomaly")` |
| a `Structure` with a name, such as `FiniteVerb` | `FEL_FeatureValueCounter("Structure", "name", "FiniteVerb")` |
| nothing, for the grammar of single words: the preprocessing already adds `MorphologicalFeatures` | `FEL_FeatureValueCounter("MorphologicalFeatures", "tense", "Past")` |
| a type with a number, such as `Frequency` with `value` | `FEL_Min_Max_Mean("Frequency", "value")` for the minimum, maximum and mean |

This continues the example from above, with `cas` as the document. It calculates finite verbs per sentence and spelling errors per token:

```python
from py_lift.annotators.lists import SE_FiniteVerbAnnotator
from py_lift.extractors import FEL_AnnotationCounter, FEL_AnnotationRatio, FEL_FeatureValueCounter

SE_FiniteVerbAnnotator().process(cas)

tokens = FEL_AnnotationCounter("Token")
sentences = FEL_AnnotationCounter("Sentence")
finite_verbs = FEL_FeatureValueCounter("Structure", "name", "FiniteVerb")
spelling_errors = FEL_AnnotationCounter("SpellingAnomaly")

FEL_AnnotationRatio(finite_verbs, sentences).extract(cas)
FEL_AnnotationRatio(spelling_errors, tokens).extract(cas)
```

- The names of the new features say what was counted, such as `SpellingAnomaly_COUNT_PER_Token_COUNT`.
- Punctuation marks are tokens as well, so they are included in `Token`.
- To divide by something else, such as finite verbs, use its counter as the second one.

## Find more

All other annotators and features are listed by topic in [What can LiFT measure?](overview.md) and by language in [What works for my language?](languages.md)
