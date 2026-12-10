"""BibTeX export: identifiers, collection, offline entries, online resolution (fake and real)."""

from __future__ import annotations

import json
import os
import warnings

import pytest
from helpers import EMAA_CO, LAMDA, make_lamda

import pylamda
from pylamda import bibtex, collect_references, read
from pylamda.bib import (
    CDMS_KEYS,
    CDMS_REQUEST,
    CHIANTI_ACKNOWLEDGEMENT,
    CHIANTI_FIRST,
    CHIANTI_VERSIONS,
    JPL_KEYS,
    LAMDA_KEYS,
    LAMDA_REQUEST,
    NIST_ASD_KEYS,
    BibError,
    chianti_versions,
    database_entries,
    entry_field,
    entry_key,
    identifier_context,
    is_cdms,
    is_emaa,
    is_jpl,
    is_nist_asd,
    key_from_entry,
    key_from_text,
    scix_token,
    source_database,
    split_entries,
)
from pylamda.cli import main
from pylamda.reader import read_string
from pylamda.references import find_arxiv, find_bibcodes, find_dois, find_identifiers, level_reference_text

YANG_DOI = "10.1088/0004-637X/718/2/1062"
YANG_BIBCODE = "2010ApJ...718.1062Y"
YANG_ADS = f"""@ARTICLE{{{YANG_BIBCODE},
       author = {{{{Yang}}, Benhui and {{Stancil}}, P.~C. and {{Balakrishnan}}, N. and {{Forrey}}, R.~C.}},
        title = "{{Rotational Quenching of CO due to H$_{{2}}$ Collisions}}",
      journal = {{\\apj}},
         year = 2010,
       volume = {{718}},
        pages = {{1062-1069}},
          doi = {{{YANG_DOI}}},
       eprint = {{1004.3923}},
       adsurl = {{https://ui.adsabs.harvard.edu/abs/{YANG_BIBCODE}}},
      adsnote = {{Provided by the SAO/NASA Astrophysics Data System}}
}}"""
CROSSREF = (
    "@article{Dagdigian_2022, title={Collisional excitation}, volume={514}, DOI={10.1093/mnras/stac1430}, "
    "journal={MNRAS}, author={Dagdigian, Paul J}, year={2022}, pages={2214–2219} }"
)


def _make(**kw) -> str:
    """A LAMDA file whose level reference has no identifier (no BibTeX entry of its own)."""
    kw.setdefault("nlev", "3 - ROTATION - Ref: HITRAN")
    return make_lamda(**kw)


# ------------------------------------------------------------------- identifiers
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Dagdigian (2022) https://doi.org/10.1093/mnras/stac1430", ["doi:10.1093/mnras/stac1430"]),
        ("DOI:10.1063/1.555928", ["doi:10.1063/1.555928"]),
        ("doi: 10.1051/0004-6361:20041729.", ["doi:10.1051/0004-6361:20041729"]),
        ("(see 10.3390/atoms8020015)", ["doi:10.3390/atoms8020015"]),
        (f"Yang 2010 https://scixplorer.org/abs/{YANG_BIBCODE}", [f"bibcode:{YANG_BIBCODE}"]),
        ("https://ui.adsabs.harvard.edu/abs/2005A%26A...432..369S/abstract", ["bibcode:2005A&A...432..369S"]),
        (f"Yang 2010, {YANG_BIBCODE}", [f"bibcode:{YANG_BIBCODE}"]),
        ("arXiv:2004.11230v2 and arxiv.org/abs/astro-ph/0411110", ["arxiv:2004.11230", "arxiv:astro-ph/0411110"]),
        ("10.48550/arXiv.2004.11230", ["arxiv:2004.11230"]),  # the arXiv DOI is given as arXiv ID
        ("Lim et al 1999 MNRAS 306, 473", []),
    ],
)
def test_find_identifiers(text, expected):
    assert find_identifiers(text) == expected


def test_find_functions():
    assert find_dois("doi:10.1000/a and https://doi.org/10.1000/A") == ["10.1000/a"]  # DOIs are case-insensitive
    assert find_bibcodes(None) == [] and find_arxiv("") == []


# ------------------------------------------------------------------- collecting
def test_collect_references_emaa():
    d = read(EMAA_CO)
    refs = collect_references(d)
    assert [(r.role, r.partner) for r in refs][:7] == [
        ("dataset", None),
        ("levels", None),
        ("collisions", "p-H2"),
        ("collisions", "o-H2"),
        ("collisions", "p-H2"),
        ("collisions", "o-H2"),
        ("collisions", "H"),
    ]
    assert refs[0].identifiers == ["doi:10.17178/EMAA_CO_Rotation_3d0e1a5c"]
    assert refs[2].use == "collision rates with p-H2" and refs[2].identifiers == ["doi:10.1093/mnras/staa242"]
    assert refs[0].path == str(EMAA_CO) and is_emaa(d)
    assert not is_emaa(read(LAMDA / "catom.dat"))


def test_collect_references_comments(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(_make(after="! notes: rates also in https://doi.org/10.1000/notes\n").replace(
        "!LEVEL + ENERGIES", "! levels from Smith 2001, doi:10.1000/levels\n!LEVEL + ENERGIES"
    ))  # fmt: skip
    refs = collect_references(read(path))
    comments = [r for r in refs if r.role == "comments"]
    assert [r.identifiers for r in comments] == [["doi:10.1000/notes"], ["doi:10.1000/levels"]]
    assert comments[1].text == "levels from Smith 2001, doi:10.1000/levels" and comments[1].use == "named in a comment"


def test_collect_references_line_2(tmp_path):
    """Line 2 is part of the level reference if it looks like one, together with the NLEV line."""
    path = tmp_path / "x.dat"
    path.write_text(_make(molecule="X v=0 from constants of Smith et al. 1995", nlev="3"))
    levels = [r for r in collect_references(read(path)) if r.role == "levels"]
    assert [(r.text, r.identifiers) for r in levels] == [("v=0 from constants of Smith et al. 1995", [])]
    assert level_reference_text(read(path)) == ("v=0 from constants of Smith et al. 1995", "line 2")
    # line 2 with an identifier: the level reference, not also a comment
    path.write_text(_make(molecule="X from Smith et al. 1995, doi:10.1000/x", nlev="3"))
    refs = collect_references(read(path))
    assert [(r.role, r.identifiers) for r in refs if "10.1000/x" in r.text] == [("levels", ["doi:10.1000/x"])]
    # line 2 and the NLEV line both; line 2 that does not look like a reference is no reference
    path.write_text(_make(molecule="X from Smith et al. 1995", nlev="3 - Ref: Jones 2001"))
    assert level_reference_text(read(path)) == ("from Smith et al. 1995; Jones 2001", "line 2")
    path.write_text(_make(molecule="X v=0", nlev="3 - Ref: Jones 2001"))
    assert level_reference_text(read(path)) == ("Jones 2001", "nlev")
    path.write_text(_make(molecule="X v=0 ground state", nlev="3"))
    assert level_reference_text(read(path)) == ("", "")
    assert not [r for r in collect_references(read(path)) if r.role == "levels"]


# ------------------------------------------------------------------- BibTeX helpers
def test_bibtex_helpers():
    entries = split_entries(f"% comment\n{YANG_ADS}\n\n{CROSSREF}\n@comment{{x}}")
    assert [entry_key(e) for e in entries] == [YANG_BIBCODE, "Dagdigian_2022"]
    assert entry_field(entries[0], "doi") == YANG_DOI and entry_field(entries[0], "year") == "2010"
    assert entry_field(entries[0], "title") == "{Rotational Quenching of CO due to H$_{2}$ Collisions}"
    assert entry_field(entries[1], "author") == "Dagdigian, Paul J"
    assert key_from_entry(entries[0]) == "Yang2010" and key_from_entry(entries[1]) == "Dagdigian2022"
    assert key_from_entry("@misc{x, author = {{EMAA}}, year = {2023}}") == "EMAA2023"
    assert key_from_entry("@misc{x, title = {no author}}") is None
    assert key_from_text("Faure et al. MNRAS 493 776 (2020)") == "Faure2020"
    assert key_from_text("Launay & Roueff 1977") == "Launay1977"
    assert key_from_text("no year") is None


def test_identifier_context():
    """The key of each identifier is guessed from the text just before it."""
    text = "Flower 2001 doi:10.1000/a & Wernli et al. 2006 doi:10.1000/b; unknown doi:10.9999/c"
    assert key_from_text(identifier_context(text, "doi:10.1000/a")) == "Flower2001"
    assert key_from_text(identifier_context(text, "doi:10.1000/b")) == "Wernli2006"
    assert key_from_text(identifier_context(text, "doi:10.9999/c")) is None
    assert identifier_context("no id here", "doi:10.1000/x") == "no id here"


def test_database_entries():
    db = database_entries()
    assert {"Schoier2005", "vanderTak2020", "Faure2025", "EMAA"} <= set(db)
    assert set(CHIANTI_VERSIONS.values()) <= set(db) and CHIANTI_FIRST in db
    assert set(CDMS_KEYS) <= set(db)
    assert set(JPL_KEYS) <= set(db) and set(NIST_ASD_KEYS) <= set(db)
    assert len(db) == 4 + len(set(CHIANTI_VERSIONS.values())) + len(CDMS_KEYS) + len(JPL_KEYS) + len(NIST_ASD_KEYS)
    assert entry_field(db["Martin1999"], "url").startswith("https://www.nist.gov/publications/")
    assert entry_field(db["Dufresne2024"], "doi") == "10.3847/1538-4357/ad6765"
    assert entry_field(db["Schoier2005"], "doi") == "10.1051/0004-6361:20041729"
    assert entry_field(db["EMAA"], "doi") == "10.17178/EMAA"


@pytest.mark.parametrize(
    ("nlev", "expected"),
    [
        ("3 - Ref: Schoier 2005", None),
        ("3 - Ref: CHIANTI 11.0.2: filename ne_2.elvlc", ["11"]),
        ("3 - Ref: CHIANTI database v.8 by Giulio Del Zanna, 2013", ["8"]),
        ("3 - Ref: CHIANTI version 7.1", ["7.1"]),
        ("3 - Ref: CHIANTI v7", ["7"]),
        ("3 - Ref: produced for the 'CHIANTI' atomic data base collaboration", []),
        ("3 - Ref: CHIANTI (version not stated, file from 2011)", []),
    ],
)
def test_chianti_versions(tmp_path, nlev, expected):
    path = tmp_path / "x.dat"
    path.write_text(_make(nlev=nlev))
    assert chianti_versions(read(path)) == expected


def test_chianti_database_papers(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text(_make(nlev="3 - Ref: CHIANTI 11.0.2; data prepared for CHIANTI database v.8"))
    result = bibtex([path], catalogue=False)
    by_key = {e.key: e for e in result.entries}
    assert list(by_key)[:5] == ["Schoier2005", "vanderTak2020", "Dere1997", "Dufresne2024", "DelZanna2015"]
    assert by_key["Dufresne2024"].note == "CHIANTI database, version 11"
    assert result.chianti == ["11", "8"] and result.warnings == []
    text = result.text()
    assert f"% CHIANTI asks for this acknowledgement: {CHIANTI_ACKNOWLEDGEMENT}" in text
    assert "% CHIANTI asks to cite the first CHIANTI paper" in text
    # without a version: the first paper only, and a warning
    path.write_text(_make(nlev="3 - Ref: CHIANTI"))
    result = bibtex([path], catalogue=False)
    assert [e.key for e in result.entries if e.source == "database"] == ["Schoier2005", "vanderTak2020", "Dere1997"]
    assert "CHIANTI without a version" in result.warnings[0]
    assert all(e.source != "database" for e in bibtex([path], catalogue=False, database_refs=False).entries)


def test_cdms_database_papers(tmp_path):
    path = tmp_path / "x.dat"
    for nlev, cdms in [
        ("3 - Ref: CDMS (Oct. 2000)", True),
        ("3 - Ref: https://cdms.astro.uni-koeln.de/classic/entries/c028503.cat", True),
        ("3 - Ref: JPL", False),
    ]:
        path.write_text(_make(nlev=nlev))
        assert is_cdms(read(path)) is cdms
    path.write_text(_make(nlev="3 - Ref: CDMS"))
    result = bibtex([path], catalogue=False)
    database = [e.key for e in result.entries if e.source == "database"]
    assert database == ["Schoier2005", "vanderTak2020", "Muller2001", "Muller2005", "Endres2016"]
    assert result.cdms and f"% {CDMS_REQUEST}" in result.text()
    # a file that cites a CDMS paper itself: one entry, with the file's use
    path.write_text(_make(nlev="3 - Ref: CDMS, doi:10.1016/j.molstruc.2005.01.027"))
    result = bibtex([path], catalogue=False)
    muller = [e for e in result.entries if e.key == "Muller2005"]
    assert len(muller) == 1 and muller[0].note.startswith("CDMS database; X: levels")


def test_jpl_database_paper(tmp_path):
    path = tmp_path / "x.dat"
    for nlev, jpl in [
        ("3 - Ref: JPL catalogue (c028001)", True),
        ("3 - Ref: https://spec.jpl.nasa.gov/ftp/pub/catalog/c028001.cat", True),
        ("3 - Ref: CDMS", False),
    ]:
        path.write_text(_make(nlev=nlev))
        assert is_jpl(read(path)) is jpl
    path.write_text(_make(nlev="3 - Ref: JPL"))
    result = bibtex([path], catalogue=False)
    assert [e.key for e in result.entries if e.source == "database"] == ["Schoier2005", "vanderTak2020", "Pickett1998"]
    assert result.jpl and not result.cdms


@pytest.mark.parametrize(
    ("nlev", "nist"),
    [
        ('3 - Ref: CHIANTI 11.0.2: observed energy levels: Fuhr, J.R., et al., 1999, "NIST Atomic Spectra Database" '
         "ver. 2.0", True),
        ("3 - Ref: observed energy levels: Fuhr et al, 1999, NIST Atomic Spectra Database Version 2.0,", True),
        ("3 - Ref: Kramida et al. (2012). NIST Atomic Spectra Database (ver. 5.0)", False),  # another version
        ("3 - Ref: energies from NIST", False),
    ],
)  # fmt: skip
def test_nist_asd_database_paper(tmp_path, nlev, nist):
    path = tmp_path / "x.dat"
    path.write_text(_make(nlev=nlev))
    data = read(path)
    assert is_nist_asd(data) is nist
    result = bibtex([path], catalogue=False)
    assert result.nist_asd is nist
    assert ("Martin1999" in [e.key for e in result.entries if e.source == "database"]) is nist
    if nist:  # the citation of the database is no free-text reference of a paper
        assert not any("Fuhr" in r.text for r in result.free_text)


# ------------------------------------------------------------------- offline
def test_offline_export():
    result = bibtex([EMAA_CO, LAMDA / "catom.dat"], catalogue=False)
    keys = [e.key for e in result.entries]
    # database papers first; Faure2025 and EMAA because of the EMAA file
    assert keys[:4] == ["Schoier2005", "vanderTak2020", "Faure2025", "EMAA"]
    by_key = {e.key: e for e in result.entries}
    faure = by_key["Faure2020"]  # key guessed from the text "Faure et al. MNRAS 493 776 (2020)"
    assert faure.source == "unresolved" and faure.identifiers == ["doi:10.1093/mnras/staa242"]
    assert faure.note == "CO: collision rates with p-H2, collision rates with o-H2"
    assert faure.bibtex == (
        "@misc{Faure2020,\n  note = {CO: collision rates with p-H2, collision rates with o-H2},\n"
        "  doi = {10.1093/mnras/staa242},\n}"
    )
    assert [r.partner for r in result.free_text] == ["H", "e", "H+", "He", "p-H2", "o-H2"]  # catom: free text
    text = result.text()
    assert text.startswith("% References of 2 LAMDA files, by pylamda")
    assert "% EMAA asks for this acknowledgement: This research has made use" in text
    assert faure.files == [EMAA_CO.name]
    assert f"% CO: collision rates with p-H2, collision rates with o-H2\n% file: {EMAA_CO.name}\n@misc{{" in text
    assert all(e.files == [] for e in result.entries if e.source == "database")
    assert result.keys["doi:10.1093/mnras/staa242"] == "Faure2020" and result.warnings == []


def test_offline_options(tmp_path):
    assert [e.key for e in bibtex([LAMDA / "catom.dat"], catalogue=False).entries] == ["Schoier2005", "vanderTak2020"]
    assert bibtex([LAMDA / "catom.dat"], database_refs=False, catalogue=False).entries == []
    # bibcode and arXiv IDs give @misc entries with a SciX link / eprint
    path = tmp_path / "x.dat"
    path.write_text(_make(partner=f"2 X + p-H2 ! Yang 2010 https://scixplorer.org/abs/{YANG_BIBCODE} arXiv:1004.3923"))
    entries = {e.identifiers[0]: e.bibtex for e in bibtex([path], database_refs=False, catalogue=False).entries}
    assert (
        f"howpublished = {{\\url{{https://scixplorer.org/abs/{YANG_BIBCODE}}}}}" in entries[f"bibcode:{YANG_BIBCODE}"]
    )
    assert "eprint = {1004.3923}" in entries["arxiv:1004.3923"]


def test_database_doi_cited_by_a_file(tmp_path):
    """A file that cites a database paper gets no second entry; its use goes to the database entry."""
    path = tmp_path / "x.dat"
    path.write_text(_make(partner="2 X + p-H2 ! as in Schoier et al. 2005, doi:10.1051/0004-6361:20041729"))
    result = bibtex([path])
    assert [e.key for e in result.entries] == ["Schoier2005", "vanderTak2020"]
    assert result.entries[0].note == "LAMDA database; X: collision rates with p-H2"


def test_keys_unique_and_stable(tmp_path):
    a, b = tmp_path / "a.dat", tmp_path / "b.dat"
    a.write_text(_make(partner="2 X + p-H2 ! Yang et al. 2010, doi:10.1000/one"))
    b.write_text(_make(molecule="Y", partner="2 Y + p-H2 ! Yang et al. 2010, doi:10.1000/two"))
    first = bibtex([a, b], database_refs=False)
    assert [e.key for e in first.entries] == ["Yang2010", "Yang2010a"]
    # the keys of an earlier run are kept, also if the order changes
    again = bibtex([b, a], database_refs=False, keys=first.keys)
    assert {e.identifiers[0]: e.key for e in again.entries} == {
        "doi:10.1000/two": "Yang2010a",
        "doi:10.1000/one": "Yang2010",
    }


# ------------------------------------------------------------------- token
def test_scix_token(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("SCIX_API_TOKEN", raising=False)
    assert scix_token() is None
    path = tmp_path / "pylamda" / "scix_token"
    path.parent.mkdir()
    path.write_text("from-file\n")
    path.chmod(0o600)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert scix_token() == "from-file"
    path.chmod(0o644)
    with pytest.warns(UserWarning, match="can be read by other users"):
        assert scix_token() == "from-file"
    monkeypatch.setenv("SCIX_API_TOKEN", " from-env ")
    assert scix_token() == "from-env"
    assert scix_token("given") == "given"


# ------------------------------------------------------------------- online, with a fake client
class FakeClient:
    """SciX and doi.org without network: knows Yang (2010) and Dagdigian (2022)."""

    def __init__(self, has_token: bool = True):
        self.has_token = has_token
        self.calls: list[tuple] = []

    def scix_search(self, query: str, fields: str) -> list[dict]:
        assert self.has_token
        self.calls.append(("search", query))
        docs = []
        if YANG_DOI in query or "arXiv:1004.3923" in query:
            docs.append({"bibcode": YANG_BIBCODE, "doi": [YANG_DOI], "identifier": ["arXiv:1004.3923"]})
        return docs

    def scix_export(self, bibcodes: list[str]) -> str:
        assert self.has_token
        self.calls.append(("export", tuple(bibcodes)))
        return YANG_ADS if YANG_BIBCODE in bibcodes else ""

    def doi_bibtex(self, doi: str) -> str | None:
        self.calls.append(("doi.org", doi))
        return CROSSREF if doi == "10.1093/mnras/stac1430" else None


def _file(tmp_path, partner: str):
    path = tmp_path / "x.dat"
    path.write_text(_make(partner=partner))
    return path


def test_online_resolution(tmp_path):
    path = _file(
        tmp_path,
        f"2 X + p-H2 ! Yang 2010 doi:{YANG_DOI}, arXiv:1004.3923; Dagdigian 2022 doi:10.1093/mnras/stac1430; "
        "unknown doi:10.9999/none",
    )
    client = FakeClient()
    result = bibtex(
        [path], online=True, database_refs=False, cache=tmp_path / "cache.json", client=client, catalogue=False
    )
    by_key = {e.key: e for e in result.entries}
    assert set(by_key) == {"Yang2010", "Dagdigian2022", "doi_10.9999_none"}
    yang = by_key["Yang2010"]
    assert yang.source == "scix" and set(yang.identifiers) == {f"doi:{YANG_DOI}", "arxiv:1004.3923"}  # merged
    assert yang.bibtex.startswith("@ARTICLE{Yang2010,")
    assert f"adsurl = {{https://scixplorer.org/abs/{YANG_BIBCODE}}}" in yang.bibtex
    assert by_key["Dagdigian2022"].source == "doi.org" and by_key["Dagdigian2022"].bibtex.startswith(
        "@article{Dagdigian2022,"
    )
    unknown = [e for e in result.entries if e.identifiers == ["doi:10.9999/none"]][0]
    assert unknown.source == "unresolved" and unknown.bibtex.startswith("@misc{")
    assert result.warnings == ["doi:10.9999/none: not found in SciX or at doi.org"]
    assert sum(1 for c in client.calls if c[0] == "export") == 1  # one export request for all bibcodes
    # the cache: a second run needs no request; the token is never in it
    cache = json.loads((tmp_path / "cache.json").read_text())
    assert (
        cache["bibtex"][YANG_BIBCODE].startswith("@ARTICLE") and cache["doi_bibcode"][YANG_DOI.lower()] == YANG_BIBCODE
    )
    assert cache["doi_bibcode"]["10.1093/mnras/stac1430"] == ""  # not in SciX
    again = FakeClient()
    result2 = bibtex(
        [path], online=True, database_refs=False, cache=tmp_path / "cache.json", client=again, catalogue=False
    )
    assert [e.key for e in result2.entries] == [e.key for e in result.entries]
    assert [c[0] for c in again.calls] == ["doi.org"]  # only the DOI that nobody knows is asked again


def test_online_without_token(tmp_path):
    path = _file(tmp_path, f"2 X + p-H2 ! Dagdigian 2022 doi:10.1093/mnras/stac1430, {YANG_BIBCODE}")
    client = FakeClient(has_token=False)
    result = bibtex([path], online=True, database_refs=False, cache=False, client=client, catalogue=False)
    assert [e.source for e in result.entries] == ["doi.org", "unresolved"]
    assert result.warnings[0].startswith("1 bibcodes/arXiv IDs not resolved: SciX needs an API token")
    assert all(c[0] == "doi.org" for c in client.calls)


def test_online_error_is_raised(tmp_path):
    class Rejecting(FakeClient):
        def scix_search(self, query, fields):
            raise BibError("SciX rejected the API token (HTTP 401)")

    path = _file(tmp_path, f"2 X + p-H2 ! doi:{YANG_DOI}")
    with pytest.raises(BibError, match="HTTP 401"):
        bibtex([path], online=True, cache=False, client=Rejecting(), catalogue=False)


# ------------------------------------------------------------------- command line
def test_bib_command(tmp_path, capsys):
    out = tmp_path / "refs.bib"
    keys = tmp_path / "keys.json"
    assert main(["bib", str(EMAA_CO), "-o", str(out), "--keys", str(keys)]) == 0
    err = capsys.readouterr().err
    assert "entries to" in err and "unresolved" in err
    text = out.read_text()
    # an EMAA file (dataset DOI): the EMAA papers, not the LAMDA papers
    assert "@misc{Faure2020," in text and "Schoier2005" not in text
    assert json.loads(keys.read_text())["doi:10.1093/mnras/staa242"] == "Faure2020"
    assert main(["bib", str(LAMDA / "catom.dat"), "--no-database-refs", "--no-catalogue"]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("% References of 1 LAMDA file,") and "@" not in captured.out
    assert "6 references without DOI, bibcode or arXiv ID" in captured.err
    bad = tmp_path / "bad.dat"
    bad.write_text("!MOLECULE\nX\n")
    assert main(["bib", str(bad), str(LAMDA / "catom.dat")]) == 2


# ------------------------------------------------------------------- origin of a file
@pytest.mark.parametrize(
    ("source", "doi", "expected"),
    [
        ("CHIANTI 11.0.2, ion ne_3, read with ChiantiPy 0.16.1; levels up to E/k = 143878 K", None, "CHIANTI"),
        ("LAMDA https://home.strw.leidenuniv.nl/~moldata/datafiles/co.dat", None, "LAMDA"),
        ("CDMS https://cdms.astro.uni-koeln.de/...", None, "CDMS"),
        ("", "10.17178/EMAA_CO_Rotation_3d0e1a5c", "EMAA"),
        ("", None, None),  # most LAMDA files: origin not known
        ("made by hand from Smith et al. 2001", None, None),  # not a database name
    ],
)
def test_source_database(source, doi, expected):
    d = read_string(make_lamda(), "x.dat")
    d.source, d.dataset_doi = source, doi
    assert source_database(d) == expected


def test_lamda_papers_only_for_lamda_or_unknown_origin(tmp_path):
    """The LAMDA papers are left out only if every file names another database."""
    chianti = tmp_path / "ne3.dat"
    chianti.write_text(make_lamda() + "!SOURCE: CHIANTI 11.0.2, ion ne_3, read with ChiantiPy 0.16.1\n")
    plain = tmp_path / "co.dat"
    plain.write_text(make_lamda())
    only = bibtex([chianti], catalogue=False)
    keys = {e.key for e in only.entries}
    assert not only.lamda and not keys & set(LAMDA_KEYS) and "Dere1997" in keys
    assert LAMDA_REQUEST not in only.text()  # no LAMDA request in the header
    both = bibtex([chianti, plain], catalogue=False)  # one file of unknown origin: LAMDA too
    assert both.lamda and set(LAMDA_KEYS) <= {e.key for e in both.entries}


# ------------------------------------------------------------------- online, real (pytest --online)
def _need_token() -> str:
    token = scix_token()
    if not token:
        pytest.skip("needs a SciX API token (SCIX_API_TOKEN)")
    return token


@pytest.mark.online
def test_database_refs_agree_with_scix():
    """The shipped entries of the LAMDA and EMAA papers: DOI, bibcode, year and volume as in SciX."""
    from pylamda.bib import SCIX_ABS, HttpClient

    client = HttpClient(_need_token())
    for key, e in database_entries().items():
        adsurl = entry_field(e, "adsurl")
        if not adsurl:  # the EMAA dataset DOI is not in SciX
            assert client.doi_bibtex(entry_field(e, "doi")) is not None
            continue
        bibcode = adsurl[len(SCIX_ABS) :]
        docs = client.scix_search(f'doi:"{entry_field(e, "doi")}"', "bibcode,year,volume")
        assert [d["bibcode"] for d in docs] == [bibcode], key
        assert docs[0]["year"] == entry_field(e, "year") and docs[0]["volume"] == entry_field(e, "volume"), key


@pytest.mark.online
def test_online_export_emaa(tmp_path):
    _need_token()
    result = bibtex([EMAA_CO], online=True, cache=tmp_path / "cache.json")
    sources = {e.key: e.source for e in result.entries}
    assert sources["Muller2005"] == "scix" and sources["Dagdigian2022"] == "scix"
    assert sources["EMAA2023"] == "doi.org"  # the dataset DOI is not in SciX
    assert result.warnings == [] and os.environ.get("SCIX_API_TOKEN", "x") not in (tmp_path / "cache.json").read_text()


def test_exports():
    assert pylamda.bibtex is bibtex and pylamda.collect_references is collect_references
