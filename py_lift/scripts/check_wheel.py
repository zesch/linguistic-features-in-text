"""
Check that a built wheel works without the repository.

Run it in an environment with the dependencies installed:
    python scripts/check_wheel.py dist/<name>.whl
"""
import sys
import tempfile
import zipfile
from pathlib import Path


def main(wheel: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            archive.extractall(folder)
        assert not [n for n in names if "evp" in n.lower().split("/") or "english_vocabulary_profile" in n]
        assert "py_lift/resources/NOTICE.md" in names
        assert {"py_lift/workbench/page.html", "py_lift/workbench/logo.png"} <= set(names)
        assert [n for n in names if ".dist-info/" in n and n.endswith("LICENSE")]

        sys.path.insert(0, folder)
        import py_lift
        assert Path(py_lift.__file__).resolve().is_relative_to(Path(folder).resolve()), py_lift.__file__

        from py_lift.annotators.lists import (
            SE_ConnectivesAnnotator,
            SE_AuxiliaryVerbAnnotator, SE_EasyWordAnnotator, SE_FiniteVerbAnnotator, SE_ModalVerbAnnotator, SE_OOV_Annotator,
            SE_NominalizationAnnotator,
        )
        from py_lift.annotators.vocabulary import SE_EvpCefrAnnotator
        from py_lift.stage.vend import vend_table
        from py_lift.syntax import FE_CasToTree
        from py_lift.utils.core import load_lift_typesystem

        for language in ("en", "de", "sl"):
            assert SE_FiniteVerbAnnotator(language).read_list()
        for language in ("en", "de"):
            assert SE_AuxiliaryVerbAnnotator(language).read_list()
            assert SE_FiniteVerbAnnotator(language, method="words").read_list()
            assert SE_ConnectivesAnnotator(language).read_list()
        assert SE_ModalVerbAnnotator("de").read_list()
        assert SE_NominalizationAnnotator("de").read_list()
        assert SE_EasyWordAnnotator("en").read_list()
        assert SE_OOV_Annotator("de").read_list()
        assert vend_table().rows
        FE_CasToTree("layer", load_lift_typesystem(), "de", "STTS")

        try:
            SE_EvpCefrAnnotator("en")
        except FileNotFoundError as error:
            assert "evp_file" in str(error)
        else:
            raise AssertionError("EVP must not be part of the package")
    print(f"{wheel}: ok")


if __name__ == "__main__":
    main(sys.argv[1])
