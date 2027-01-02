# Design principles

This page explains the ideas behind LiFT. It is based on our [KONVENS 2026 paper](https://www.korpuslab.uni-hamburg.de/en/konvens2026/68.pdf), updated where LiFT has changed since then.

## Finding and counting are separate

Many tools only return numbers, such as "2.3 finite verbs per sentence". LiFT separates two questions:

- **Where in the text?** *Annotators* (`SE_...`) find linguistic structures and mark them in the text.
- **How often?** *Extractors* (`FE_...` and `FEL_...`) turn these structures into features, which are numbers that describe the whole document.

This has several advantages:

- **Results can be checked.** You can see which words were counted, for example by highlighting them in the text.
- **Structures can be reused.** Once finite verbs are marked, other annotators and features can use them.
- **Counting is only written once.** The same code counts tokens, finite verbs or spelling errors.
- **New languages need less work.** Counting is the same for every language. Only finding the structures differs.

It also makes the number of features less important. "Average number of … per sentence" alone gives a separate feature for every part of speech. What matters is which structures LiFT finds, in which languages, and [how well](accuracy.md).

### Example: finite verbs per sentence

A direct solution would count all tokens with the tags `MD`, `VBD`, `VBP` or `VBZ`. That only works for English texts with one particular tagset, and the verbs themselves are lost.

In LiFT, `SE_FiniteVerbAnnotator` marks the verbs. It uses the morphological features of the preprocessing, which have the same names in all languages. A general class then calculates the ratio:

```python
from py_lift.annotators.lists import SE_FiniteVerbAnnotator
from py_lift.dkpro import T_STRUCTURE
from py_lift.extractors import FEL_AnnotationCounter, FEL_AnnotationRatio, FEL_FeatureValueCounter
from py_lift.preprocessing import Spacy_Preprocessor
from py_lift.utils.core import df_features

cas = Spacy_Preprocessor("de").run("Das ist ein Beispiel. Die Katze sitzt auf der Matte.")
SE_FiniteVerbAnnotator().process(cas)

for structure in cas.select(T_STRUCTURE):
    print(structure.name, structure.get_covered_text())

finite_verbs = FEL_FeatureValueCounter(T_STRUCTURE, "name", "FiniteVerb")
sentences = FEL_AnnotationCounter("Sentence")
FEL_AnnotationRatio(finite_verbs, sentences).extract(cas)
print(df_features(cas))
```

The same code works for English, French and Slovenian. Only the text and the language of the preprocessor change.

There are also two simpler methods. `SE_FiniteVerbAnnotator(method="tags")` marks all words whose tag is in a [list for each language](../shared_resources/resources/finite_verb_postags), and `method="words"` all words that are [in a list themselves](../shared_resources/resources/finite_verbs). [How far does a list get?](lists.md) compares them, and you can try out your own list.

### Where the separation ends

- **Type-token ratio:** "different words" are not a structure at a certain place in the text. Removing duplicates is therefore part of the counting.
- **Readability scores:** they come from the package `textstat`, which counts syllables internally. LiFT does not mark syllables, so these scores cannot be checked in the text.
- **Speed:** if you only need numbers for a very large collection of texts, a tool that counts directly can be faster.

## Structures have an exact position

Every structure has a start and an end in the text, counted in characters. This also covers structures that are smaller or larger than a word.

- The original text is never changed by annotators. Structures are stored next to it, so they can overlap.
- Positions refer to the text of the document (`cas.sofa_string`). `Spacy_Preprocessor` keeps line breaks, tabs and repeated spaces there, so the positions are also those in your file. Only other control characters are removed, because XMI files cannot contain them.
- `Spacy_Preprocessor` ends a sentence at every blank line, for example after a heading. A single line break does not end a sentence, because many texts have a line break after a fixed number of characters.
- In Python, positions count Unicode code points. A character that you see as one, such as some emojis, can consist of several.
- Features belong to the whole document and have no position.

## Further principles

**Resources instead of code, where linguists can check them.** Lists of words and tags are files, one per language, that Python and Java share. The paper also suggests rule languages such as UIMA Ruta for more complex structures. We have become more careful about this, because such rules can become as complex as a program, and harder to test. For complex decisions we are now trying out tables with example sentences, see [Resources or code?](resources-or-code.md)

**Preprocessing is included.** Lists of tags only work with the tagset they were made for. LiFT therefore chooses the spaCy models itself. You can use your own preprocessing, but then the tags have to match the lists.

**No default language.** Each document has a language, and each annotator states which languages it supports. Some structures do not exist in every language: Chinese verbs, for example, have no clear distinction between finite and non-finite forms.

**Tests as documentation.** Tests also record linguistic decisions, for example whether punctuation counts as a token.

**Open code and open resources.** Results can only be reproduced if the lists are available as well. The [sources and licences](../shared_resources/resources/NOTICE.md) of all lists in the package are documented. Resources that we may not pass on, such as the English Vocabulary Profile, are not part of the package.
