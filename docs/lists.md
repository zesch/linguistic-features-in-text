---
hide-toc: true
---

# How far does a list get?

Many structures can be found with a simple list, for example finite verbs with a list of tags or a list of words. Change the list and see what happens:

- **Found** (recall): how many of the words that linguists marked are marked with your list.
- **Right** (precision): how many of the words that are marked with your list were also marked by linguists.

<div id="list-page"><noscript>This page needs JavaScript.</noscript></div>

<link rel="stylesheet" href="_static/lists/page.css">
<script src="_static/lists/page.js"></script>

## What is compared

- **Linguists:** the words that are marked in the test sets of [Universal Dependencies](https://universaldependencies.org), up to 2,000 sentences per language. [How well does it work?](accuracy.md) describes the texts and has the same results as a table.
- **spaCy (reference):** the result without a list, directly from the morphological features, tags and lemmas of spaCy. For finite verbs, this is the default of LiFT.
- **List of tags:** the tags also come from spaCy, so a word can be missed because it has the wrong tag.
- **List of words:** upper and lower case do not matter. The context is not considered, so *werden* is always marked or never.
- **Auxiliary verbs:** all forms of the verbs that can be auxiliaries, in German *sein*, *haben* and *werden*, in English *be*, *have* and *do*.

**Your list is made for these texts.** If you choose the entries by looking at the numbers, the list will usually do less well on other texts.

The page contains only counts of tags and words, no sentences. They were created from the treebanks [German HDT](https://universaldependencies.org/treebanks/de_hdt/index.html), [English EWT](https://universaldependencies.org/treebanks/en_ewt/index.html), [French GSD](https://universaldependencies.org/treebanks/fr_gsd/index.html) and [Slovenian SSJ](https://universaldependencies.org/treebanks/sl_ssj/index.html), and are available under the same licence, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
