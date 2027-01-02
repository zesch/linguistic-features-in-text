# How well does it work?

Some annotators are correct by definition. A word is easy, for example, if it is in the list of easy words. Others try to find what a linguist would mark, and can be wrong. This page compares them with texts that were annotated by linguists: the test sets of [Universal Dependencies](https://universaldependencies.org).

There are two reasons for differences:

- **LiFT:** a tag or word is missing in one of our lists, or is there by mistake.
- **spaCy:** the word has the wrong tag. In German, for example, a plural verb at the end of a clause is often taken for an infinitive ("die um die Ecke *wohnen*").

The finite verbs come directly from the morphological features of spaCy, so their results only show how well spaCy works. With `method="tags"` or `method="words"`, LiFT uses a list of tags or words instead. You can change these lists and see what happens in [How far does a list get?](lists.md)

The columns "with checked tags" use the tags of the treebank instead of those of spaCy, so they only show the differences that come from our lists.

## Verbs

- **Found:** how many of the words that should be marked are marked (recall).
- **Right:** how many of the marked words should be marked (precision).

| Annotator | Language | Words to find | Found | Right | Found with checked tags | Right with checked tags |
|---|---|---|---|---|---|---|
| Auxiliary verbs | German | 1,026 | 99.9% | 98.2% | 99.9% | 98.2% |
| Auxiliary verbs | English | 1,351 | 94.1% | 99.0% | 94.2% | 99.0% |
| Finite verbs | German | 2,830 | 95.1% | 97.5% | – | – |
| Finite verbs | English | 2,315 | 89.1% | 96.6% | – | – |
| Finite verbs | French | 662 | 96.2% | 98.5% | – | – |
| Finite verbs | Slovenian | 2,651 | 97.9% | 98.3% | – | – |
| Finite verbs, `method="tags"` | German | 2,830 | 95.2% | 97.9% | 99.8% | 100.0% |
| Finite verbs, `method="tags"` | English | 2,315 | 90.7% | 96.6% | 92.9% | 100.0% |
| Finite verbs, `method="tags"` | Slovenian | 2,651 | 92.0% | 98.3% | 93.9% | 100.0% |
| Finite verbs, `method="words"` | German | 2,830 | 42.1% | 99.6% | – | – |
| Finite verbs, `method="words"` | English | 2,315 | 51.2% | 97.7% | – | – |
| Modal verbs | German | 553 | 100.0% | 99.8% | 100.0% | 100.0% |

- **Finite verbs:** spaCy often misses English imperatives and the short forms *'ll*, *ca* (in *can't*) and *wo* (in *won't*). The lists of tags contain no imperatives, and not the Slovenian conditional *bi*. The lists of words only contain forms of auxiliary and modal verbs. Turkish is not supported, because the spaCy model does not say which verbs are finite.
- **Auxiliary verbs:** compared with all forms of the verbs that can be auxiliaries, in German *sein*, *haben* and *werden*, in English *be*, *have* and *do*. The possessive *sein* is marked by mistake. The English short forms *'s* and *'d* are not in our list, because they are mostly something else, as in *Anna's book* or *I'd like*.

## Coarse parts of speech

| Language | Words | Same tag | Same tag with checked tags |
|---|---|---|---|
| German | 35,613 | 90.5% | 95.7% |
| English | 23,762 | 93.2% | – |
| French | 9,650 | 94.2% | – |
| Slovenian | 25,344 | 97.2% | – |
| Turkish | 11,768 | 87.7% | – |

In German, the tags also differ because our mapping follows other rules. *Nicht* and *zu* before an infinitive are `X`, not `PART`, and words such as *dieser* in *dieser Hund* are `PRON`, not `DET`.

## What the numbers do not show

- **Texts:** German are technology news, English are texts from the web, French, Slovenian and Turkish are mixed. Other texts can give other results, in particular texts of learners.
- **Sentences:** the texts were already split into sentences.
- **Slovenian and Turkish:** the spaCy models were trained on earlier versions of the same treebanks, so the results may be too good.
- **Finite and modal verbs in German:** the treebank is based on the same tagset as our lists, so the results with checked tags are good for that reason.
- **Not compared yet:** connectives, nominalizations, spelling errors, stages, noun phrases and the syntax features.

## How it was done

Up to 2,000 sentences per language, chosen at random, from release 2.19 of the treebanks [German HDT](https://universaldependencies.org/treebanks/de_hdt/index.html), [English EWT](https://universaldependencies.org/treebanks/en_ewt/index.html), [French GSD](https://universaldependencies.org/treebanks/fr_gsd/index.html), [Slovenian SSJ](https://universaldependencies.org/treebanks/sl_ssj/index.html) and [Turkish BOUN](https://universaldependencies.org/treebanks/tr_boun/index.html), with the spaCy models that LiFT uses by default. The script also shows the most frequent differences:

```bash
cd py_lift
python scripts/compare_with_treebanks.py --details
```
