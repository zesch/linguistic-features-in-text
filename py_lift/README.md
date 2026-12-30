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

Optional tooling dependencies (examples/workbench):

```bash
poetry install --with examples
```

spaCy language models are optional and must be installed separately when using
`Spacy_Preprocessor` with the default model names:

```bash
python -m py_lift.model_setup --languages en de fr sl tr
```

For Turkish (`tr_core_news_md`) and for `SE_AbstractnessAnnotator`
(`lift-resources-lists`), install the required internal packages from your
organization's package source.

`py_lift.model_setup` supports language-specific wheel URLs via built-in defaults
and overrides. Turkish currently uses this built-in URL by default:

`https://pypi.cats.fernuni-hagen.de/packages/tr_core_news_md-1.0-py3-none-any.whl`

You can override sources for any language via environment variables:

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

Other examples (now also in top-level `examples/`):

- `examples/visualization_streamlit.py`
- `examples/visualization_notebook.ipynb`

## Documentation

```bash
poetry install --with docs
poetry run python scripts/build_docs.py
```

This creates a website in `dist/docs`. The overview of annotators and features, the
reference and the pages about the shared resources are generated from the code and the
resources, so new annotators appear automatically. Their descriptions come from the docstrings.

## Release (PyPI)

Short release checklist:

1. Update the version in `pyproject.toml` and add the changes to `CHANGELOG.md`.
2. Run tests:

    ```bash
    poetry install --with dev
    poetry run pytest
    ```

Model-dependent tests (for example `py_lift/tests/test_preprocessing.py`) are
marked as `requires_models` and skipped by default. Run them explicitly with:

```bash
poetry install --extras rwse
poetry run pytest --run-model-tests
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