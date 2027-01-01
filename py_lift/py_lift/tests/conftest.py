import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--run-model-tests",
        action="store_true",
        default=False,
        help="Run tests marked with 'requires_models' or 'requires_downloads', which need NLP models or internet access.",
    )


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "requires_models: tests that require external NLP models to be installed",
    )
    config.addinivalue_line("markers", "requires_downloads: tests that download the lists in downloads.tsv")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-model-tests"):
        return

    skip_model_tests = pytest.mark.skip(
        reason="requires external NLP models; run with --run-model-tests",
    )
    for item in items:
        if "requires_models" in item.keywords:
            item.add_marker(skip_model_tests)
        if "requires_downloads" in item.keywords:
            item.add_marker(pytest.mark.skip(reason="requires internet access; run with --run-model-tests"))


@pytest.fixture(scope="session")
def downloads(tmp_path_factory):
    """Use an empty folder for the downloads, so that the links are tested every time."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("PY_LIFT_DOWNLOADS", str(tmp_path_factory.mktemp("downloads")))
        yield
