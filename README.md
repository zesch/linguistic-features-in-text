# Linguistic Features in Text (LiFT)

LiFT is a library for extracting linguistic features from textual data.

LiFT is currently maintained by:
* [Procoli](https://www.fernuni-hagen.de/computerlinguistik/), FernUniversität in Hagen
* [Educational Measurement and Data Science](https://www.leibniz-ipn.de/en/the-ipn/about-us/staff/andrea-horbach), IPN Kiel

## First steps

See: [First Steps with LiFT](docs/first-steps.md)

The documentation lists all [annotators and features](https://zesch.github.io/linguistic-features-in-text/overview.html).

## Philosophy
We rely on a UIMA CAS repesentation model based on the [DKPro Core](https://dkpro.github.io/dkpro-core/) type system and preprocessing components.
This makes LiFT multi-lingual, supporting all the [languages](https://dkpro.github.io/dkpro-core/releases/2.2.0/docs/model-reference.html) included in DKPro Core.
However, not all structures might be supported in each language.

LiFT distinguishes betwen linguistic structures (lemmas, POS tags, spelling errors, etc.) and features (based on these structures).
Structures are represented in the document model and can be visualized.
Features are numeric values that represent properties of the document, e.g. SpellingErrorRatio may have a value of 0.06 meaning that 6% of all tokens in the text contain a spelling error.

Linguistic knowledge is kept separate from the code where linguists can check it there, see [Resources or code?](docs/resources-or-code.md)
More on the ideas behind LiFT: [Design principles](docs/design.md)

The project is under heavy development, but we are working towards a stable release.

We plan to implement the following types of structures:
* casing
* lemmas
* quotations
* POS tags
* phrases
* spelling errors
* stems
* syllables
* tokens
* T-units
* voice

We also support various meta-features of linguistic complexity:
* readability measures
* type-token ratio (TTR)

## Publications

If you use LiFT, please cite this paper, see [how to cite](docs/publications.md).

* Torsten Zesch, Jeanette Bewersdorff, Marie Bexte, Josef Ruppenhofer, Yuning Ding, Julian F. Lohmann and Andrea Horbach. 2026. [Separating Identification and Quantification of Linguistic Structures to Enable Reusable Resources](https://www.korpuslab.uni-hamburg.de/en/konvens2026/68.pdf). KONVENS 2026.
