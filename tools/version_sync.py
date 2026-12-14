"""Maintainer tool: give the VS Code extension the version of the Python package.

Not part of the installed package. The version in ``pyproject.toml`` is the only one that
is set by hand. This tool writes it into ``vscode/package.json`` and
``vscode/package-lock.json`` (top level and root package). The VS Code Marketplace accepts
only ``major.minor.patch``: a Python pre-release such as ``0.3.0b1`` is refused, and the
extension keeps its version.

Usage::

    pixi run version-sync          # or: python tools/version_sync.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

#: Versions the VS Code Marketplace accepts: ``major.minor.patch``, numbers only.
EXTENSION_VERSION = re.compile(r"\d+\.\d+\.\d+")


def package_version(root: Path) -> str:
    """Return the version of the Python package.

    Parameters
    ----------
    root : Path
        Repository root (holds ``pyproject.toml``).

    Returns
    -------
    str
        The ``project.version`` in ``pyproject.toml``.
    """
    with open(root / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


def is_extension_version(version: str) -> bool:
    """Return whether the VS Code Marketplace accepts ``version`` (``major.minor.patch``).

    Parameters
    ----------
    version : str
        A version string.

    Returns
    -------
    bool
        True for ``0.2.1``, False for ``0.3.0b1`` or ``0.3``.
    """
    return EXTENSION_VERSION.fullmatch(version) is not None


def extension_versions(root: Path) -> dict[str, str]:
    """Return every version field of the extension.

    Parameters
    ----------
    root : Path
        Repository root (holds ``vscode/``).

    Returns
    -------
    dict[str, str]
        Version per field: ``package.json``, ``package-lock.json`` (top level) and
        ``package-lock.json packages[""]`` (root package).
    """
    package = _load(root / "vscode" / "package.json")
    lock = _load(root / "vscode" / "package-lock.json")
    return {
        "package.json": package["version"],
        "package-lock.json": lock["version"],
        'package-lock.json packages[""]': lock["packages"][""]["version"],
    }


def sync(root: Path, version: str) -> list[Path]:
    """Write ``version`` into ``vscode/package.json`` and ``vscode/package-lock.json``.

    Only the version fields change; the files keep the npm layout (2 spaces, final
    newline). A file that already has the version is not written.

    Parameters
    ----------
    root : Path
        Repository root (holds ``vscode/``).
    version : str
        The new version, ``major.minor.patch``.

    Returns
    -------
    list[Path]
        The files that were written.

    Raises
    ------
    ValueError
        If the Marketplace does not accept ``version`` (for example a pre-release).
    """
    if not is_extension_version(version):
        raise ValueError(
            f"version {version!r} is not major.minor.patch, which the VS Code Marketplace needs; "
            "the extension keeps its version"
        )
    changed: list[Path] = []

    path = root / "vscode" / "package.json"
    package = _load(path)
    if package["version"] != version:
        package["version"] = version
        _dump(path, package)
        changed.append(path)

    path = root / "vscode" / "package-lock.json"
    lock = _load(path)
    if lock["version"] != version or lock["packages"][""]["version"] != version:
        lock["version"] = version
        lock["packages"][""]["version"] = version
        _dump(path, lock)
        changed.append(path)

    return changed


def _load(path: Path) -> dict[str, Any]:
    """Read a JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def _dump(path: Path, data: dict[str, Any]) -> None:
    """Write a JSON file as npm does (2 spaces, no ASCII escapes, final newline)."""
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    """Run the tool on this repository; return the exit status."""
    parser = argparse.ArgumentParser(
        description="Write the version in pyproject.toml into vscode/package.json and vscode/package-lock.json."
    )
    parser.parse_args(argv)
    version = package_version(ROOT)
    try:
        changed = sync(ROOT, version)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    for path in changed:
        print(f"{path.relative_to(ROOT).as_posix()}: version {version}")
    if not changed:
        print(f"the extension already has version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
