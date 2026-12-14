"""The maintainer tool tools/version_sync.py and the versions of the package and the extension."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import version_sync as vs  # noqa: E402

REPO = Path(__file__).parents[1]


def test_extension_has_package_version() -> None:
    """The extension has the version of the Python package (run ``pixi run version-sync``)."""
    version = vs.package_version(REPO)
    if not vs.is_extension_version(version):
        pytest.skip(f"pre-release {version}: the extension keeps its own version")
    for field, found in vs.extension_versions(REPO).items():
        assert found == version, f"{field} has {found}, pyproject.toml {version}: run 'pixi run version-sync'"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A pyproject.toml at version 1.0.0 and copies of the extension's package files at 0.1.0."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "pylamda"\nversion = "1.0.0"\n')
    (tmp_path / "vscode").mkdir()
    for name in ("package.json", "package-lock.json"):
        shutil.copy(REPO / "vscode" / name, tmp_path / "vscode" / name)
    vs.sync(tmp_path, "0.1.0")
    return tmp_path


@pytest.mark.parametrize(
    ("version", "accepted"),
    [("0.2.1", True), ("10.20.30", True), ("0.3.0b1", False), ("0.3.0.dev1", False), ("0.3", False), ("v0.3.0", False)],
)
def test_is_extension_version(version: str, accepted: bool) -> None:
    assert vs.is_extension_version(version) is accepted


def test_package_version(repo: Path) -> None:
    assert vs.package_version(repo) == "1.0.0"


def test_sync_writes_all_version_fields(repo: Path) -> None:
    changed = vs.sync(repo, "1.2.3")
    assert changed == [repo / "vscode" / "package.json", repo / "vscode" / "package-lock.json"]
    assert set(vs.extension_versions(repo).values()) == {"1.2.3"}


def test_sync_changes_only_the_version(repo: Path) -> None:
    before = {name: json.loads((repo / "vscode" / name).read_text()) for name in ("package.json", "package-lock.json")}
    vs.sync(repo, "1.2.3")
    for name, data in before.items():
        after = json.loads((repo / "vscode" / name).read_text())
        data["version"] = "1.2.3"
        if name == "package-lock.json":
            data["packages"][""]["version"] = "1.2.3"
        assert after == data


def test_sync_keeps_npm_layout(repo: Path) -> None:
    vs.sync(repo, "1.2.3")
    text = (repo / "vscode" / "package.json").read_text()
    assert text.startswith('{\n  "name": "lamda",\n')
    assert '  "version": "1.2.3",\n' in text and text.endswith("}\n")


def test_sync_same_version_writes_nothing(repo: Path) -> None:
    assert vs.sync(repo, "0.1.0") == []


def test_sync_fixes_only_the_lock_file(repo: Path) -> None:
    lock = repo / "vscode" / "package-lock.json"
    data = json.loads(lock.read_text())
    data["packages"][""]["version"] = "0.0.9"
    lock.write_text(json.dumps(data, indent=2) + "\n")
    assert vs.sync(repo, "0.1.0") == [lock]
    assert set(vs.extension_versions(repo).values()) == {"0.1.0"}


def test_sync_refuses_pre_release(repo: Path) -> None:
    with pytest.raises(ValueError, match="major.minor.patch"):
        vs.sync(repo, "0.3.0b1")
    assert set(vs.extension_versions(repo).values()) == {"0.1.0"}


def test_main(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(vs, "ROOT", repo)
    assert vs.main([]) == 0
    assert capsys.readouterr().out == "vscode/package.json: version 1.0.0\nvscode/package-lock.json: version 1.0.0\n"
    assert vs.main([]) == 0
    assert capsys.readouterr().out == "the extension already has version 1.0.0\n"


def test_main_refuses_pre_release(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "pyproject.toml").write_text('[project]\nname = "pylamda"\nversion = "1.1.0b1"\n')
    monkeypatch.setattr(vs, "ROOT", repo)
    assert vs.main([]) == 1
    assert "not major.minor.patch" in capsys.readouterr().err
