# Changelog

## 0.3.0

### Breaking

- `Spacy_Preprocessor` handles line breaks differently, so results change for texts with several lines:
  - Words that are separated only by a line break or tab are no longer joined into one word.
  - A blank line always ends a sentence, for example after a heading. A single line break does not.
  - The document keeps the line breaks and repeated spaces of the text, and the positions of annotations refer to it. Before, they referred to a cleaned text.
- The names of features from `FEL_FeatureValueCounter` now contain the attribute, for example `POS_PosValue_nn_FEATURECOUNT` instead of `POS_nn_FEATURECOUNT`. This also changes the names of ratios that use it.
- Running an annotator or extractor again no longer adds the same results a second time. A new value of a feature replaces the old one.
- `read_tsv_to_dict` and `SE_OOV_Annotator.global_oov_counter` were removed.

### Fixed

- Punctuation such as „ “ – … no longer counts as words in `SE_TokenZipfFrequency`, `FE_FreqBandRatios`, `FE_MATTR`, `SE_OOV_Annotator` and `SE_SpellErrorAnnotator`. Results change for texts that contain it.
- `SE_RWSE_Annotator` no longer fails on long texts. It uses only the sentence as context, so results can differ for texts of several sentences.
- `SE_TreeStructureAnnotator` is much faster for texts with many sentences, and no longer prints every dependency tree. The trees are in the debug log.
- `FE_CasToTree` no longer fails on documents without sentences.
- `SE_CoarsePosTagAnnotator` keeps the original tag if it is not in the mapping.
- `SE_SpellErrorAnnotator` and `SE_TokenZipfFrequency` report a missing language clearly. Documents with the language `x-unspecified` can be processed.

### Changed

- `SE_AbstractnessAnnotator` no longer needs the package `lift-resources-lists`, and also works for English. The ratings are downloaded on first use, or beforehand with `python -m py_lift.downloads`.
- The Turkish model is installed from Hugging Face. LiFT no longer needs the internal package server.
- The language is optional for all annotators (except `SE_RWSE_Annotator`) and for the readability scores. Without it, they use the language of the document.
- Readability scores warn if the document is in another language. With `strict=True`, they raise an error.
- `FEL_AnnotationCounter` returns 0 with a warning for unknown types, unless `strict=True`.
- `FEL_FeatureValueCounter` warns if the document has no structure with the given name.
- `FEL_Length` counts line breaks and repeated spaces as one space.
- The annotators of `py_lift.annotators.misc` are now in `spelling`, `vocabulary` and `pos`. The old imports still work.
- LiFT can be installed with newer versions of `polars` (1.33.1 up to 2.x).

### Added

- New workbench: a web page that shows everything LiFT finds and counts in a text, with the Python code for each result. Install it with `pip install "lift-linguistic-features-py[workbench]"` and start it with `python -m py_lift.workbench`. It replaces the Streamlit app.
- `Spacy_Preprocessor` and `SE_CoarsePosTagAnnotator` save coarse POS tags such as `NOUN` as `coarseValue` of `POS`. They are the same for all languages.
- All features accept the option `strict`.
- `FEL_AnnotationCounter` has the parameter `name`, for the name of the feature.
- `lookup_values` reads the values of some words from a long list, without loading the whole list into memory.
- Constants in `py_lift.dkpro`: `T_FREQUENCY`, `T_EASY_WORD`, `T_ABSTRACTNESS` and `T_EVP_CEFR`.
- The documentation shows which annotations each annotator creates, and how to build your own ratios from them.

## 0.2.0

### Breaking

- rwse-checker, and with it torch and transformers, is no longer installed by default. To use `SE_RWSE_Annotator`, install the extra: `pip install "lift-linguistic-features-py[rwse]"`.
- `Spacy_Preprocessor` stores the language in the document. Annotators created for another language now raise `UnsupportedLanguageError`, instead of processing the document with the wrong resources.

### Fixed

- `detect_language` returns `None` when it cannot determine the language, for example for an empty text. It crashed before.
- `SE_EvpCefrAnnotator` picked an arbitrary level for words with several levels, which could change between runs. It now uses the lowest one, and stores the level as a number from 1 to 6. Lists with the levels A1 to C2 work as well.
- The readability features could use the wrong language, for example count English syllables in a German text, if features for several languages were created in the same program.
- `SE_OOV_Annotator` with `case_sensitive=True` marked known words as unknown when they were capitalised at the start of a sentence, such as "Das".

### Changed

- `SE_EvpCefrAnnotator` also marks phrases such as "on the other hand". Their words no longer get separate levels. `phrases=False` restores the annotation of single words only.
- Word lists are read once and then kept in memory, instead of being read again for every document. This mainly speeds up `SE_OOV_Annotator`.
- `SEL_ListReader.read_list` returns a `frozenset`, which cannot be modified.
- All list annotators raise `UnsupportedLanguageError` for an unsupported language.

### Added

- `SE_AuxiliaryVerbAnnotator` for German and English marks the forms of auxiliary verbs, as in the Java version.
- `SE_ConnectivesAnnotator` for German and English marks connectives, including those of several words such as "on the other hand".
- `Spacy_Preprocessor` annotates noun phrases for German, English, French and Turkish, so that `FE_NounPhrasesPerSentence` can count them. For other languages, the feature is not added, instead of being 0.
- `Spacy_Preprocessor` can be created without a language. It then detects the language of each text.
- `FE_MATTR` calculates the moving-average type-token ratio, for all words or for single parts of speech.
- The list annotators can be created without a language, for example `SE_FiniteVerbAnnotator()`. They then use the list for the language of each document.
- `SE_NominalizationAnnotator` for German marks nominalizations by their suffix, as in the Java version.
- The rule for the stage `VEND` is now a decision table that can be edited without programming, with example sentences. `python -m py_lift.stage.check_rules` shows which row decides each example. The results of `SE_StageAnnotator` do not change.
- `SE_PhoneticAnnotator` adds a phonetic code to each token, which is the same for words that sound similar. It uses Cologne phonetics for German and Soundex for English. This adds the small dependency `cologne-phonetics`.
- `SEL_ListAnnotator` and `SEL_PosListAnnotator` as base classes for annotators that use a list per language.
- A [documentation website](https://zesch.github.io/linguistic-features-in-text/) shows what LiFT can measure, by topic and by language. It is generated from the code.
- All annotators and features have labels with their topic and what they need (`@describes` in `py_lift.catalog`). `SYNTAX_FEATURES` describes the 30 features of `FE_CasToTree`.

## 0.1.2

### Fixed

- `py_lift.annotators.misc` could not be imported after a plain pip install, because of a stray import of `prompt_toolkit`.
- The annotators for finite verbs, modal verbs, easy words and out-of-vocabulary tokens, and `py_lift.syntax`, could not find their word lists after a pip install. The lists are now part of the package.
- The annotators for finite and modal verbs only worked when run from the `py_lift` folder of the repository.
- The workbench works with cas-visualizer 0.1.5 and no longer fails when no annotator has been run yet.

### Changed

- Python 3.11.5 or later is required.
- dkpro-cassis 0.12 is required. This allows lxml 6.1, which fixes a known vulnerability.
- rwse-checker 0.1 is required. It allows transformers 5 and calculates its scores differently, so the results of `SE_RWSE_Annotator` can differ from earlier versions.
- The package now declares its licence: GPL version 3 or later. The sources and licences of the included word lists are in `py_lift/resources/NOTICE.md`.

### Added

- `SE_EvpCefrAnnotator` accepts the path of an English Vocabulary Profile list as `evp_file`. The list itself is not part of the package for licence reasons.
