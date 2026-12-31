# Changelog

## Unreleased

### Breaking

- rwse-checker, and with it torch and transformers, is no longer installed by default. To use `SE_RWSE_Annotator`, install the extra: `pip install "lift-linguistic-features-py[rwse]"`.

### Fixed

- `detect_language` returns `None` when it cannot determine the language, for example for an empty text. It crashed before.
- `SE_EvpCefrAnnotator` picked an arbitrary level for words with several levels, which could change between runs. It now uses the lowest one, and stores the level as a number from 1 to 6. Lists with the levels A1 to C2 work as well.
- The readability features could use the wrong language, for example count English syllables in a German text, if features for several languages were created in the same program.
- `SE_OOV_Annotator` with `case_sensitive=True` marked known words as unknown when they were capitalised at the start of a sentence, such as "Das".

### Changed

- Word lists are read once and then kept in memory, instead of being read again for every document. This mainly speeds up `SE_OOV_Annotator`.
- `SEL_ListReader.read_list` returns a `frozenset`, which cannot be modified.
- All list annotators raise `UnsupportedLanguageError` for an unsupported language.
- `Spacy_Preprocessor` stores the language in the document. Annotators created for another language now raise `UnsupportedLanguageError`, instead of processing the document with the wrong resources.

### Added

- `SE_AuxiliaryVerbAnnotator` for German and English marks the forms of auxiliary verbs, as in the Java version.
- `SE_ConnectivesAnnotator` for German and English marks connectives, including those of several words such as "on the other hand".
- `Spacy_Preprocessor` annotates noun phrases for German, English, French and Turkish, so that `FE_NounPhrasesPerSentence` can count them. For other languages, the feature is not added, instead of being 0.
- `SE_EvpCefrAnnotator` also marks phrases such as "on the other hand". Their words no longer get separate levels. `phrases=False` restores the annotation of single words only.
- `Spacy_Preprocessor` can be created without a language. It then detects the language of each text.
- `FE_MATTR` calculates the moving-average type-token ratio, for all words or for single parts of speech.
- The list annotators can be created without a language, for example `SE_FiniteVerbAnnotator()`. They then use the list for the language of each document.
- `SE_NominalizationAnnotator` for German marks nominalizations by their suffix, as in the Java version.
- The rule for the stage `VEND` is now a decision table that can be edited without programming, with example sentences. `python -m py_lift.stage.check_rules` shows which row decides each example. The results of `SE_StageAnnotator` do not change.
- `SE_PhoneticAnnotator` adds a phonetic code to each token, which is the same for words that sound similar. It uses Cologne phonetics for German and Soundex for English. This adds the small dependency `cologne-phonetics`.
- `SEL_ListAnnotator` and `SEL_PosListAnnotator` as base classes for annotators that use a list per language.
- The documentation shows what LiFT can measure by topic, and what works for each language. For this, all annotators and features have labels (`@describes` in `py_lift.catalog`), and `SYNTAX_FEATURES` describes the 30 features of `FE_CasToTree`.
- Documentation with an overview of all annotators and features, generated from the code. Build it with `python scripts/build_docs.py`.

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
