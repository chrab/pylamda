"""References at fixed places: line 2, the NLEV and NLIN lines and the comment lines around them."""

from __future__ import annotations

import pytest
from helpers import make_lamda

import pylamda
from pylamda import read, verify, write
from pylamda.bib import reference_papers
from pylamda.reader import read_string
from pylamda.refsearch import collect

# the defaults of make_lamda have identifiers for the levels and the partner
_LINES_HEADER = "!TRANS + UP + LOW + EINSTEINA(s^-1) + FREQ(GHz) + E_u(K)"
_LEVELS_HEADER = "!LEVEL + ENERGIES(cm^-1) + WEIGHT + J"


def _data(text: str):
    return read_string(text, "x.dat")


# ------------------------------------------------------------------- reader
@pytest.mark.parametrize(
    ("nlev", "level_type", "reference"),
    [
        ("3 ! from CDMS 2005", "", "from CDMS 2005"),
        ("3 - from Smith et al. 1995", "", "from Smith et al. 1995"),
        ("3 - ROTATION - Ref: Jones 2001", "ROTATION", "Jones 2001"),  # EMAA
        ("3 - ROTATION", "ROTATION", ""),  # not a reference: the type, as before
        ("3", "", ""),
    ],
)
def test_nlev_line(nlev, level_type, reference):
    d = _data(make_lamda(nlev=nlev))
    assert (d.level_type, d.level_reference) == (level_type, reference)


def test_nlin_line():
    d = _data(make_lamda(nlin="2 ! Freq: Kelly & Lacy 1995 ApJ 454, L161; Eins: Czyzak & Krueger 1963"))
    assert d.line_reference == "Freq: Kelly & Lacy 1995 ApJ 454, L161; Eins: Czyzak & Krueger 1963"
    assert _data(make_lamda(nlin="2")).line_reference == ""


@pytest.mark.parametrize(
    ("old", "new", "level_reference", "line_reference"),
    [
        # a label before the count
        ("!NUMBER OF ENERGY LEVELS", "!NUMBER OF ENERGY LEVELS (source HITRAN 1996)", "source HITRAN 1996", ""),
        ("!NUMBER OF RADIATIVE TRANSITIONS", "!NUMBER OF RADIATIVE TRANSITIONS  (source HITRAN 1996)", "",
         "source HITRAN 1996"),
        # a column header after the count: after a second "!", or in parentheses
        (_LINES_HEADER, _LINES_HEADER + "  ! A-values: Smith et al. 2001", "", "A-values: Smith et al. 2001"),
        (_LINES_HEADER, _LINES_HEADER + "  (Brown et al. 1994 ApJ 431, L147 - first two", "",
         "Brown et al. 1994 ApJ 431, L147 - first two"),
        (_LEVELS_HEADER, _LEVELS_HEADER + " + configuration (Smith 1999)", "Smith 1999", ""),
        # the units of the header are no reference
        (_LEVELS_HEADER, _LEVELS_HEADER + " + configuration", "", ""),
    ],
)  # fmt: skip
def test_comment_lines_around_the_counts(old, new, level_reference, line_reference):
    d = _data(make_lamda(nlev="3").replace(old, new))
    assert (d.level_reference, d.line_reference) == (level_reference, line_reference)


def test_count_and_comment_lines_joined():
    text = make_lamda(nlev="3 ! Jones 2001").replace(
        "!NUMBER OF ENERGY LEVELS", "!NUMBER OF ENERGY LEVELS (Smith 1999)"
    )
    assert _data(text).level_reference == "Smith 1999; Jones 2001"


def test_writer_keeps_the_line_reference(tmp_path):
    d = _data(make_lamda(nlin="2 ! Kelly & Lacy 1995"))
    write(d, tmp_path / "out.dat")
    again = read(tmp_path / "out.dat")
    assert again.line_reference == "Kelly & Lacy 1995" and again.n_lines == 2


# ------------------------------------------------------------------- papers and F03
def test_lines_papers():
    d = _data(make_lamda(nlin="2 ! Kelly & Lacy 1995; Czyzak & Krueger 1963"))
    papers = [(p.reference.role, p.segment, p.has_id) for p in reference_papers(d) if p.reference.role == "lines"]
    assert papers == [("lines", "Kelly & Lacy 1995", False), ("lines", "Czyzak & Krueger 1963", False)]


def test_f03_for_the_lines_only_if_given(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(nlin="2 ! Kelly & Lacy 1995"))
    issues = verify(path, select=["F"], catalogue=False)
    assert [(i.code, i.line) for i in issues] == [("F03", 12)]  # the NLIN line
    assert "radiative transitions" in issues[0].message and "'Kelly & Lacy 1995'" in issues[0].message
    path.write_text(make_lamda())  # no reference for the lines: no issue
    assert verify(path, select=["F"], catalogue=False) == []


def test_no_f03_for_citations_only_in_other_comments(tmp_path):
    """A JPL note or a citation in the notes: not checked (no F03 without a text)."""
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(nlev="3", after="!NOTES:\n!Energy levels and A coefficients taken from JPL\n"))
    assert verify(path, select=["F"], catalogue=False) == []
    path.write_text(make_lamda(nlev="3", after="!Frequencies measured by Smith et al. 1991\n"))
    assert verify(path, select=["F"], catalogue=False) == []


# ------------------------------------------------------------------- fix
def test_fix_ref_lines(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(nlin="2 ! Kelly & Lacy 1995"))
    text, log = pylamda.patch(path, refs=["lines=1995ApJ...454L.161K"], refs_only=True)
    assert "\n2 ! Kelly & Lacy 1995 https://scixplorer.org/abs/1995ApJ...454L.161K\n" in text
    assert log[0].message.startswith("radiative transitions: ")
    path.write_text(text)
    assert read(path).line_reference.startswith("Kelly & Lacy 1995 https://")
    assert verify(path, select=["F"], catalogue=False) == []
    # an NLIN line without a reference gets "- Ref:"
    path.write_text(make_lamda())
    text, _ = pylamda.patch(path, refs=["lines=1995ApJ...454L.161K"], refs_only=True)
    assert "\n2 - Ref: https://scixplorer.org/abs/1995ApJ...454L.161K\n" in text


def test_fix_ref_levels_keeps_a_reference_without_ref(tmp_path):
    """'41 ! from Smith et al. 1995': the link is appended, the text stays the reference."""
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(nlev="3 ! from Smith et al. 1995"))
    text, _ = pylamda.patch(path, refs=["levels=1995A&A...304L...5S"], refs_only=True)
    assert "\n3 ! from Smith et al. 1995 https://scixplorer.org/abs/1995A%26A...304L...5S\n" in text
    path.write_text(text)
    assert read(path).level_reference == "from Smith et al. 1995 https://scixplorer.org/abs/1995A%26A...304L...5S"


# ------------------------------------------------------------------- search
def test_search_groups_for_the_lines(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(nlin="2 ! Kelly & Lacy 1995"))
    groups, _ = collect([str(path)], "user")
    assert [(g.segment, [u.role for u in g.uses]) for g in groups] == [("Kelly & Lacy 1995", ["lines"])]
