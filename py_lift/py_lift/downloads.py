"""
Lists that are not part of the package, because they are large or have a licence of their own.

They are described in ``shared_resources/resources/downloads.tsv`` and downloaded when they are needed for the first
time. To download all of them beforehand, for example for a computer without internet access:

    python -m py_lift.downloads

They are kept in ``~/.cache/py_lift``. The environment variable ``PY_LIFT_DOWNLOADS`` sets another folder.
"""
import argparse
import csv
import gzip
import hashlib
import io
import logging
import os
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Dict
from urllib.parse import urlparse

import requests

from py_lift.utils.resources import resource_path

logger = logging.getLogger(__name__)


class DownloadError(RuntimeError):
    pass


@dataclass(frozen=True)
class Download:
    """A line of ``downloads.tsv``."""

    name: str
    url: str
    file_in_archive: str  # '>' separates the steps if an archive contains another one
    sha256: str  # of the downloaded file, before it is unpacked
    licence: str
    source: str
    citation: str

    @property
    def download_name(self) -> str:
        return PurePosixPath(urlparse(self.url).path).name

    @property
    def path(self) -> Path:
        # With the checksum in the name, so that a new version in the table is downloaded again
        return download_folder() / f"{self.name}-{self.sha256[:8]}.tsv"


def download_folder() -> Path:
    folder = os.environ.get("PY_LIFT_DOWNLOADS")
    return Path(folder).expanduser() if folder else Path.home() / ".cache" / "py_lift"


def available_downloads() -> Dict[str, Download]:
    with open(resource_path("downloads.tsv"), encoding="utf-8", newline="") as file:
        rows = csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE)
        return {row["name"]: Download(**row) for row in rows}


def downloaded_resource(name: str) -> Path:
    """Return the path of a list from ``downloads.tsv``. It is downloaded if it is not there yet."""
    downloads = available_downloads()
    if name not in downloads:
        raise ValueError(f"Unknown download '{name}'. Available: {', '.join(downloads)}")
    download = downloads[name]
    if not download.path.is_file():
        content = _unpack(download, _get_file(download))
        _write(download.path, content)
    return download.path


def _get_file(download: Download) -> bytes:
    """Return the file as it was downloaded, from the folder if the user has put it there, otherwise from the internet."""
    local = download_folder() / download.download_name
    help_text = (
        f"You can also download {download.url} yourself and put it into the folder '{download_folder()}'. "
        f"The list is described at {download.source}"
    )
    if local.is_file():
        origin, content = str(local), local.read_bytes()
    else:
        # A warning, so that it is visible without any settings
        logger.warning(
            "Downloading '%s' from %s. Licence: %s. Please cite: %s",
            download.name, download.url, download.licence, download.citation,
        )
        try:
            response = requests.get(download.url, timeout=60)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise DownloadError(f"The list '{download.name}' could not be downloaded: {exc}. {help_text}") from exc
        origin, content = download.url, response.content

    if hashlib.sha256(content).hexdigest() != download.sha256:
        raise DownloadError(f"{origin} is not the expected file, it may have changed or be incomplete. {help_text}")
    return content


def _unpack(download: Download, content: bytes) -> bytes:
    if download.download_name.endswith(".gz"):
        content = gzip.decompress(content)
    for member in filter(None, (step.strip() for step in download.file_in_archive.split(">"))):
        if content.startswith(b"PK"):
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                content = archive.read(member)
        else:
            with tarfile.open(fileobj=io.BytesIO(content)) as archive:
                content = archive.extractfile(member).read()
    return content


def _write(path: Path, content: bytes) -> None:
    """Write the file in one step, so that other processes never see an incomplete one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def main() -> None:
    names = list(available_downloads())
    parser = argparse.ArgumentParser(description="Download lists that are not part of the package.")
    parser.add_argument("names", nargs="*", metavar="name", help=f"One or more of: {', '.join(names)}. Default: all")
    for name in parser.parse_args().names or names:
        print(f"{name}: {downloaded_resource(name)}")


if __name__ == "__main__":
    main()
