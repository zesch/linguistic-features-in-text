import gzip
import hashlib
import io
import tarfile
import zipfile
from dataclasses import replace

import pytest
import requests

from py_lift import downloads
from py_lift.downloads import DownloadError, available_downloads, downloaded_resource
from py_lift.model_setup import DEFAULT_MODEL_URLS
from py_lift.utils.core import lookup_values

CONTENT = b"Word\tRating\nhouse\t8.1\n"


@pytest.mark.requires_downloads
@pytest.mark.parametrize("name", available_downloads())
def test_links(name, downloads):
    """Fails if a link is broken or the file behind it has changed."""
    assert downloaded_resource(name).stat().st_size > 1_000_000


@pytest.mark.requires_downloads
@pytest.mark.parametrize("language", DEFAULT_MODEL_URLS)
def test_model_links(language):
    """On GitHub, the installed models are cached, so that a broken link would not be noticed otherwise."""
    response = requests.head(DEFAULT_MODEL_URLS[language], allow_redirects=True, timeout=60)
    assert response.status_code == 200
    assert int(response.headers["Content-Length"]) > 1_000_000


def test_table_is_complete():
    for download in available_downloads().values():
        assert download.url.startswith("https://") and download.source.startswith("https://")
        assert len(download.sha256) == 64
        assert download.licence and download.citation


def nested_archive():
    inner, outer = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("list.csv", CONTENT)
    with tarfile.open(fileobj=outer, mode="w") as archive:
        info = tarfile.TarInfo("folder/list.zip")
        info.size = len(inner.getvalue())
        archive.addfile(info, io.BytesIO(inner.getvalue()))
    return outer.getvalue()


@pytest.fixture
def server(tmp_path, monkeypatch):
    """Replaces the table and the internet. Returns the files by address, and the list of requests."""
    files = {
        "https://example.org/a/list.txt.gz": gzip.compress(CONTENT),
        "https://example.org/list.tar": nested_archive(),
    }
    requested = []

    def get(url, timeout):
        requested.append(url)
        response = requests.Response()
        response.status_code, response._content = (200, files[url]) if url in files else (404, b"")
        return response

    def entry(name, url, member):
        return downloads.Download(name, url, member, hashlib.sha256(files[url]).hexdigest(), "licence", "source", "citation")

    table = {
        "gz": entry("gz", "https://example.org/a/list.txt.gz", ""),
        "tar": entry("tar", "https://example.org/list.tar", "folder/list.zip > list.csv"),
    }
    monkeypatch.setenv("PY_LIFT_DOWNLOADS", str(tmp_path / "new" / "folder"))
    monkeypatch.setattr(downloads, "available_downloads", lambda: table)
    monkeypatch.setattr(requests, "get", get)
    return files, requested, table


@pytest.mark.parametrize("name", ["gz", "tar"])
def test_download_only_once(name, server, caplog):
    _, requested, _ = server
    path = downloaded_resource(name)
    assert path.read_bytes() == CONTENT
    assert "Licence: licence" in caplog.text and "cite: citation" in caplog.text
    assert downloaded_resource(name) == path
    assert len(requested) == 1
    assert list(path.parent.iterdir()) == [path]


def test_new_version_is_downloaded_again(server):
    files, requested, table = server
    downloaded_resource("gz")
    url = table["gz"].url
    files[url] = gzip.compress(b"new")
    table["gz"] = replace(table["gz"], sha256=hashlib.sha256(files[url]).hexdigest())
    assert downloaded_resource("gz").read_bytes() == b"new"
    assert len(requested) == 2


def test_wrong_file_is_rejected(server):
    files, _, table = server
    files[table["gz"].url] = b"<html>This page has moved</html>"
    with pytest.raises(DownloadError, match="not the expected file"):
        downloaded_resource("gz")
    assert not table["gz"].path.exists()


def test_broken_link_and_file_by_hand(server):
    files, _, table = server
    content = files.pop(table["tar"].url)
    with pytest.raises(DownloadError, match="404.*put it into the folder"):
        downloaded_resource("tar")
    downloads.download_folder().mkdir(parents=True)
    (downloads.download_folder() / "list.tar").write_bytes(content)
    assert downloaded_resource("tar").read_bytes() == CONTENT


def test_unknown_name(server):
    with pytest.raises(ValueError, match="Available: gz, tar"):
        downloaded_resource("unknown")


def test_lookup_values(tmp_path):
    path = tmp_path / "ratings.tsv"
    path.write_text('WORD\tOTHER\tRATING\n"\tx\t2.0\nhouse\tx\t8.10\nHouse\tx\t4\nnull\tx\t1\n12\tx\t5\n', encoding="utf-8")
    words = ["house", "house", '"', "null", "12", "unknown"]
    assert lookup_values(path, words, "WORD", "RATING") == {"house": "8.10", '"': "2.0", "null": "1", "12": "5"}
    assert lookup_values(path, [], "WORD", "RATING") == {}
