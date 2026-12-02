"""The summary of a LAMDA file: pylamda.info and pylamda info."""

from __future__ import annotations

import csv
import io
import json

import pytest
from helpers import LAMDA, collision_block, make_lamda

import pylamda
from pylamda import Info, NotLamdaError
from pylamda.cli import main
from pylamda.summary import UNKNOWN, lines, wavelength_text

HC_K = 1.438776877
C_UM_GHZ = 299_792.458  # wavelength [um] = C_UM_GHZ / frequency [GHz]


def _write(tmp_path, name: str = "x.dat", **parts) -> str:
    path = tmp_path / name
    path.write_text(make_lamda(**parts))
    return str(path)


def test_info_values(tmp_path):
    item = pylamda.info(_write(tmp_path))
    assert isinstance(item, Info)
    assert (item.molecule, item.mass, item.n_levels, item.n_lines) == ("X", 28.0, 3, 2)
    assert item.e_min == 0.0
    assert item.e_max == pytest.approx(11.534919 * HC_K)
    assert item.wavelength_min == pytest.approx(C_UM_GHZ / 230.5369826)
    assert item.wavelength_max == pytest.approx(C_UM_GHZ / 115.2711894)
    assert item.eup_max == pytest.approx(item.e_max)
    [p] = item.partners
    assert (p.name, p.partner_id, p.n_transitions, p.n_temperatures) == ("p-H2", 2, 3, 2)
    assert (p.t_min, p.t_max, p.complete) == (10.0, 20.0, True)
    assert (item.source, item.origin, item.dataset_doi) == (UNKNOWN, UNKNOWN, None)


def test_info_from_data_keeps_the_path(tmp_path):
    path = _write(tmp_path)
    assert pylamda.info(pylamda.read(path)).path == path


def test_incomplete_partner_and_several_partners(tmp_path):
    item = pylamda.info(
        _write(
            tmp_path,
            npart="2",
            after=collision_block("4 X + e", rates="1 2 1 1.0e-9 2.0e-9 3.0e-9", ntemp="3", temps="100 1000 10000"),
        )
    )
    assert [p.name for p in item.partners] == ["p-H2", "e"]
    e = item.partners[1]
    assert (e.n_transitions, e.n_temperatures, e.t_min, e.t_max, e.complete) == (1, 3, 100.0, 10000.0, False)
    assert "e (1, 3 T: 100-10000 K)" in str(item)


def test_wavelength_from_the_levels_without_a_frequency(tmp_path):
    item = pylamda.info(_write(tmp_path, lines="1 2 1 7.203e-08 0.0 5.532\n2 3 2 6.910e-07 0.0 16.596"))
    assert item.wavelength_max == pytest.approx(1e4 / 3.845033)  # 1 / dE [cm] in um
    assert item.wavelength_min == pytest.approx(1e4 / (11.534919 - 3.845033))


def test_highest_level_without_lines(tmp_path):
    item = pylamda.info(
        _write(
            tmp_path,
            nlev="4",
            levels="1 0.0 1.0 J=0\n2 3.845033 3.0 J=1\n3 11.534919 5.0 J=2\n4 23.0 7.0 J=3",
            rates="1 2 1 1.0e-11 2.0e-11",
            ncol="1",
        )
    )
    assert item.eup_max < item.e_max
    assert f"E_up <= {item.eup_max:.3g} K" in str(item)


@pytest.mark.parametrize(
    ("source", "origin"),
    [
        ("LAMDA https://home.strw.leidenuniv.nl/~moldata/datafiles/co.dat, retrieved 2026-11-24", "LAMDA"),
        ("CHIANTI 11.0.2, ion ne_2", "CHIANTI"),
        ("made with make_x.py", "other"),
    ],
)
def test_source_and_origin(tmp_path, source, origin):
    item = pylamda.info(_write(tmp_path, after=f"!SOURCE: {source}\n"))
    assert (item.source, item.origin) == (source, origin)
    assert f"source    {source}" in str(item)
    assert item.fields()[4] == origin


@pytest.mark.parametrize(
    ("um", "text"),
    [(0.6563, "656 nm"), (32.5, "32.5 um"), (2600.75, "2.6 mm"), (1.8e5, "18 cm"), (2e6, "2 m"), (None, "?")],
)
def test_wavelength_text(um, text):
    assert wavelength_text(um) == text


def test_text_and_line(tmp_path):
    item = pylamda.info(_write(tmp_path, name="co.dat"))
    assert str(item).splitlines() == [
        "co.dat",
        "  molecule  X (28)",
        "  levels    3 (0-16.6 K)",
        "  lines     2 (1.3 mm - 2.6 mm)",
        "  partners  p-H2 (3, 2 T: 10-20 K, complete)",
        "  source    UNKNOWN",
    ]
    assert (
        item.line() == "co.dat  X (28)  3 lev (0-16.6 K)  2 lin (1.3 mm - 2.6 mm)  UNKNOWN  p-H2 (3, 10-20 K, complete)"
    )


def test_lines_are_aligned():
    items = [pylamda.info(path) for path in sorted(LAMDA.glob("*.dat"))]
    rows = lines(items)
    assert len(rows) == len(items)
    starts = {row.index(item.fields()[-1]) for row, item in zip(rows, items, strict=True)}
    assert len(starts) == 1  # the partner column starts at the same place in every row


def test_not_a_lamda_file(tmp_path):
    other = tmp_path / "other.txt"
    other.write_text("!MOLECULE\nX\n")
    with pytest.raises(NotLamdaError):
        pylamda.info(other)


# --- command line ---


def _run(capsys, *args: str) -> tuple[int, str, str]:
    code = main(["info", *args])
    out, err = capsys.readouterr()
    return code, out, err


def test_cli_one_file_on_several_lines(tmp_path, capsys):
    path = _write(tmp_path)
    code, out, err = _run(capsys, path)
    assert code == 0 and err == ""
    assert out.splitlines()[0] == "x.dat" and "  partners  p-H2" in out


def test_cli_several_files_one_line_each_and_skip(tmp_path, capsys):
    a, b = _write(tmp_path, "a.dat"), _write(tmp_path, "b.dat", molecule="Y")
    other = tmp_path / "other.txt"
    other.write_text("not a LAMDA file\n")
    code, out, err = _run(capsys, a, str(other), b)
    assert code == 0
    rows = out.splitlines()
    assert [row.split()[0] for row in rows] == ["a.dat", "b.dat"]
    assert "1 file skipped (not a LAMDA file)" in err


def test_cli_unreadable_file(tmp_path, capsys):
    broken = _write(tmp_path, "broken.dat", ncol_comment="-")
    code, out, err = _run(capsys, broken, _write(tmp_path))
    assert code == 2
    assert "broken.dat: not readable" in err
    assert out.split()[0] == "x.dat"


def test_cli_missing_file(tmp_path, capsys):
    code, _, err = _run(capsys, str(tmp_path / "missing.dat"))
    assert code == 2 and "cannot open" in err


def test_cli_json(tmp_path, capsys):
    code, out, _ = _run(capsys, "--format", "json", _write(tmp_path))
    [item] = json.loads(out)
    assert code == 0
    assert item["molecule"] == "X" and item["partners"][0]["complete"] is True and item["origin"] == UNKNOWN


def test_cli_csv(tmp_path, capsys):
    code, out, _ = _run(capsys, "--format", "csv", _write(tmp_path, "a.dat"), _write(tmp_path, "b.dat"))
    rows = list(csv.DictReader(io.StringIO(out)))
    assert code == 0 and len(rows) == 2
    assert rows[0]["n_levels"] == "3" and rows[0]["partners"] == "p-H2 (3, 2 T: 10-20 K, complete)"
