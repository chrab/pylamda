"""The reference catalogue at run time: lookup, bib and check."""

from __future__ import annotations

import importlib

import pytest
from helpers import LAMDA, make_lamda

import pylamda
from pylamda import bibtex, verify
from pylamda.catalogue import Catalogue, load_catalogue, normalise, split_segments
from pylamda.cli import main

ROWS = [
    {"database": "lamda", "molecule": "CO", "file": "co.dat", "role": "collisions", "partner": "p-H2",
     "text": "from yang et al 2010", "key": "Yang2010", "status": "found"},
    {"database": "prodimo", "molecule": "HCN", "file": "hcn.dat", "role": "collisions", "partner": "He",
     "text": "green 1974", "key": "Green1974", "status": "found"},
    {"database": "prodimo", "molecule": "SiO", "file": "sio.dat", "role": "collisions", "partner": "He",
     "text": "green 1974", "key": "Green1974b", "status": "found"},
    {"database": "prodimo", "molecule": "CO", "file": "co.dat", "role": "collisions", "partner": "e",
     "text": "private communication 2001", "key": None, "status": "not in SciX"},
    {"database": "prodimo", "molecule": "H", "file": "h.dat", "role": "lines", "partner": None,
     "text": "chianti 11 0 2 filename h_1 wgfa 2011", "key": None, "status": "skip"},
]  # fmt: skip
ENTRIES = {
    "Yang2010": {"bibcode": "2010ApJ...718.1062Y", "doi": "10.1088/0004-637X/718/2/1062", "reviewed": True},
    "Green1974": {"bibcode": "1974ApJ...191..653G", "doi": None, "reviewed": True},
    "Green1974b": {"bibcode": "1974ApJ...999....1G", "doi": None, "reviewed": True},
}


@pytest.fixture
def cat():
    return Catalogue(ENTRIES, ROWS, {"Yang2010": "@ARTICLE{Yang2010,\n  author = {{Yang}, B.},\n  year = 2010,\n}"})


def test_normalise_and_split():
    assert normalise("from Yang et al. (2010).") == "from yang et al 2010"
    assert split_segments("from Flower (2001) & Wernli et al. (2006)") == ["from Flower (2001)", "Wernli et al. (2006)"]


def test_find(cat):
    hit = cat.find("from Yang et al. (2010)", molecule="CO", file="co.dat", role="collisions", partner="p-H2")
    assert (hit.key, hit.bibcode, hit.match) == ("Yang2010", "2010ApJ...718.1062Y", "place")
    assert cat.find("from Yang et al (2010).", molecule="CO", file="other.dat").match == "molecule"
    assert cat.find("from Yang et al 2010", molecule="HCO+").match == "text"  # unique in the catalogue
    assert cat.find("Green 1974", molecule="HCN").key == "Green1974"  # by molecule
    assert cat.find("Green 1974", molecule="CS") is None  # two papers with this text: no guess
    hit = cat.find("private communication 2001", molecule="CO", file="co.dat", role="collisions", partner="e")
    assert hit.key is None and hit.match == "place"  # reviewed, not in SciX
    assert cat.find("private communication 2001", molecule="H2O") is None
    assert cat.find("unknown text", molecule="CO") is None


def test_find_skip(cat):
    """A text reviewed as "not a reference": a hit with status "skip", not by the text alone."""
    hit = cat.find("CHIANTI 11.0.2: filename: h_1.wgfa 2011", molecule="H", file="h.dat", role="lines")
    assert (hit.key, hit.status, hit.match) == (None, "skip", "place")
    assert cat.find("CHIANTI 11.0.2: filename: h_1.wgfa 2011", molecule="H").status == "skip"  # same molecule
    assert cat.find("CHIANTI 11.0.2: filename: h_1.wgfa 2011", molecule="He") is None
    assert cat.find("private communication 2001", molecule="CO").status == "not in SciX"
    assert cat.find("from Yang et al. (2010)", molecule="CO").status == "found"


def test_skip_is_no_f03_and_no_free_text(tmp_path, monkeypatch):
    """F03 and bib leave out a text reviewed as "not a reference"; "not in SciX" stays free text."""
    cat = Catalogue(ENTRIES, ROWS, {})
    for module in ("pylamda.verify", "pylamda.bib"):
        monkeypatch.setattr(importlib.import_module(module), "load_catalogue", lambda: cat)
    path = tmp_path / "h.dat"
    path.write_text(make_lamda(molecule="H", nlin="2 ! CHIANTI 11.0.2: filename: h_1.wgfa 2011"))
    assert verify(path, select=["F03"]) == []
    assert not bibtex([path], database_refs=False).free_text
    path.write_text(make_lamda(molecule="CO", nlin="2 ! private communication 2001"))
    assert [i.code for i in verify(path, select=["F03"])] == ["F03"]


def test_split_keeps_author_lists():
    """A comma in an author list "Surname, X.Y., Surname, X.Y., ..." is no cut."""
    text = (
        "CHIANTI 2011: oscillator strengths: Wiese, W.L., Smith, M.W., Glennon, B.M., 1966, NSRDS-NBS-4; "
        "collision strengths: Anderson,H., Ballance,C.P., Badnell,N.R., 2000, J. Phys. B, 33, 1255"
    )
    assert split_segments(text) == [
        "CHIANTI 2011: oscillator strengths:",
        "Wiese, W.L., Smith, M.W., Glennon, B.M., 1966, NSRDS-NBS-4",
        "collision strengths: Anderson,H., Ballance,C.P., Badnell,N.R., 2000, J. Phys. B, 33, 1255",
    ]
    # as before: other lists of names
    assert split_segments("Abrahamsson, Krems, Dalgarno (2007, ApJ, 654, 1171) + Storzer Hollenbach 2000") == [
        "Abrahamsson, Krems, Dalgarno (2007, ApJ, 654, 1171)",
        "Storzer Hollenbach 2000",
    ]


@pytest.mark.parametrize(
    ("text", "author", "year"),
    [
        # a month before a year is a date, not an author; the citation year is the other one
        ("rotation spectrum from CDMS, version April 2010 (Müller 2010, A&A 514, L6)", "Müller", 2010),
        ("spectroscopy from CDMS of 6 Oct. 2005, Smith et al. 2003", "Smith", 2003),
        ("CDMS version of Sept 12, 2009; Jones (2001)", "Jones", 2001),
        # a month followed by something else can be a surname
        ("May & Smith 2003", "May", 2003),
        # a date is the year when the text has no other one
        ("CDMS version April 2010", None, 2010),
        # surnames with letters outside ASCII
        ("CDMS entry 013503, Müller (2010, A&A 514, L6)", "Müller", 2010),
        ("Øvergaard et al. 2001", "Øvergaard", 2001),
        ("Gómez-Pérez & Smith 2003", "Gómez-Pérez", 2003),
        ("Šimečková, M., Jacquemart, D., 2006, JQSRT", "Šimečková", 2006),
    ],
)
def test_parse_dates_and_accented_names(text, author, year):
    from pylamda.catalogue import parse

    info = parse(text)
    assert (info["first_author"], info["year"]) == (author, year)


def test_parse_month_text_keeps_journal_volume_page():
    from pylamda.catalogue import parse

    info = parse("rotation spectrum from CDMS, version April 2010 (Müller 2010, A&A 514, L6)")
    assert (info["bibstem"], info["volume"], info["page"]) == ("A&A", "514", "L6")


def test_split_at_accented_names():
    """A comma before a surname with an accent splits as before a plain one."""
    assert split_segments("Smith 2001, Müller 2005") == ["Smith 2001", "Müller 2005"]
    assert split_segments("Smith 2001, Øvergaard 2005") == ["Smith 2001", "Øvergaard 2005"]


@pytest.mark.parametrize(
    ("text", "covered"),
    [
        # the CH+ level reference: the bibcode names Müller 2010 (year 2010, initial M)
        ("v=0 J<=13: rotation spectrum from CDMS, version April 2010 (entry 013503, Müller 2010, A&A 514, L6); "
         "other levels: Pearce, Yurchenko & Tennyson (2024, MNRAS 527, 10726) "
         "https://scixplorer.org/abs/2010A%26A...514L...6M",
         [True, False]),
        ("CDMS entry 013503, Müller (2010, A&A 514, L6); Pearce et al. (2024) "
         "https://scixplorer.org/abs/2010A%26A...514L...6M",
         [True, False]),
        ("Øvergaard et al. 2001; Smith 2003 https://scixplorer.org/abs/2001ApJ...500..100O", [True, False]),
    ],
)  # fmt: skip
def test_appended_bibcode_names_accented_or_dated_paper(text, covered):
    from pylamda.catalogue import reference_segments

    assert [has_id for _, has_id in reference_segments(text)] == covered


def test_initial_of_letters_without_decomposition():
    from pylamda.catalogue import _initial

    assert [_initial(n) for n in ("Müller", "Øvergaard", "Łukasz", "Æbelø", "Šimečková")] == list("MOLAS")


def test_shipped_catalogue():
    cat = load_catalogue()
    assert len(cat.entries) >= 70 and len(cat.rows) >= 150
    assert set(cat.bibtex) == set(cat.entries)
    assert all(r["key"] is None or r["key"] in cat.entries for r in cat.rows)
    hit = cat.find("Launay & Roueff 1977", molecule="C", file="catom.dat", role="collisions", partner="H")
    assert hit.bibcode == "1977A&A....56..289L"  # neutral C: the A&A paper, not the C+ one


def test_bib_uses_the_catalogue():
    result = bibtex([LAMDA / "catom.dat"], database_refs=False)
    assert result.free_text == []
    assert {e.source for e in result.entries} == {"catalogue"}
    keys = [e.key for e in result.entries]
    assert keys[0] == "Launay1977" and "Schroder1991" in keys
    assert (
        "% C: collision rates with H (pylamda reference catalogue)\n% file: catom.dat\n@ARTICLE{Launay1977,"
        in result.text()
    )
    assert all(not w.startswith("catom.dat") for w in result.warnings)


def test_bib_partly_known(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(
        make_lamda(molecule="CO", nlev="3", partner="2 CO + p-H2 ! from Yang et al. (2010) & Nobody (1999)")
    )
    result = bibtex([path], database_refs=False)
    assert [e.key for e in result.entries] == ["Yang2010"]
    assert [r.text for r in result.free_text] == ["Nobody (1999)"]  # only the unknown part stays


def test_bib_text_only_match_warns(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="X", nlev="3", partner="2 X + p-H2 ! Launay & Roueff 1977"))
    result = bibtex([path], database_refs=False)
    # the text is in the catalogue only for C: found by its text alone, with a warning
    assert [e.key for e in result.entries] == ["Launay1977"] and result.free_text == []
    assert "found in the reference catalogue by its text only (Launay1977" in result.warnings[0]


def test_check_f03_uses_the_catalogue():
    def partner_f03(**kw):
        return [i for i in verify(LAMDA / "catom.dat", select=["F03"], **kw) if i.message.startswith("partner ")]

    assert partner_f03() == []  # all six partner references are in the catalogue
    assert len(partner_f03(catalogue=False)) == 6


def test_cli_no_catalogue(capsys):
    assert main(["check", "--select", "F03", str(LAMDA / "catom.dat")]) == 0
    assert ": partner " not in capsys.readouterr().out
    main(["check", "--select", "F03", "--no-catalogue", str(LAMDA / "catom.dat")])
    assert 'F03 info: partner "C + H" (ID 5 = H)' in capsys.readouterr().out
    assert main(["bib", str(LAMDA / "catom.dat"), "--no-database-refs"]) == 0
    captured = capsys.readouterr()
    assert "@ARTICLE{Launay1977," in captured.out and "(5 catalogue)" in captured.err  # p-H2 and o-H2 share one paper
    assert pylamda.bibtex is bibtex


# ------------------------------------------------------------------- identifiers from the catalogue
def test_bib_uses_catalogue_for_known_identifiers(tmp_path):
    """A bibcode or DOI the catalogue knows gets its reviewed BibTeX, offline."""
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="CO", nlev="3", partner="2 CO + p-H2 ! doi:10.1088/0004-637X/718/2/1062"))
    result = bibtex([path], database_refs=False)
    assert [(e.key, e.source) for e in result.entries] == [("Yang2010", "catalogue")]
    assert bibtex([path], database_refs=False, catalogue=False).entries[0].source == "unresolved"


def test_links_with_ampersand():
    from pylamda.references import find_bibcodes

    assert find_bibcodes("x https://scixplorer.org/abs/1977A&A....56..289L y") == ["1977A&A....56..289L"]
    assert find_bibcodes("https://scixplorer.org/abs/1977A%26A....56..289L") == ["1977A&A....56..289L"]


def test_links_followed_by_punctuation():
    from pylamda.references import find_bibcodes

    text = (
        "3P: Johnson et al. (1987) J. Phys. B 20, 2553 https://scixplorer.org/abs/1987JPhB...20.2553J; "
        "1D, 1S: Pequignot & Aldrovandi (1976) A&A 50, 141 https://scixplorer.org/abs/1976A%26A....50..141P, other"
    )
    assert find_bibcodes(text) == ["1987JPhB...20.2553J", "1976A&A....50..141P"]
    assert find_bibcodes("(https://scixplorer.org/abs/2010ApJ...718.1062Y)") == ["2010ApJ...718.1062Y"]
    assert find_bibcodes("see https://scixplorer.org/abs/2010ApJ...718.1062Y.") == ["2010ApJ...718.1062Y"]
    assert find_bibcodes("https://scixplorer.org/abs/2011piim.book.....D.") == ["2011piim.book.....D"]


# ------------------------------------------------------------------- fix --add-refs
def test_fix_add_refs_from_the_catalogue(tmp_path):
    text, log = pylamda.patch(LAMDA / "catom.dat", add_refs=True)
    assert [r.code for r in log] == ["F03"] * 6
    assert "\n5 C + H  ! Launay & Roueff 1977 https://scixplorer.org/abs/1977A%26A....56..289L\n" in text
    assert log[0].message.endswith("added (reference catalogue)")
    fixed = tmp_path / "catom.dat"
    fixed.write_text(text)
    issues = verify(fixed, select=["F"], catalogue=False)
    assert [i.message for i in issues if i.message.startswith("partner ")] == []  # the links are identifiers now
    assert [i.code for i in issues] == []  # the levels: cited only in the notes, which F03 does not check
    assert pylamda.patch(fixed, add_refs=True)[1] == []  # a second run adds nothing
    assert {e.source for e in bibtex([fixed], database_refs=False).entries} == {"catalogue"}


def test_fix_add_refs_only_place_or_molecule(tmp_path):
    """A text found only by its text (another molecule) is not written into a file."""
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="X", nlev="3", partner="2 X + p-H2 ! Launay & Roueff 1977"))
    assert pylamda.patch(path, add_refs=True)[1] == []


def test_fix_add_refs_inserts_after_the_reviewed_paper(tmp_path):
    """The review file names the paper: the link goes after it, also with another year (a preprint)."""
    from pylamda.refsearch import Group, Use, save

    ref = "rates computed in 1999 by the Paris group; Smith et al. (2001)"
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="X", nlev="3", partner=f"2 X + p-H2 ! {ref}"))
    use = Use("user/x.dat/collisions/p-H2#1", "user", "x.dat", "collisions", "p-H2", None, ref)
    review = tmp_path / "review.json"
    paris = "rates computed in 1999 by the Paris group"
    save([Group(f"X|{normalise(paris)}", "X", paris, normalise(paris), [use], decision="2000ApJ...500..100X")], review)
    text, log = pylamda.patch(path, add_refs=review)
    link = "https://scixplorer.org/abs/2000ApJ...500..100X"
    assert f"! rates computed in 1999 by the Paris group {link}; Smith et al. (2001)\n" in text
    assert [r.warning for r in log] == [""]


def test_fix_add_refs_from_a_review_file(tmp_path):
    from pylamda.refsearch import Group, Use, save

    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="X", nlev="3", partner="2 X + p-H2 ! Smith 1999 & Jones 2001"))
    use = Use("user/x.dat/collisions/p-H2#1", "user", "x.dat", "collisions", "p-H2", None, "Smith 1999 & Jones 2001")
    use2 = Use("user/x.dat/collisions/p-H2#2", "user", "x.dat", "collisions", "p-H2", None, "Smith 1999 & Jones 2001")
    review = tmp_path / "review.json"
    save(
        [
            Group("X|smith 1999", "X", "Smith 1999", "smith 1999", [use], decision="1999ApJ...500..100S"),
            Group("X|jones 2001", "X", "Jones 2001", "jones 2001", [use2], proposal="2001ApJ...600..200J"),
        ],
        review,
    )
    text, log = pylamda.patch(path, add_refs=review)
    assert [r.message for r in log] == [
        "collision block 1 (p-H2): https://scixplorer.org/abs/1999ApJ...500..100S added (review file)"
    ]  # Jones 2001 has only a proposal, no decision: not added
    data, log2 = pylamda.fix(path, add_refs=review)
    assert data.collisions[0].reference.endswith("https://scixplorer.org/abs/1999ApJ...500..100S")
    # the same from the command line, with the option before FILE
    out = tmp_path / "out.dat"
    assert main(["fix", "--add-refs-from", str(review), "-o", str(out), str(path)]) == 0
    assert pylamda.read(out).collisions[0].reference.endswith("https://scixplorer.org/abs/1999ApJ...500..100S")


def test_cli_add_refs_before_the_file(tmp_path, capsys):
    """--add-refs takes no value: a FILE after it is the file to fix (not a review file)."""
    out = tmp_path / "catom.dat"
    assert main(["fix", "--trust", "name", "--add-refs", str(LAMDA / "catom.dat"), "-o", str(out)]) == 0
    assert "scixplorer.org/abs/1977A%26A....56..289L" in out.read_text()
    capsys.readouterr()
    with pytest.raises(SystemExit):  # only one of the two
        main(["fix", "--add-refs", "--add-refs-from", "r.json", str(LAMDA / "catom.dat"), "--dry-run"])
    assert "not allowed with argument" in capsys.readouterr().err


# ------------------------------------------------------------------- --search
YANG_DOC = {
    "bibcode": "2010ApJ...718.1062Y",
    "title": ["Rotational Quenching of CO due to H<SUB>2</SUB> Collisions"],
    "author": ["Yang, Benhui"],
    "year": "2010",
    "volume": "718",
    "page": ["1062"],
    "doctype": "article",
}
SMITH_DOC = {
    "bibcode": "1999ApJ...500..100S",
    "title": ["Excitation of CO by H2"],
    "author": ["Smith, A."],
    "year": "1999",
    "volume": "500",
    "page": ["100"],
    "doctype": "article",
}


class SearchClient:
    has_token = True

    def __init__(self):
        self.queries = []

    def scix_search(self, query, fields):
        self.queries.append(query)
        if 'author:"^Smith"' in query:
            return [SMITH_DOC]
        if 'author:"^Yang"' in query:
            return [YANG_DOC]
        return []


def test_search_references(tmp_path):
    from pylamda.refsearch import load, merge_review, search_references

    path = tmp_path / "co.dat"
    path.write_text(make_lamda(molecule="CO", nlev="3", partner="2 CO + p-H2 ! from Yang et al. (2010) & Smith 1999"))
    client = SearchClient()
    groups = search_references([path], client=client, hints=False, catalogue=load_catalogue())
    assert [g.segment for g in groups] == ["Smith 1999"]  # Yang 2010 is in the catalogue
    assert groups[0].candidates[0]["bibcode"] == "1999ApJ...500..100S" and groups[0].proposal
    assert all('"^Yang"' not in q for q in client.queries)
    review = tmp_path / "review.json"
    merge_review(groups, review)
    first = load(review)
    first[0].decision = "ok"
    from pylamda.refsearch import save

    save(first, review)
    again = search_references([path], client=SearchClient(), hints=False, catalogue=load_catalogue())
    merged = merge_review(again, review)
    assert len(merged) == 1 and merged[0].decision == "ok"  # the decision is kept


def test_search_references_progress(tmp_path):
    from pylamda.refsearch import search_references

    path = tmp_path / "co.dat"
    path.write_text(make_lamda(molecule="CO", nlev="3", partner="2 CO + p-H2 ! from Smith 1999 & Jones 2001"))
    messages = []
    search_references([path], client=SearchClient(), hints=False, catalogue=load_catalogue(), progress=messages.append)
    assert messages == [
        "2 cited papers in 1 files are not in the catalogue",
        "SciX search 1/2: CO: from Smith 1999",
        "SciX search 2/2: CO: Jones 2001",
    ]


def test_progress_in_a_terminal(monkeypatch):
    import io

    from pylamda import cli

    class Tty(io.StringIO):
        def isatty(self):
            return True

    stream = Tty()
    monkeypatch.setattr(cli.sys, "stderr", stream)
    progress = cli._Progress("x: ")
    progress("a long message")
    progress("short")
    progress.clear()
    # each message overwrites the last one (padded to its length); clear() blanks the line
    assert stream.getvalue() == "\rx: a long message" + "\rx: short".ljust(18) + "\r" + " " * 8 + "\r"


def test_bib_search_command(tmp_path, monkeypatch, capsys):
    import pylamda.bib as bib
    from pylamda import refsearch

    path = tmp_path / "co.dat"
    path.write_text(make_lamda(molecule="CO", nlev="3", partner="2 CO + p-H2 ! from Yang et al. (2010) & Smith 1999"))
    review = tmp_path / "review.json"
    monkeypatch.setenv("SCIX_API_TOKEN", "test")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(bib, "HttpClient", lambda token: SearchClient())
    monkeypatch.setattr(refsearch, "_get", lambda url, cache: None)
    assert main(["bib", str(path), "--no-database-refs", "--search", "--review", str(review)]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""  # only the review file: no BibTeX
    assert "entries" not in captured.err and "without DOI" not in captured.err
    assert "--search: 1 free-text citations searched" in captured.err
    assert "pylamda bib: --search: SciX search 1/1: CO: Smith 1999\n" in captured.err  # progress, one line each
    assert "-> best candidate 1999ApJ...500..100S" in captured.err
    assert "  1 best candidate, 0 unclear" in captured.err
    assert refsearch.load(review)[0].segment == "Smith 1999"
    out = tmp_path / "refs.bib"
    assert main(["bib", str(path), "--search", "--review", str(review), "-o", str(out), "--online"]) == 2
    assert "leave out -o, --online" in capsys.readouterr().err and not out.exists()
    monkeypatch.delenv("SCIX_API_TOKEN")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert main(["bib", str(path), "--search", "--review", str(review)]) == 1  # no token


def test_fix_add_refs_line_2(tmp_path):
    """A level reference on line 2 (NLEV line without one): found by the search, link on the NLEV line."""
    from pylamda.refsearch import Group, Use, collect, save

    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="X v=0 from constants of Smith et al. 1995", nlev="3"))
    issues = verify(path, select=["F"], catalogue=False)
    assert [i.code for i in issues] == ["F03"] and "levels" in issues[0].message
    groups, _ = collect([path], "user")
    assert [(u.role, u.text) for g in groups for u in g.uses if u.role == "levels"] == [
        ("levels", "v=0 from constants of Smith et al. 1995")
    ]
    g = next(g for g in groups if g.uses[0].role == "levels")
    review = tmp_path / "review.json"
    use = Use(g.uses[0].id, "user", "x.dat", "levels", None, None, g.uses[0].text)
    save([Group(g.key, "X", g.segment, g.normalised, [use], decision="1995A&A...304L...5K")], review)
    text, log = pylamda.patch(path, add_refs=review, sort_levels=False, missing_columns=False)
    assert [r.message for r in log] == [
        "levels: https://scixplorer.org/abs/1995A%26A...304L...5K added to the reference (review file)"
    ]
    lines = text.splitlines()
    assert lines[1] == "X v=0 from constants of Smith et al. 1995"  # line 2 stays
    assert lines[5] == "3 - Ref: https://scixplorer.org/abs/1995A%26A...304L...5K"
    fixed = tmp_path / "fixed.dat"
    fixed.write_text(text)
    assert [i.code for i in verify(fixed, select=["F"], catalogue=False)] == []


# ------------------------------------------------------------------- one decision per paper
CATOM = (
    "3P: Johnson et al. (1987) J. Phys. B 20, 2553 https://scixplorer.org/abs/1987JPhB...20.2553J; "
    "1D, 1S: Pequignot & Aldrovandi (1976) A&A 50, 141 https://scixplorer.org/abs/1976A%26A....50..141P, other"
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Yang et al. (2010)", [("Yang et al. (2010)", False)]),
        ("Yang et al. (2010) https://scixplorer.org/abs/2010ApJ...718.1062Y", [("Yang et al. (2010)", True)]),
        # one paper: any identifier counts, also one with another year
        ("Yang et al. 2009, in prep. https://scixplorer.org/abs/2010ApJ...718.1062Y",
         [("Yang et al. 2009, in prep.", True)]),
        ("https://scixplorer.org/abs/2010ApJ...718.1062Y", []),
        # a homepage is not an identifier
        ("NIST https://physics.nist.gov/asd", [("NIST https://physics.nist.gov/asd", False)]),
        (CATOM, [("3P: Johnson et al. (1987) J. Phys. B 20, 2553", True),
                 ("1D, 1S: Pequignot & Aldrovandi (1976) A&A 50, 141, other", True)]),
        # links appended at the end count for the paper they name (year and initial)
        ("Draine (2011), Physics of the ISM, fit to Pelan & Berrington (1995), A&AS 110, 209 "
         "https://scixplorer.org/abs/2011piim.book.....D https://scixplorer.org/abs/1995A%26AS..110..209P",
         [("Draine (2011)", True), ("Physics of the ISM, fit to Pelan & Berrington (1995), A&AS 110, 209", True)]),
        ("Draine (2011), Physics of the ISM, fit to Pelan & Berrington (1995), A&AS 110, 209 "
         "https://scixplorer.org/abs/1995A%26AS..110..209P",
         [("Draine (2011)", False), ("Physics of the ISM, fit to Pelan & Berrington (1995), A&AS 110, 209", True)]),
        ("Yang et al. (2010); Smith (2001) https://scixplorer.org/abs/2010ApJ...718.1062Y",
         [("Yang et al. (2010)", True), ("Smith (2001)", False)]),
        # a DOI or arXiv ID counts for the paper before it
        ("Yang et al. (2010) doi: 10.1016/j.cplett.2010.05.023; Smith (2001)",
         [("Yang et al. (2010)", True), ("Smith (2001)", False)]),
        ("Yang et al. (2010); Smith (2001) arXiv:2004.11230", [("Yang et al. (2010)", False), ("Smith (2001)", True)]),
    ],
)  # fmt: skip
def test_reference_segments(text, expected):
    from pylamda.catalogue import reference_segments

    assert reference_segments(text) == expected


def test_reference_segments_other_identifiers():
    from pylamda.catalogue import reference_segments

    assert reference_segments("Smith et al. 2001", ["doi:10.1000/x"]) == [("Smith et al. 2001", True)]
    two = "Smith et al. 2001; Jones 2003"
    assert reference_segments(two, ["bibcode:2003ApJ...500..100J"]) == [
        ("Smith et al. 2001", False),
        ("Jones 2003", True),
    ]


def test_mixed_reference(tmp_path):
    """A partner text with one linked and one free-text paper: only the free one counts."""
    from pylamda.refsearch import Group, collect, save

    partner = "2 CO + p-H2 ! Yang et al. (2010) https://scixplorer.org/abs/2010ApJ...718.1062Y; Smith (2001)"
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="CO", partner=partner))
    issues = verify(path, select=["F"], catalogue=False)
    assert [i.code for i in issues] == ["F03"]
    assert issues[0].message.endswith("1 of 2 papers only as free text: 'Smith (2001)'")
    groups, _ = collect([path], "user")
    assert [g.segment for g in groups] == ["Smith (2001)"]
    use = groups[0].uses[0]
    assert use.id == "user/x.dat/collisions/p-H2#2"
    review = tmp_path / "review.json"
    save(
        [Group(groups[0].key, "CO", "Smith (2001)", groups[0].normalised, [use], decision="2001ApJ...500..100S")],
        review,
    )
    text, log = pylamda.patch(path, add_refs=review, sort_levels=False, missing_columns=False)
    assert [r.code for r in log] == ["F03"] and "2001ApJ...500..100S" in log[0].message
    fixed = tmp_path / "fixed.dat"
    fixed.write_text(text)
    assert verify(fixed, select=["F"], catalogue=False) == []


# ------------------------------------------------------------------- the file reference on line 1
BRUDERER = "you have to cite Bruderer et al. (2015, A&A 575, A94)"


def test_file_reference(tmp_path):
    """A reference on line 1 is for the whole file: read, checked, searched, linked on line 1, written."""
    from pylamda.refsearch import Group, collect, save

    path = tmp_path / "x.dat"
    path.write_text(make_lamda(molecule="HCN").replace("!MOLECULE", f"!MOLECULE - {BRUDERER}", 1))
    data = pylamda.read(path)
    assert data.file_reference == BRUDERER
    issues = verify(path, select=["F"], catalogue=False)
    assert [(i.code, i.line) for i in issues] == [("F03", 1)]
    assert issues[0].message == f"the file reference (line 1) only as free text: {BRUDERER!r}"
    groups, _ = collect([path], "user")
    assert [(g.segment, g.uses[0].role, g.uses[0].id) for g in groups] == [(BRUDERER, "file", "user/x.dat/file")]
    review = tmp_path / "review.json"
    g = groups[0]
    save([Group(g.key, "HCN", g.segment, g.normalised, g.uses, decision="2015A&A...575A..94B")], review)
    text, log = pylamda.patch(path, add_refs=review, sort_levels=False, missing_columns=False)
    assert [r.message for r in log] == [
        "file reference (line 1): https://scixplorer.org/abs/2015A%26A...575A..94B added (review file)"
    ]
    assert text.splitlines()[0] == f"!MOLECULE - {BRUDERER} https://scixplorer.org/abs/2015A%26A...575A..94B"
    fixed = tmp_path / "fixed.dat"
    fixed.write_text(text)
    assert verify(fixed, select=["F"], catalogue=False) == []
    # the normalised writer keeps line 1; --ref file=ID appends to it
    normalised = tmp_path / "normalised.dat"
    pylamda.write(pylamda.read(fixed), normalised)
    assert normalised.read_text().splitlines()[0] == text.splitlines()[0]
    text, _ = pylamda.patch(path, refs=["file=2015A&A...575A..94B"], sort_levels=False, missing_columns=False)
    assert text.splitlines()[0].endswith("https://scixplorer.org/abs/2015A%26A...575A..94B")


def test_file_reference_not_a_reference(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(make_lamda().replace("!MOLECULE", "!MOLECULE - rotation-inversion spectrum up to 300 cm-1", 1))
    data = pylamda.read(path)
    assert data.file_reference == "rotation-inversion spectrum up to 300 cm-1"
    assert verify(path, select=["F"], catalogue=False) == []


# ------------------------------------------------------------------- database notes
@pytest.mark.parametrize(
    ("segment", "note"),
    [
        ("CHIANTI 11.0.2: filename: ar_3.elvlc; Observed energies: Ver. 3.0.3 of the online NIST database", True),
        ("comment: fits to 0.28 %.; produced as part of the Arcetri/Cambridge/NRL 'CHIANTI' atomic data base "
         "collaboration; Peter Young   -   3-Jun-2006", True),
        ("The maximum energy was 6 Ry; Produced for the CHIANTI database v.8 by Giulio Del Zanna,  2013 Jun 23", True),
        ("comment: the NIST energy ...; produced as part of the ... 'CHIANTI' ... collaboration; E. Landi - Sept 2003",
         True),
        ("spectroscopy from CDMS", True),
        ("Ref: JPL", True),
        ('observed energy levels: Fuhr, J.R., et al., 1999, "NIST Atomic Spectra Database" ver. 2.0', True),
        ("Kramida, A., et al. (2012). NIST Atomic Spectra Database (ver. 5.0)", False),
        ("March 1999. NIST Physical Reference Data", True),
        ("Smith 1999, NIST Physical Reference Data", False),
        ("K. Dere  -  minimum branching ratio =   1.00e-05  :  2017 December 06", True),
        ("File processed with wgfa_tidy by pryoung on  6-Mar-2019", True),
        ("comment: The A-values from Daw et al. are experimentally determined and have; accuracies of +/- 9% "
         "(2-5); produced as part of the Arcetri/Cambridge/NRL 'CHIANTI' atomic data base collaboration; "
         "E. Landi - Feb 2004", True),
        ("comment: from Daw et al. 2000; produced as part of the Arcetri/Cambridge/NRL 'CHIANTI' atomic data "
         "base collaboration; E. Landi - Feb 2004", False),
        ("! Lamda file create from ION_Ne+.dat, with ProDiMo itself", True),
        ("CHIANTI 11.0.2: rates: Foster V.J., Keenan F.P., Reid R.H.G., 1994, ADNDT 58, 227", False),
        ("CDMS (Müller et al. 2005)", False),
        ("pure-rot from JPL, vib-rot from HITRAN", False),  # pylamda has no HITRAN paper
        ("Ref: HITRAN", False),
        ("IRON Project using the collision strength at 1e4K of 2.9", False),  # no database: unchanged
    ],
)  # fmt: skip
def test_is_database_note(segment, note):
    from pylamda.catalogue import is_database_note

    assert is_database_note(segment) is note


def test_reference_segments_leave_out_notes():
    from pylamda.catalogue import reference_segments

    text = ("CHIANTI 11.0.2: filename: ar_3.splups; Upsilons: Galavis, M.E., Mendoza, C., Zeippen, C.J., 1995, "
            "A&AS, 111, 347; comment: fits; produced as part of the Arcetri/Cambridge/NRL 'CHIANTI' atomic data "
            "base collaboration; Peter Young - 5-Jun-2006")  # fmt: skip
    parts = reference_segments(text)
    assert len(parts) == 1 and "Galavis" in parts[0][0] and not parts[0][1]
    assert reference_segments("spectroscopy from JPL") == []


CHIANTI_NLEV = (
    "3 ! Energy levels: CHIANTI 11.0.2: filename: x_3.elvlc; observed energies: NIST database; produced as part "
    "of the Arcetri/Cambridge/NRL 'CHIANTI' atomic data base collaboration; Peter Young - 3-Jun-2006"
)
CHIANTI_PARTNER = (
    "2 X + e ! CHIANTI 11.0.2: rates: Foster V.J., Keenan F.P., Reid R.H.G., 1994, ADNDT 58, 227; comment: Fit "
    "valid for 5.5e3 to 2e5.; produced as part of the Arcetri/Cambridge/NRL 'CHIANTI' atomic data base "
    "collaboration; Peter Young 16-May-2001"
)


def test_one_rule_for_f03_bib_search_fix(tmp_path):
    """F03, bib, bib --search and fix see the same free-text papers (reference_papers)."""
    from pylamda.fix import _free_papers
    from pylamda.refsearch import collect

    path = tmp_path / "x.dat"
    path.write_text(make_lamda(nlev=CHIANTI_NLEV, partner=CHIANTI_PARTNER))
    data = pylamda.read(path)
    foster = "CHIANTI 11.0.2: rates: Foster V.J., Keenan F.P., Reid R.H.G., 1994, ADNDT 58, 227"
    # fix
    assert [(t, seg) for t, _, _, seg in _free_papers(data)] == [(0, foster)]
    # bib --search
    groups, _ = collect([data], "user")
    assert [g.segment for g in groups] == [foster]
    # bib: the free text, and the CHIANTI papers from the database
    result = bibtex([data], catalogue=False)
    assert [r.text for r in result.free_text] == [foster]
    assert {"Dere1997", "Dufresne2024"} <= {e.key for e in result.entries}
    # F03: the partner only (the level text is a CHIANTI note)
    f03 = [i for i in verify(path, select=["F"], catalogue=False) if i.code == "F03"]
    assert len(f03) == 1 and "Foster" in f03[0].message and "levels" not in f03[0].message


def test_bib_free_text_by_paper(tmp_path):
    """A text with a DOI for one paper: the other paper is still free text (as in F03)."""
    path = tmp_path / "x.dat"
    path.write_text(make_lamda(partner="2 X + p-H2 ! Yang 2010 doi:10.1088/0004-637X/718/2/1062; Smith 1999"))
    result = bibtex([pylamda.read(path)], catalogue=False)
    assert [r.text for r in result.free_text] == ["Smith 1999"]
