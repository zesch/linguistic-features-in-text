from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parents[1]

# The lists are shared with the Java code, so they live outside the Python package.
_REPO_DIR = _PACKAGE_DIR.parents[1] / "shared_resources" / "resources"

# Location of the lists in an installed package, where there is no repository.
_BUNDLED_DIR = _PACKAGE_DIR / "resources"


def resource_path(relative: str) -> Path:
    """
    Return the path of a shared resource file.

    :param relative: Path relative to 'shared_resources/resources',
        e.g. 'easy_words/en_BNC_easy_words.txt'.
    """
    # The repository comes first, so that a stale bundled copy never hides an edited list.
    for base in (_REPO_DIR, _BUNDLED_DIR):
        path = base / relative
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"LiFT resource '{relative}' not found (looked in '{_REPO_DIR}' and '{_BUNDLED_DIR}')."
    )
