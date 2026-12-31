"""
Build the documentation as a website, including the pages that come from the code and the resources.

Run it in the folder 'py_lift', with Python 3.13:
    poetry install --with docs
    poetry run python scripts/build_docs.py
"""
import argparse
import csv
import importlib
import inspect
import pkgutil
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import py_lift.annotators
from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.extractors import FEL_BaseExtractor

REPO = Path(__file__).resolve().parents[2]
REPO_URL = "https://github.com/zesch/linguistic-features-in-text/blob/main"
STAGES = "shared_resources/resources/stage"

# Files outside of 'docs' that are pages of the documentation
PAGES = {
    "README.md": "introduction.md",
    f"{STAGES}/README.md": "stages.md",
    "shared_resources/resources/NOTICE.md": "resources.md",
    "py_lift/CHANGELOG.md": "changelog.md",
}

ANNOTATOR_MODULES = [f"py_lift.annotators.{m.name}" for m in pkgutil.iter_modules(py_lift.annotators.__path__)]
FEATURE_MODULES = ["py_lift.extractors", "py_lift.extractors_specific", "py_lift.readability"]
OTHER_MODULES = ["py_lift.preprocessing", "py_lift.syntax", "py_lift.utils.core", "py_lift.utils.resources"]
REFERENCE = [*ANNOTATOR_MODULES, *FEATURE_MODULES, *OTHER_MODULES]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the documentation as a website.")
    parser.add_argument("--output", type=Path, default=REPO / "py_lift" / "dist" / "docs")
    output = parser.parse_args().output

    with open(REPO / "py_lift" / "pyproject.toml", "rb") as file:
        version = tomllib.load(file)["project"]["version"]

    # Built from a copy, so that the generated pages do not end up in the repository
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "docs"
        shutil.copytree(REPO / "docs", source)
        shutil.copy(REPO / "py_lift" / "examples" / "pure_python_pipeline.py", source)  # shown in the tutorial
        shutil.copy(REPO / "assets" / "img" / "logo.png", source / "_static")
        for page in source.glob("*.md"):
            page.write_text(fix_links(page.read_text(encoding="utf-8"), "docs"), encoding="utf-8")
        for name, content in generated_pages().items():
            page = source / name
            page.parent.mkdir(exist_ok=True)
            page.write_text(content, encoding="utf-8")
        # -W: a warning, such as a broken link, fails the build
        command = [sys.executable, "-m", "sphinx", "-W", "--keep-going", "-q", "-b", "html"]
        command += ["-D", f"release={version}", "-D", f"html_title=LiFT {version}", source, output]
        result = subprocess.run(command).returncode
    if result == 0:
        print(f"Documentation: {output / 'index.html'}")
    return result


def generated_pages() -> dict[str, str]:
    pages = {
        page: fix_links((REPO / source).read_text(encoding="utf-8"), posixpath.dirname(source))
        for source, page in PAGES.items()
    }
    pages["stages.md"] += stage_tables()
    pages["overview.md"] = overview()
    for module in REFERENCE:
        name = module.removeprefix("py_lift.")
        directive = f"```{{eval-rst}}\n.. automodule:: {module}\n   :members:\n   :undoc-members:\n   :show-inheritance:\n```"
        pages[f"reference/{module}.md"] = f"# {name}\n\n{directive}\n"
    return pages


def fix_links(markdown: str, folder: str) -> str:
    """Point relative links to other pages of the documentation, or to GitHub for files that are not part of it."""

    def replace(match):
        target, anchor = match.group(1), match.group(2) or ""
        path = posixpath.normpath(posixpath.join(folder, target))
        if path in PAGES:
            return f"]({PAGES[path]}{anchor})"
        if path.startswith("docs/"):
            return f"]({path.removeprefix('docs/')}{anchor})"
        if not (REPO / path).exists():
            raise ValueError(f"Broken link to '{target}' in '{folder}'")
        return f"]({REPO_URL}/{path}{anchor})"

    return re.sub(r"\]\((?![a-z]+:|#)([^)#\s]+)(#[^)]*)?\)", replace, markdown)


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(cell.replace("|", "\\|") for cell in line) + " |" for line in lines) + "\n"


def overview() -> str:
    """List all annotators (SE_) and features (FE_) with their supported languages."""
    annotators = class_rows(ANNOTATOR_MODULES, SEL_BaseAnnotator, "SE_")
    features = class_rows(FEATURE_MODULES, FEL_BaseExtractor, "FE_")
    header = ["Name", "Description", "Languages"]
    return f"""# Annotators and features

This page is generated from the code.

## Annotators

Annotators add linguistic structures to a document, such as spelling errors or finite verbs.
They need a document with tokens, which `Spacy_Preprocessor` creates.

{table(header, annotators)}
## Features

Features are numbers that describe a document as a whole. Some of them need an annotator to run first.

{table(header, features)}
You can also build your own features with the general classes in
[extractors](reference/py_lift.extractors.md), such as `FEL_AnnotationCounter` or `FEL_AnnotationRatio`.
"""


def class_rows(modules: list[str], base: type, prefix: str) -> list[list[str]]:
    rows = []
    for name in modules:
        module = importlib.import_module(name)
        for cls in vars(module).values():
            if not (inspect.isclass(cls) and cls.__module__ == name and issubclass(cls, base)):
                continue
            if cls.__name__.startswith(prefix):
                languages = ", ".join(sorted(cls.supported_languages)) if getattr(cls, "supported_languages", None) else "any"
                link = f"{{py:class}}`~{name}.{cls.__name__}`"
                rows.append([link, summary(cls), languages])
    return sorted(rows)


def summary(cls: type) -> str:
    """Return the first paragraph of the docstring of the class itself."""
    doc = inspect.cleandoc(cls.__dict__.get("__doc__") or "")
    return " ".join(doc.split("\n\n")[0].split()).replace("``", "`")


def stage_tables() -> str:
    text = ""
    for rules in sorted((REPO / STAGES).glob("*/*_rules.tsv")):
        stage, language = rules.stem.removesuffix("_rules"), rules.parent.name
        examples = rules.with_name(f"{stage}_examples.tsv")
        text += f"\n## {stage}, language '{language}'\n\n### Rules\n\n{tsv_table(rules)}\n### Examples\n\n{tsv_table(examples)}"
    return text


def tsv_table(path: Path) -> str:
    with open(path, encoding="utf-8-sig", newline="") as file:
        header, *rows = csv.reader(file, delimiter="\t")
    return table(header, [row + [""] * (len(header) - len(row)) for row in rows])


if __name__ == "__main__":
    raise SystemExit(main())
