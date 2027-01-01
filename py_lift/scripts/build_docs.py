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
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from babel import Locale

import py_lift.annotators
from py_lift.catalog import TOPICS, languages_of, name_for_counting, requirements_of
from py_lift.dkpro import T_STRUCTURE
from py_lift.downloads import available_downloads
from py_lift.model_setup import DEFAULT_SPACY_MODELS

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
FEATURE_MODULES = ["py_lift.extractors", "py_lift.extractors_specific", "py_lift.readability", "py_lift.syntax"]
OTHER_MODULES = ["py_lift.catalog", "py_lift.downloads", "py_lift.preprocessing", "py_lift.utils.core", "py_lift.utils.resources"]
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
        for name in ("overview.html", "languages.html"):
            allow_line_breaks(output / name)
        print(f"Documentation: {output / 'index.html'}")
    return result


def allow_line_breaks(page: Path) -> None:
    """Let the browser break long names after an underscore or a dot. Added to the finished page, so that the search still finds them."""
    html = page.read_text(encoding="utf-8")
    html = re.sub(r'<span class="pre">[^<]*</span>', lambda match: re.sub(r"(?<!\b[SF]E)_|(?<=\w)\.(?=\w)", r"\g<0><wbr>", match.group()), html)
    page.write_text(html, encoding="utf-8")


def generated_pages() -> dict[str, str]:
    pages = {
        page: fix_links((REPO / source).read_text(encoding="utf-8"), posixpath.dirname(source))
        for source, page in PAGES.items()
    }
    pages["stages.md"] += stage_tables()
    pages["resources.md"] += downloads_table()
    entries = [*entries_of(FEATURE_MODULES, "FE_"), *entries_of(ANNOTATOR_MODULES, "SE_")]
    pages["overview.md"] = topics_page(entries)
    pages["languages.md"] = languages_page(entries)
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


@dataclass(frozen=True)
class Entry:
    """A feature or an annotator, as a row of the overview pages."""

    name: str
    topic: str
    description: str
    languages: frozenset[str]  # empty: any language
    needs: str
    creates: str  # only for annotators
    is_feature: bool


def entries_of(modules: list[str], prefix: str) -> list[Entry]:
    entries = []
    for name in modules:
        module = importlib.import_module(name)
        for cls in vars(module).values():
            if not (inspect.isclass(cls) and cls.__module__ == name and cls.__name__.startswith(prefix)):
                continue
            is_feature, languages = prefix == "FE_", languages_of(cls)
            if hasattr(cls, "features"):  # one class that calculates many features
                for info in cls.features:
                    entry = Entry(f"`{info.name}`", info.topic, info.description, languages, class_link(cls), "", is_feature)
                    entries.append(entry)
            else:
                needs = ", ".join([*map(class_link, cls.needs), *requirements_of(cls)])
                entries.append(Entry(class_link(cls), cls.topic, summary(cls), languages, needs, creates(cls), is_feature))
    return entries


def creates(cls: type) -> str:
    """Return the types of the annotations that an annotator adds, e.g. 'Structure (name = FiniteVerb)'."""
    texts = []
    for type_name, attributes in cls.creates.items():
        if type_name == T_STRUCTURE:
            details = f"`name` = `{cls.STRUCTURE_NAME}`"
        else:
            details = ", ".join(f"`{attribute}`" for attribute in attributes)
        texts.append(f"`{name_for_counting(type_name)}`" + (f" ({details})" if details else ""))
    return ", ".join(texts)


def class_link(cls: type) -> str:
    return f"{{py:class}}`~{cls.__module__}.{cls.__name__}`"


def language_name(code: str) -> str:
    return Locale("en").languages[code]


def language_names(codes: frozenset[str]) -> str:
    if not codes:
        return "any"
    if len(codes) > 12:
        return f"[{len(codes)} languages](languages.md)"
    return ", ".join(sorted(map(language_name, codes)))


def description(entry: Entry) -> str:
    # In the same cell, as another column would leave too little space for the description
    return entry.description + (f"<br>**Creates:** {entry.creates}" if entry.creates else "")


def entry_tables(entries: list[Entry], languages: bool = True) -> str:
    """Return a table of the features and one of the annotators, without those that would be empty."""
    text = ""
    for title, group in (
        ("Features", [e for e in entries if e.is_feature]),
        ("Annotators", [e for e in entries if not e.is_feature]),
    ):
        if group:
            columns = {"Name": [e.name for e in group], "Description": [description(e) for e in group]}
            if languages:
                columns["Languages"] = [language_names(e.languages) for e in group]
            if any(e.needs for e in group):
                columns["Needs"] = [e.needs for e in group]
            rows = [list(row) for row in zip(*columns.values())]
            text += f"**{title}**\n\n{table(list(columns), rows)}\n"
    return text


HOW_TO_READ = """**Features** are numbers that describe a document as a whole. **Annotators** mark words or
sentences in the document, such as spelling errors, which you can look at or count.

The column "Needs" shows what has to run or be installed first. Features that need `FE_CasToTree` are all
calculated by this class at once.

"Creates" shows the type of the annotations that an annotator adds, with its attributes in brackets.
You need it to [count them](tutorial.md#count-what-you-need). The [tutorial](tutorial.md) shows how to use annotators and features.
"""


def topics_page(entries: list[Entry]) -> str:
    """List all features and annotators by topic."""
    text = f"# What can LiFT measure?\n\n{HOW_TO_READ}\n"
    text += "See also [What works for my language?](languages.md)\n\n"
    for topic, about in TOPICS.items():
        text += f"## {topic}\n\n{about}\n\n{entry_tables([e for e in entries if e.topic == topic])}"
    return text + """## Your own features

You can count any annotation with the general classes in [extractors](reference/py_lift.extractors.md).
For example, `FEL_AnnotationCounter` counts annotations, and `FEL_AnnotationRatio` divides two counts.
The [tutorial](tutorial.md#count-what-you-need) has an example.
"""


def languages_page(entries: list[Entry]) -> str:
    """List all features and annotators by language."""
    restricted = [e for e in entries if e.languages]
    prepared = sorted(DEFAULT_SPACY_MODELS, key=language_name)
    others = frozenset().union(*(e.languages for e in restricted)) - set(prepared)
    # Many languages have nothing but the word frequencies. One list is enough for them.
    by_language: Callable[[str], list[Entry]] = lambda code: [e for e in restricted if code in e.languages]
    widespread = [e for e in restricted if len(e.languages) > 12]
    only_widespread = sorted((c for c in others if set(by_language(c)) <= set(widespread)), key=language_name)
    partial = sorted(others - set(only_widespread), key=language_name)

    text = f"""# What works for my language?

{HOW_TO_READ}
See also [What can LiFT measure?](overview.md)

| Support | Languages |
| --- | --- |
| With preprocessing | {", ".join(f"[{language_name(c)}](#{anchor(c)})" for c in prepared)} |
| Some features, without preprocessing | {", ".join(f"[{language_name(c)}](#{anchor(c)})" for c in partial)} |
| Word frequencies, without preprocessing | {", ".join(map(language_name, only_widespread))} |

`Spacy_Preprocessor` creates the tokens, sentences, parts of speech and dependencies. For languages without
preprocessing, they have to come from another tool. The readability scores only need the text.

## All languages

These work for every language, if the document has the annotations that they count.

{entry_tables([e for e in entries if not e.languages], languages=False)}"""
    for code in [*prepared, *partial]:
        text += f"## {language_name(code)}\n\nLanguage code: `{code}`. "
        text += "In addition to what works for [all languages](#all-languages):\n\n"
        found = sorted(by_language(code), key=lambda e: list(TOPICS).index(e.topic))
        text += entry_tables(found, languages=False)
    text += f"""## Other languages

For {", ".join(f"{language_name(c)} (`{c}`)" for c in only_widespread)}, in addition to what works for
[all languages](#all-languages):

{entry_tables(widespread, languages=False)}"""
    return text


def anchor(code: str) -> str:
    return language_name(code).lower().replace(" ", "-")


def summary(cls: type) -> str:
    """Return the first paragraph of the docstring of the class itself."""
    doc = inspect.cleandoc(cls.__dict__.get("__doc__") or "")
    return " ".join(doc.split("\n\n")[0].split()).replace("``", "`")


def downloads_table() -> str:
    rows = [[f"[`{d.name}`]({d.source})", d.licence, d.citation] for d in available_downloads().values()]
    return f"\n## Lists that are downloaded\n\n{table(['Name', 'Licence', 'Citation'], rows)}"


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
