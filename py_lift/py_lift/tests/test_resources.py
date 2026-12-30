import pytest

from py_lift.annotators.lists import SE_FiniteVerbAnnotator, SE_ModalVerbAnnotator
from py_lift.utils import resources
from py_lift.utils.resources import resource_path

NAME = "lists/words.txt"


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    repo, bundled = tmp_path / "repo", tmp_path / "bundled"
    monkeypatch.setattr(resources, "_REPO_DIR", repo)
    monkeypatch.setattr(resources, "_BUNDLED_DIR", bundled)
    return repo, bundled


def _create(base):
    path = base / NAME
    path.parent.mkdir(parents=True)
    path.touch()
    return path


def test_repository_is_preferred(dirs):
    repo, bundled = dirs
    expected = _create(repo)
    _create(bundled)
    assert resource_path(NAME) == expected


def test_falls_back_to_bundled_copy(dirs):
    _, bundled = dirs
    expected = _create(bundled)
    assert resource_path(NAME) == expected


def test_missing_resource_is_named_in_error(dirs):
    with pytest.raises(FileNotFoundError, match=NAME):
        resource_path(NAME)


def test_list_annotators_work_from_any_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for language in ("en", "de", "sl"):
        assert SE_FiniteVerbAnnotator(language).read_list()
    assert SE_ModalVerbAnnotator("de").read_list()
