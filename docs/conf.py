"""Sphinx configuration. Use py_lift/scripts/build_docs.py to build the documentation."""

project = "LiFT"
author = "LiFT contributors"

extensions = ["myst_parser", "sphinx.ext.autodoc", "sphinx.ext.napoleon"]
myst_heading_anchors = 3

html_theme = "furo"
html_static_path = ["_static"]
html_css_files = ["custom.css"]
# The build script copies the logo from assets/img
html_theme_options = {"light_logo": "logo.png", "dark_logo": "logo.png"}

default_role = "py:obj"
add_module_names = False
autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_typehints_description_target = "documented"
