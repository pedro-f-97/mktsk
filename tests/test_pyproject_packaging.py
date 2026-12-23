"""Packaging checks for pyproject.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"


def test_package_data_values_are_lists_of_strings_matching_files() -> None:
    """Every package-data value is a list of strings whose globs match files."""
    with PYPROJECT.open("rb") as handle:
        data = tomllib.load(handle)

    package_data = data["tool"]["setuptools"]["package-data"]
    assert isinstance(package_data, dict)

    for package, globs in package_data.items():
        assert isinstance(globs, list), f"{package}: package-data is not a list"
        for glob_pattern in globs:
            assert isinstance(glob_pattern, str), f"{package}: glob is not a string"

        package_dir = ROOT / Path(*package.split("."))
        for glob_pattern in globs:
            matches = list(package_dir.glob(glob_pattern))
            assert matches, (
                f"{package}: no files match {glob_pattern!r} under {package_dir}"
            )
