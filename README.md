# Linguistic Features in Text (LiFT)

LiFT is a library for extracting linguistic features from textual data.

LiFT is currently maintained by:
* [Procoli](https://www.fernuni-hagen.de/computerlinguistik/), FernUniversität in Hagen
* [Educational Measurement and Data Science](https://www.leibniz-ipn.de/en/the-ipn/about-us/staff/andrea-horbach), IPN Kiel

## First steps

See: [First Steps with LiFT](docs/first-steps.md)

The documentation shows [what LiFT can measure](https://zesch.github.io/linguistic-features-in-text/overview.html) and [what works for your language](https://zesch.github.io/linguistic-features-in-text/languages.html).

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

If you use LiFT in your research, please cite this paper:

Torsten Zesch, Jeanette Bewersdorff, Marie Bexte, Josef Ruppenhofer, Yuning Ding, Julian F. Lohmann and Andrea Horbach. 2026. [Separating Identification and Quantification of Linguistic Structures to Enable Reusable Resources](https://www.korpuslab.uni-hamburg.de/en/konvens2026/68.pdf). KONVENS 2026.

```bibtex
@inproceedings{zesch2026lift,
  title     = {Separating Identification and Quantification of Linguistic Structures to Enable Reusable Resources},
  author    = {Zesch, Torsten and Bewersdorff, Jeanette and Bexte, Marie and Ruppenhofer, Josef and Ding, Yuning and Lohmann, Julian F. and Horbach, Andrea},
  booktitle = {KONVENS 2026},
  year      = {2026},
  url       = {https://www.korpuslab.uni-hamburg.de/en/konvens2026/68.pdf}
}
```

LiFT has changed since the paper was written. The current ideas are described in [Design principles](docs/design.md).

`SE_RWSE_Annotator` finds real-word spelling errors with the method from this paper:

Torsten Zesch, Dominic Gardner and Marie Bexte. 2025. [Transformer-Based Real-Word Spelling Error Feedback with Configurable Confusion Sets](https://aclanthology.org/2025.bea-1.29). In *Proceedings of the 20th Workshop on Innovative Use of NLP for Building Educational Applications (BEA 2025)*, pages 375–383.
