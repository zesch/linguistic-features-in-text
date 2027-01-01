# First steps with LiFT

## Python

LiFT needs Python 3.11 to 3.13.

```bash
pip install lift-linguistic-features-py
python -m py_lift.model_setup --languages en de
```

The second command installs the spaCy models for the languages you need. The available ones are `de`, `en`, `fr`, `sl` and `tr`.

To try out LiFT without programming, start the workbench. It shows what LiFT finds in a text, and what it can count:

```bash
pip install "lift-linguistic-features-py[workbench]"
python -m py_lift.workbench
```

Continue with the [tutorial](tutorial.md), or see [what LiFT can measure](overview.md) and [what works for your language](languages.md).

### Optional parts

- Real-word spelling errors (`SE_RWSE_Annotator`) need the extra `rwse`: `pip install "lift-linguistic-features-py[rwse]"`. It also installs torch and transformers.
- The abstractness ratings (`SE_AbstractnessAnnotator`) are downloaded on first use. To do that beforehand, run `python -m py_lift.downloads`. Their [licence](../shared_resources/resources/NOTICE.md) does not allow commercial use.
- The English Vocabulary Profile (`SE_EvpCefrAnnotator`) is not included for licence reasons. Pass your own copy as `evp_file`.

### Working on LiFT itself

- Install [Poetry](https://python-poetry.org).
- Clone the project and run `poetry install` in the folder `py_lift`.
- Run the tests with `poetry run pytest`.
- Build this documentation (needs Python 3.13) with `poetry install --with docs` and `poetry run python scripts/build_docs.py`.

## Java

There is no release. You need to import the whole project parallel to any other project using LiFT.
