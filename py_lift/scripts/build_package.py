"""
Build the sdist and wheel, including the lists from 'shared_resources'.

The lists are shared with the Java code, so they are only copied into the package
for the build and removed afterwards. Arguments are passed on to 'poetry build'.
"""
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parent
RESOURCES = REPO / "shared_resources" / "resources"
BUNDLED = PROJECT / "py_lift" / "resources"
LICENSE = PROJECT / "LICENSE"

EXCLUDED = (
    # English Vocabulary Profile: may not be redistributed without permission
    "evp/",
    "english_vocabulary_profile/",
    # Build files, not resources
    "build_all.sh",
    "lift_resources_lists/info.txt",
    "lift_resources_lists/poetry.lock",
    "lift_resources_lists/poetry.toml",
    "lift_resources_lists/pyproject.toml",
    "lift_resources_lists/lift_resources_lists/__init__.py",
    "lift_resources_lists/lift_resources_lists/abstractness/",
)


def bundled_files() -> list[str]:
    # Only tracked files, so that local data is never published by accident
    output = subprocess.run(
        ["git", "ls-files", "-z"], cwd=RESOURCES, check=True, capture_output=True, text=True
    ).stdout
    return [name for name in output.split("\0") if name and not name.startswith(EXCLUDED)]


def main() -> int:
    for path in (BUNDLED, LICENSE):
        if path.exists():
            print(f"{path} already exists. Remove it before building.", file=sys.stderr)
            return 1
    try:
        for name in bundled_files():
            target = BUNDLED / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(RESOURCES / name, target)
        shutil.copyfile(REPO / "LICENSE", LICENSE)
        return subprocess.run(["poetry", "build", *sys.argv[1:]], cwd=PROJECT).returncode
    finally:
        shutil.rmtree(BUNDLED, ignore_errors=True)
        LICENSE.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
