"""The command line: pylamda check."""

from __future__ import annotations

import io
import json
import subprocess
import sys

import pytest
from helpers import make_lamda

from pylamda import CODES
from pylamda.cli import main


@pytest.fixture
def files(tmp_path):
    clean = tmp_path / "clean.dat"
    clean.write_text(make_lamda())
    warning = tmp_path / "warning.dat"
    warning.write_text(make_lamda(partner="1 X + p-H2 ! https://doi.org/10.1000/x"))  # C02
    error = tmp_path / "error.dat"
    error.write_text(make_lamda(temps="20.0 10.0"))  # C05
    broken = tmp_path / "broken.dat"
    broken.write_text(make_lamda(ncol_comment="-"))  # a LAMDA header, then a count that does not read
    other = tmp_path / "other.txt"
    other.write_text("!MOLECULE\nX\n")  # ends before the molecular weight: not a LAMDA file
    return {"clean": clean, "warning": warning, "error": error, "broken": broken, "other": other}


def test_exit_codes(files, capsys):
    assert main(["check", str(files["clean"])]) == 0
    assert capsys.readouterr().out == "Found 0 issues in 1 file.\n"
    assert main(["check", str(files["clean"]), str(files["warning"])]) == 0
    assert main(["check", str(files["warning"]), str(files["error"])]) == 1
    assert main(["check", str(files["error"]), str(files["broken"])]) == 2
    assert main(["check", str(files["clean"]), str(files["other"])]) == 2
    assert main(["check", str(files["clean"]), str(files["broken"].with_name("missing.dat"))]) == 2
    out = capsys.readouterr().out
    assert "missing.dat: cannot open" in out


def test_text_output(files, capsys):
    main(["check", str(files["warning"]), str(files["broken"]), str(files["other"])])
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith(f'{files["warning"]}:19: C02 warning: partner "X + p-H2" (ID 1 = H2)')
    assert out[1].startswith(f"{files['broken']}:20: S06 error: cannot read the number of collisional transitions")
    assert out[2] == f"{files['broken']}: not readable"
    # one statement for a file that is not LAMDA, without its structure issues
    assert out[3] == f"{files['other']}: not a LAMDA file: line 2: the file ends before the molecular weight"
    assert out[4] == "Found 2 issues (1 error, 1 warning) in 3 files; 1 not a LAMDA file; 1 not readable."


def test_options(files, capsys, tmp_path):
    assert main(["check", "--error-on", "C02", str(files["warning"])]) == 1
    assert "C02 error:" in capsys.readouterr().out
    assert main(["check", "--ignore", "C", str(files["warning"]), str(files["error"])]) == 0
    assert main(["check", "--select", "F,P", "--select", "C05", str(files["error"])]) == 1
    capsys.readouterr()
    mass = tmp_path / "mass.dat"
    mass.write_text(make_lamda(molecule="13CO"))  # P04: the mass 28 is not the formula mass
    main(["check", str(mass)])
    assert " P04 " not in capsys.readouterr().out  # the physics checks are off by default
    main(["check", "--physics", str(mass)])
    assert " P04 " in capsys.readouterr().out
    main(["check", "--select", "P", str(mass)])
    assert " P04 " in capsys.readouterr().out
    main(["check", "--select", "P", "--no-physics", str(mass)])
    assert " P04 " not in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["check", "--physics", "--no-physics", str(mass)])


def test_text_output_per_file(files, capsys, monkeypatch):
    """Text output: the issues of each file are printed before the next file is checked."""
    import pylamda.cli as cli

    seen = []
    real_verify = cli.verify

    def spy(path, **kw):
        seen.append(capsys.readouterr().out)  # what was printed before this file is checked
        return real_verify(path, **kw)

    monkeypatch.setattr(cli, "verify", spy)
    main(["check", str(files["warning"]), str(files["other"]), str(files["clean"])])
    assert seen[0] == ""
    assert "C02 warning" in seen[1]
    assert "not a LAMDA file" in seen[2]
    assert capsys.readouterr().out.startswith("Found 1 issue (1 warning) in 3 files")


def test_skip_non_lamda(files, capsys):
    """--skip-non-lamda: files that are not LAMDA files give no output and do not change the exit code."""
    assert main(["check", str(files["clean"]), str(files["other"])]) == 2
    capsys.readouterr()
    assert main(["check", "--skip-non-lamda", str(files["clean"]), str(files["other"])]) == 0
    out = capsys.readouterr().out
    assert "not a LAMDA file" not in out
    assert out.splitlines()[-1] == "Found 0 issues in 1 file; 1 non-LAMDA file skipped."
    # broken LAMDA files and missing files are still reported
    args = ["check", "--skip-non-lamda", str(files["broken"]), str(files["other"]), str(files["other"])]
    assert main(args) == 2
    out = capsys.readouterr().out
    assert f"{files['broken']}: not readable" in out
    assert out.splitlines()[-1] == "Found 1 issue (1 error) in 1 file; 1 not readable; 2 non-LAMDA files skipped."
    assert main(["check", "--skip-non-lamda", str(files["clean"]), str(files["clean"].with_name("missing.dat"))]) == 2
    assert "missing.dat: cannot open" in capsys.readouterr().out
    # JSON: no entry; statistics: the summary gives the number
    assert main(["check", "--skip-non-lamda", "--format", "json", str(files["warning"]), str(files["other"])]) == 0
    assert [f["path"] for f in json.loads(capsys.readouterr().out)] == [str(files["warning"])]
    assert main(["check", "--skip-non-lamda", "--statistics", str(files["warning"]), str(files["other"])]) == 0
    assert capsys.readouterr().out.splitlines()[-1].endswith("in 1 file; 1 non-LAMDA file skipped.")
    # only files that are not LAMDA files
    assert main(["check", "--skip-non-lamda", str(files["other"])]) == 0
    assert capsys.readouterr().out == "Found 0 issues in 0 files; 1 non-LAMDA file skipped.\n"


def test_json_output(files, capsys):
    args = ["check", "--format", "json", str(files["warning"]), str(files["broken"]), str(files["other"])]
    assert main(args) == 2
    out = json.loads(capsys.readouterr().out)
    assert [(f["path"], f["readable"], f["error"]) for f in out] == [
        (str(files["warning"]), True, None),
        (str(files["broken"]), False, "not readable"),
        (str(files["other"]), False, "not a LAMDA file: line 2: the file ends before the molecular weight"),
    ]
    assert out[0]["issues"][0]["code"] == "C02" and out[0]["issues"][0]["line"] == 19
    assert out[1]["issues"][0]["code"] == "S06" and out[2]["issues"] == []


def _stdin(monkeypatch, text: str) -> None:
    """Make ``text`` the standard input (with a byte buffer, as a real stdin has)."""
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8"))


def test_stdin(files, capsys, monkeypatch):
    # --stdin-filename alone reads standard input; the issues are the same as for the file
    _stdin(monkeypatch, files["warning"].read_text())
    assert main(["check", "--format", "json", "--stdin-filename", "edited.dat"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert main(["check", "--format", "json", str(files["warning"])]) == 0
    from_file = json.loads(capsys.readouterr().out)
    assert out[0]["path"] == "edited.dat"
    assert out[0]["issues"] == from_file[0]["issues"]
    # "-" without a name, together with a file
    _stdin(monkeypatch, files["error"].read_text())
    assert main(["check", "-", str(files["clean"])]) == 1
    assert capsys.readouterr().out.startswith("-:")
    # text that does not read
    _stdin(monkeypatch, files["broken"].read_text())
    assert main(["check", "--stdin-filename", "b.dat"]) == 2
    assert "b.dat: not readable" in capsys.readouterr().out
    # standard input only once
    assert main(["check", "-", "-"]) == 2
    assert "only once" in capsys.readouterr().err


def test_statistics(files, capsys):
    main(["check", "--statistics", str(files["warning"]), str(files["error"]), str(files["clean"])])
    out = capsys.readouterr().out.splitlines()
    assert out[0].split()[:4] == ["1", "C02", "warning", "in"]
    assert out[1].split()[:4] == ["1", "C05", "error", "in"]
    assert out[-1] == "Found 2 issues (1 error, 1 warning) in 3 files."


def test_list_codes(capsys):
    assert main(["check", "--list-codes"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(CODES) and lines[0].startswith("S01  error")


def test_no_files(capsys):
    assert main(["check"]) == 2
    assert "no files given" in capsys.readouterr().err


def test_python_m(files):
    result = subprocess.run(
        [sys.executable, "-m", "pylamda", "check", str(files["error"])], capture_output=True, text=True
    )
    assert result.returncode == 1 and "C05 error" in result.stdout
