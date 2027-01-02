PyLift is the Python branch of the [LiFT library](https://github.com/zesch/linguistic-features-in-text).

## Installation

Core package:

```bash
pip install lift-linguistic-features-py
```

`SE_RWSE_Annotator` (real-word spelling errors) needs the `rwse` extra, which also
installs torch and transformers:

```bash
pip install "lift-linguistic-features-py[rwse]"
```

In the repository, use `poetry install --extras rwse`.

The [workbench](#workbench) needs the extra `workbench`.

Dependencies of the example notebook:

```bash
poetry install --with examples
```

spaCy language models are optional and must be installed separately when using
`Spacy_Preprocessor` with the default model names:

```bash
python -m py_lift.model_setup --languages en de fr sl tr
```

The Turkish model is not one of the official spaCy models. It is installed from
[Hugging Face](https://huggingface.co/turkish-nlp-suite/tr_core_news_md) (licence CC BY-SA 4.0).

You can set another source for any language via environment variables:

```bash
export PY_LIFT_MODEL_URL_TR="https://your-internal-source/tr_core_news_md-1.0-py3-none-any.whl"
python -m py_lift.model_setup --languages tr
```

Or via CLI:

```bash
python -m py_lift.model_setup --languages tr --model-url tr=https://your-internal-source/tr_core_news_md-1.0-py3-none-any.whl
```

You can also let the preprocessor auto-install missing models at runtime:

```python
from py_lift.preprocessing import Spacy_Preprocessor

prep = Spacy_Preprocessor("en", auto_install_models=True)
```

Without a language, the preprocessor detects the language of each text. This needs
at least a full sentence to be reliable:

```python
prep = Spacy_Preprocessor()
cas = prep.run("Das ist ein kurzer Text.")
cas.document_language  # 'de'
```

Some lists are not part of the package, because they are large or have a licence of their own, such as the
ratings for `SE_AbstractnessAnnotator`. They are downloaded on first use and kept in `~/.cache/py_lift`.
For computers without internet access, download them beforehand:

```bash
python -m py_lift.downloads
```

The environment variable `PY_LIFT_DOWNLOADS` sets another folder. The sources and licences are in the table
`shared_resources/resources/downloads.tsv`. To add a list, add a line there, and get its path in the
code with `downloaded_resource(name)`.

`SE_EvpCefrAnnotator` needs the English Vocabulary Profile, which is not included
in the package for licence reasons. Pass your own copy with `evp_file`.

PyLift is licensed under the GNU General Public License, version 3 or later.
The sources and licences of the included word lists are in
[NOTICE.md](https://github.com/zesch/linguistic-features-in-text/blob/main/shared_resources/resources/NOTICE.md).

## Standalone Python example

Run a non-visual end-to-end pipeline example:

```bash
python examples/pure_python_pipeline.py
```

The script is located at `examples/pure_python_pipeline.py` and demonstrates:

- language detection
- spaCy preprocessing
- spelling anomaly annotation
- readability + count feature extraction
- plain stdout output (no visualization)

Another example, which shows annotations in a notebook:

- `examples/visualization_notebook.ipynb`

## Workbench

The workbench is a page to try out LiFT on a text, in two steps: what is found in the text (annotators), and
what is counted (features). Everything that works for the language is calculated as you type, and the
Python code for each result is shown. The features are grouped by the generic extractor they are based on, such as
`FEL_AnnotationCounter`, and each group lets you make your own from any type, attribute and value in the text.

```bash
pip install "lift-linguistic-features-py[workbench]"
python -m py_lift.model_setup --languages de en
python -m py_lift.workbench
```

It opens in the browser, at <http://localhost:8501>. Press Ctrl+C in the terminal to stop it. The texts
stay on your computer.

Annotators and features appear there on their own, with their description and their label from `@describes(...)`.

## Documentation

```bash
poetry env use python3.13  # needed by Sphinx
poetry install --with docs
poetry run python scripts/build_docs.py
```

This creates a website in `dist/docs`. After every merge to `main`, GitHub publishes it at
<https://zesch.github.io/linguistic-features-in-text/>. The overviews by topic and by
language, the API reference and the pages about the shared resources are generated from the code and the
resources. A new annotator or feature needs three things to appear there:

- a docstring, whose first paragraph is the description
- `@supported_languages(...)`, if it does not work for every language
- `@describes(...)` from `py_lift/catalog.py` with its topic, a label for readers who do not know the code, the annotators it needs and other requirements,
  and for annotators the annotations that it creates

The features of `FE_CasToTree` are described in the list `SYNTAX_FEATURES` in `py_lift/syntax.py`. Tests
fail if a label or a description is missing.

## Release (PyPI)

Short release checklist:

1. Update the version in `pyproject.toml` and add the changes to `CHANGELOG.md`.
2. Run tests:

    ```bash
    poetry install --with dev
    poetry run pytest
    ```

Tests that need spaCy models are marked as `requires_models`, and tests that download
lists as `requires_downloads`. Both are skipped by default. Run them explicitly with:

```bash
poetry install --extras rwse
poetry run python -m py_lift.model_setup --languages de en fr sl tr
poetry run pytest --run-model-tests
```

On GitHub, they run every week and for changes that can affect the preprocessing or
the downloads (workflow `model tests`, without the test for `rwse`). The weekly run also
shows if a download link is broken.

Tests of annotators and extractors should not run a model. They can use the saved
output of `Spacy_Preprocessor` in `py_lift/tests/data/preprocessed`:
`load_saved("de_example")` from `py_lift.tests.saved_input`. To add a document, add
its text to `TEXTS` in that file. After that, or when the preprocessing has changed,
create the files again and check the differences:

```bash
poetry run python -m py_lift.tests.saved_input
```

3. Build distribution artifacts:

    ```bash
    python scripts/build_package.py
    poetry run python scripts/check_wheel.py dist/<name of the new wheel>
    ```

    Do not run `poetry build` directly: the script adds the lists from
    `shared_resources`, which the package needs.

4. Publish:

    ```bash
    export POETRY_PYPI_TOKEN_PYPI="pypi-XXXXXXXXXXXXXXXXXXXX"
    poetry publish
    ```

5. Create the release on GitHub, with the tag `v<version>` and the new section of `CHANGELOG.md`.
6. Set the next development version in `pyproject.toml`, for example `0.4.0.dev0`, so that `main` is not mistaken
   for the published version.
