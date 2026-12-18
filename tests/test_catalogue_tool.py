"""The maintainer tool tools/catalogue.py (reference catalogue), without network."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from helpers import make_lamda

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import catalogue as cat  # noqa: E402

from pylamda import refsearch  # noqa: E402

PAGE = """<html><body>
<p>The collisional rate coefficients are adopted from
<a href="https://ui.adsabs.harvard.edu/abs/2010ApJ...718.1062Y/abstract">Yang et al. (2010)</a>
and the potential of <a href="https://ui.adsabs.harvard.edu/abs/2005JChPh.123j4301J/abstract">Jankowski
and Szalewicz (2005)</a>. See also <a href="https://doi.org/10.1000/xyz">Smith et al. (1999)</a>.</p>
<p>CDMS (Oct 2000) M&uuml;ller et al. J. Mol. Struct. 742 215 (2005)
<a href="https://emaa.osug.fr/details-doi/1">DOI</a></p>
</body></html>"""

YANG = {
    "bibcode": "2010ApJ...718.1062Y",
    "title": ["Rotational Quenching of CO due to H<SUB>2</SUB> Collisions"],
    "author": ["Yang, Benhui", "Stancil, P. C."],
    "year": "2010",
    "volume": "718",
    "page": ["1062"],
    "pub": "The Astrophysical Journal",
    "doctype": "article",
}
OTHER = {"bibcode": "2010NatNa...5..143Y", "title": ["Above-bandgap voltages"], "author": ["Yang, S. Y."],
         "year": "2010", "volume": "5", "page": ["143"], "doctype": "article"}  # fmt: skip


class FakeClient:
    def __init__(self):
        self.queries = []

    def scix_search(self, query, fields):
        self.queries.append(query)
        if query.startswith('author:"^Yang"'):
            return [OTHER, YANG]
        if query.startswith('author:"^Smith"'):
            return [{**OTHER, "bibcode": "1999ApJ...500..100S", "author": ["Smith, A."], "volume": "500",
                     "page": ["100"]}]  # fmt: skip
        return []


# ------------------------------------------------------------------- parsing
@pytest.mark.parametrize(
    ("text", "parsed"),
    [
        ("from Yang et al. (2010).", ("Yang", [], 2010, None, None, None)),
        ("Roueff & Le Bourlot 1990, A&A, 236, 515", ("Roueff", ["Le Bourlot"], 1990, "A&A", "236", "515")),
        ("K. Schroeder et al. 1991, J. Phys. B, 24, 2487", ("Schroeder", [], 1991, "JPhB", "24", "2487")),
        (
            "Balakrishnan N., Yan M., Dalgarno A.. Quantum-Mechanical Study ... Ap. J. vol568 : p443--447, 2002",
            ("Balakrishnan", ["Yan", "Dalgarno"], 2002, "ApJ", "568", "443"),
        ),
        (
            "Staemmler, V., Flower, D.R. 1991, J. Phys. B, 24, 2343",
            ("Staemmler", ["Flower"], 1991, "JPhB", "24", "2343"),
        ),
        ("Lique et al. 2010, J. Chem. Phys., 132, 024303", ("Lique", [], 2010, "JChPh", "132", "24303")),
        ("Bhatia & Landi, 2005, ADNDT, 89, 139", ("Bhatia", ["Landi"], 2005, "ADNDT", "89", "139")),
        ("Cheng K.T., Kim Y.-K., 1979, ADNDT 24, 111", ("Cheng", ["Kim"], 1979, "ADNDT", "24", "111")),
        # JPCRD, not the MNRAS paper of the next citation in the same segment
        (
            "energy levels from Tennyson et al. 2001, J. Phys. Chem. Ref. Data, 30, 735. Radiative rates from "
            "the BT2 line list (Barber et al. 2006, MNRAS, 368, 1087)",
            ("Tennyson", [], 2001, "JPCRD", "30", "735"),
        ),
    ],
)
def test_parse(text, parsed):
    p = cat.parse(text)
    assert (p["first_author"], p["authors"], p["year"], p["bibstem"], p["volume"], p["page"]) == parsed


@pytest.mark.parametrize(
    ("text", "first", "others"),
    [
        ("C2H-electron Born approximation + IOS recoupling (Faure 2014)", "Faure", []),
        ("Storzer Hollenbach 2000", "Storzer", ["Hollenbach"]),
        ("He+OH Klos, Lique, Alexander 2007", "Klos", ["Lique", "Alexander"]),
        ("Van der Tak et al 2013)", "Van der Tak", []),
        ("OH-pH2 (van den Heuvel et al 2025)", "van den Heuvel", []),
    ],
)
def test_first_author(text, first, others):
    p = cat.parse(text)
    assert (p["first_author"], p["authors"]) == (first, others)


def test_journal_after_the_year():
    p = cat.parse("rates for He scaled by 1.39 Hammami et al. 2009 A&A 507, 1083 & Turpin et al. A&A 511, A28")
    assert (p["bibstem"], p["volume"], p["page"]) == ("A&A", "507", "1083")
    p = cat.parse("Spirko et al. J. Phys B 36, 1645, 2003")
    assert (p["bibstem"], p["volume"], p["page"]) == ("JPhB", "36", "1645")


def test_split_segments():
    assert cat.split_segments("from Flower (2001) & Wernli et al. (2006) + extrapolation") == [
        "from Flower (2001)",
        "Wernli et al. (2006) + extrapolation",
    ]
    assert cat.split_segments("Yang et al. (2010)") == ["Yang et al. (2010)"]
    assert cat.split_segments("Abrahamsson, Krems, Dalgarno (2007, ApJ, 654, 1171) + Storzer Hollenbach 2000") == [
        "Abrahamsson, Krems, Dalgarno (2007, ApJ, 654, 1171)",
        "Storzer Hollenbach 2000",
    ]
    assert cat.split_segments("Lique et al. (2013), Wiesenfeld & Goldsmith (2014)") == [
        "Lique et al. (2013)",
        "Wiesenfeld & Goldsmith (2014)",
    ]
    # a part without an author is not a citation of its own
    assert cat.split_segments("Spirko et al. J. Phys B 36, 1645, 2003 by E. Roueff, oct 2019 at same T") == [
        "Spirko et al. J. Phys B 36, 1645, 2003 by E. Roueff, oct 2019 at same T"
    ]
    assert (
        cat.normalise("from Yang et al. (2010).") == cat.normalise("from  Yang et al (2010)") == "from yang et al 2010"
    )


# ------------------------------------------------------------------- titles and pages
@pytest.mark.parametrize(
    ("molecule", "title", "expected"),
    [
        ("C", "Fine-structure excitation of ground-state C/+/ ions by hydrogen atoms", -1),
        ("C", "Fine structure excitation of carbon and oxygen by atomic hydrogen impact", 1),
        ("C", "Excitation of forbidden C I fine structure transitions by protons", 1),
        ("C+", "Fine-structure excitation of ground-state C/+/ ions by hydrogen atoms", 1),
        ("C+", "Excitation of C II by electrons", 1),
        ("CO", "Rotational Quenching of CO due to H<SUB>2</SUB> Collisions", 1),
        ("CO", "Excitation of CO<SUP>+</SUP>", -1),
        ("o-H2O", "Rotational excitation of H<SUB>2</SUB>O by H<SUB>2</SUB>", 1),
        ("HCO+", "Collisional rates for HCO<SUP>+</SUP>", 1),
        ("CO", "Carbon monoxide in comets", 0),
    ],
)
def test_title_match(molecule, title, expected):
    assert cat.title_match(molecule, title) == expected


def test_page_names():
    assert cat.page_names("e-CH3OH") == ["e-CH3OH", "CH3OH"]
    assert cat.page_names("C18O") == ["C18O", "CO"]
    assert cat.page_names("H13CO+") == ["H13CO+", "HCO+"]
    assert cat.page_names("c-C3H2") == ["c-C3H2", "C3H2"]
    assert cat.page_names("CO") == ["CO"]


def test_page_hints():
    hints = cat.page_hints(PAGE, "LAMDA page CO")
    assert [(h["text"], h["bibcode"], h["doi"]) for h in hints[:3]] == [
        ("Yang et al. (2010)", "2010ApJ...718.1062Y", None),
        ("Jankowski and Szalewicz (2005)", "2005JChPh.123j4301J", None),
        ("Smith et al. (1999)", None, "10.1000/xyz"),
    ]
    emaa = hints[3]  # the citation is the text before an EMAA "DOI" link
    assert emaa["url"] == "https://emaa.osug.fr/details-doi/1" and "Müller et al. J. Mol. Struct. 742" in emaa["text"]


def test_hint_matches():
    g = cat.Group(key="k", molecule="CO", segment="", normalised="", first_author="Yang", year=2010)
    assert cat.hint_matches(g, {"text": "Yang et al. (2010)", "bibcode": None})
    assert not cat.hint_matches(g, {"text": "Yang et al. (2011)", "bibcode": None})
    assert cat.hint_matches(g, {"text": "the CO-H2 paper", "bibcode": None}) is False
    assert cat.hint_matches(g, {"text": "Yang, B.", "bibcode": "2010ApJ...718.1062Y"})  # year from the bibcode
    g2 = cat.Group(key="k", molecule="C", segment="", normalised="", first_author="Schroeder", year=1991)
    assert cat.hint_matches(g2, {"text": "Schröder 1991", "bibcode": None})  # ö -> oe
    g4 = cat.Group(key="k", molecule="C", segment="", normalised="", first_author="Schröder", year=1991)
    assert cat.hint_matches(g4, {"text": "Schroder et al. 1991", "bibcode": None})  # ö -> o
    g3 = cat.Group(key="k", molecule="C", segment="", normalised="", first_author="Muller", year=2005)
    assert cat.hint_matches(g3, {"text": "Müller et al. 2005", "bibcode": None})


# ------------------------------------------------------------------- collecting, searching, proposals
def _files(tmp_path):
    a = tmp_path / "a.dat"
    a.write_text(make_lamda(molecule="CO", nlev="3", partner="2 CO + p-H2 ! from Yang et al. (2010)"))
    b = tmp_path / "b.dat"
    b.write_text(make_lamda(molecule="CO", nlev="3", partner="1 CO + p-H2 ! from Yang et al. (2010)."))
    return a, b


def test_collect_groups(tmp_path):
    a, b = _files(tmp_path)
    groups, datas = cat.collect([str(a), str(b)], "prodimo")
    assert len(groups) == 1  # the same text for the same molecule: one decision
    g = groups[0]
    assert g.key == "CO|from yang et al 2010" and (g.first_author, g.year) == ("Yang", 2010)
    assert [(u.file, u.partner, u.named) for u in g.uses] == [("a.dat", "p-H2", None), ("b.dat", "H2", "p-H2")]


def test_search_and_proposals(tmp_path):
    a, _ = _files(tmp_path)
    groups, datas = cat.collect([str(a)], "prodimo")
    g = groups[0]
    g.hints = [h for h in cat.page_hints(PAGE, "LAMDA page CO") if cat.hint_matches(g, h)]
    cat.search(groups, FakeClient())
    assert g.candidates[0]["bibcode"] == "2010ApJ...718.1062Y" and "named by a hint" in g.candidates[0]["why"]
    assert (g.proposal, g.proposal_reason) == ("2010ApJ...718.1062Y", "named by: LAMDA page CO")
    # without the hint: only the weaker "best candidate" proposal (CO in the title, clear lead)
    g.hints = []
    cat.search(groups, FakeClient())
    assert (g.proposal, g.proposal_reason) == ("2010ApJ...718.1062Y", cat.BEST_REASON)


def test_proposal_from_volume_and_page():
    g = cat.Group(key="k", molecule="X", segment="", normalised="", first_author="Smith", year=1999,
                  volume="500", page="100")  # fmt: skip
    cat.search([g], FakeClient())
    assert (g.proposal, g.proposal_reason) == ("1999ApJ...500..100S", "volume and page match")


YAN = {"bibcode": "2024ApJ...961...43Y", "author": ["Yan, Pei-Gen", "Babb, James F."], "year": "2024",
       "title": ["Fine-structure Transitions of Ne<SUP>+</SUP>, Ar<SUP>+</SUP>, Ne<SUP>2+</SUP>, and Ar<SUP>2+</SUP> "
                 "Induced by Collisions with Atomic Hydrogen"], "doctype": "article",
       "property": ["ARTICLE", "REFEREED"]}  # fmt: skip
YAN_APS = {**YAN, "bibcode": "2024APS..DMPK00018Y", "doctype": "abstract", "property": ["NONARTICLE", "NOT REFEREED"]}


class CoauthorClient:
    """SciX: first author alone gives other papers; with the co-author, the 2024 paper."""

    def __init__(self):
        self.queries = []

    def scix_search(self, query, fields):
        self.queries.append(query)
        if 'author:"Babb"' in query and "year:2023-2024" in query:
            return [YAN_APS, YAN]
        if query == 'author:"^Yan" year:2023':
            return [{**OTHER, "bibcode": "2023NatEn...8..800Y", "author": ["Yan, W."], "year": "2023"}]
        return []


def test_search_by_coauthor_and_next_year():
    """'Yan & Babb (2023)': the co-author query with the year after finds the journal paper."""
    seg = "Yan & Babb (2023)"
    g = cat.Group(key="k", molecule="Ar+", segment=seg, normalised="", **cat.parse(seg))
    g.uses = [cat.Use(id="u", database="user", file="f.dat", role="collisions", partner="H", named=None, text=seg)]
    client = CoauthorClient()
    cat.search([g], client)
    assert 'author:"^Yan" author:"Babb" year:2023-2024' in client.queries
    top = g.candidates[0]
    assert top["bibcode"] == "2024ApJ...961...43Y"
    assert "co-authors Babb" in top["why"] and "year + 1" in top["why"] and "refereed" in top["why"]
    # the refereed paper leads the conference abstract by 0.15: a best candidate
    assert (g.candidates[1]["bibcode"], g.proposal) == ("2024APS..DMPK00018Y", "2024ApJ...961...43Y")


def test_refereed_scores_higher():
    g = cat.Group(key="k", molecule="X", segment="", normalised="")
    doc = {"bibcode": "x", "title": ["t"], "doctype": "article"}
    plain, refereed = cat.score(g, doc), cat.score(g, {**doc, "property": ["ARTICLE", "REFEREED"]})
    assert refereed[0] == round(plain[0] + 0.1, 2) and "refereed" in refereed[1]
    assert "refereed" not in cat.score(g, {**doc, "property": ["NOT REFEREED"]})[1]


def test_next_year_scores_lower():
    g = cat.Group(key="k", molecule="X", segment="", normalised="", first_author="Yan", year=2023)
    doc = {"bibcode": "x", "author": ["Yan, P."], "title": ["t"]}
    exact = cat.score(g, {**doc, "year": "2023"})[0]
    after, why = cat.score(g, {**doc, "year": "2024"})
    assert after == round(exact - refsearch.YEAR_AFTER_PENALTY, 2) and "year + 1" in why
    assert cat.score(g, {**doc, "year": "2022"})[0] == exact  # only the year after is marked


# ADNDT 89, 139 is the Ar XII paper; the Ne III paper of the same authors is 89, 195, Landi first
LANDI_NE3 = {"bibcode": "2005ADNDT..89..195L", "author": ["Landi, E.", "Bhatia, A. K."], "year": "2005",
             "volume": "89", "page": ["195"], "title": ["Atomic data and spectral line intensities for Ne III"],
             "doctype": "article", "property": ["ARTICLE", "REFEREED"]}  # fmt: skip
EISSNER_AR12 = {**LANDI_NE3, "bibcode": "2005ADNDT..89..139E", "page": ["139"],
                "author": ["Eissner, W.", "Landi, E.", "Bhatia, A. K."],
                "title": ["Atomic data and spectral line intensities for Ar XII"]}  # fmt: skip


class OrderClient:
    """SciX: Bhatia first finds nothing; the names in any order and volume/page find the papers."""

    def __init__(self):
        self.queries = []

    def scix_search(self, query, fields):
        self.queries.append(query)
        if query == 'author:"Bhatia" author:"Landi" year:2005-2006':
            return [LANDI_NE3, EISSNER_AR12]
        if query == 'bibstem:"ADNDT" volume:89 page:139 year:2005-2006':
            return [EISSNER_AR12]
        return []


def test_search_names_in_any_order_and_wrong_page():
    """'Bhatia & Landi, 2005, ADNDT, 89, 139': Landi & Bhatia on Ne III, not the Ar XII paper of the page."""
    seg = "Bhatia & Landi, 2005, ADNDT, 89, 139"
    g = cat.Group(key="k", molecule="Ne++", segment=seg, normalised="", **cat.parse(seg))
    client = OrderClient()
    cat.search([g], client)
    assert 'author:"Bhatia" author:"Landi" year:2005-2006' in client.queries
    assert 'bibstem:"ADNDT" volume:89 page:139 year:2005-2006' in client.queries
    top, ar12 = g.candidates
    assert top["bibcode"] == "2005ADNDT..89..195L" and "first author" not in top["why"]
    assert "title about another element (Ar XII)" in ar12["why"]
    # volume and page match only the Ar XII paper: no "volume and page match" proposal for it
    assert (g.proposal, g.proposal_reason) == ("2005ADNDT..89..195L", cat.BEST_REASON)


@pytest.mark.parametrize(
    ("molecule", "title", "expected"),
    [
        ("Ne++", "Atomic data and spectral line intensities for Ar XII", ["Ar XII"]),
        ("Ne++", "Atomic data for Ne III and Ar XII", []),  # names the species itself
        ("Ne++", "Atomic data for Ne IV", []),  # the same element: another charge state, not this
        ("Ne++", "Collision strengths for Fe<SUP>+</SUP>", []),  # only the spectroscopic notation
        ("CO", "Excitation of CO and C I", []),  # only for an atom or ion
        ("O", "Fine structure of S I, Si II and Ar III", ["S I", "Si II", "Ar III"]),
        ("O", "Paper I: O-atom collisions", []),  # "I" alone is not an element here
    ],
)
def test_other_elements(molecule, title, expected):
    assert refsearch.other_elements(molecule, title) == expected


def test_other_element_scores_lower():
    g = cat.Group(key="k", molecule="Ne++", segment="", normalised="")
    plain = cat.score(g, {"bibcode": "x", "title": ["Atomic data for neutral atoms"]})[0]
    other, why = cat.score(g, {"bibcode": "x", "title": ["Atomic data for Ar XII"]})
    assert other == round(plain - refsearch.OTHER_ELEMENT_PENALTY, 2) and "title about another element" in why[-1]


def test_is_first_author():
    assert cat.is_first_author("Yang", "Yang, Benhui")
    assert cat.is_first_author("Hernandez", "Hernández Vera, Mario")
    assert cat.is_first_author("Van der Tak", "van der Tak, F. F. S.")
    assert cat.is_first_author("Schroeder", "Schröder, K.")
    assert not cat.is_first_author("Yang", "Yangtze, A.")


def test_best_candidate_needs_a_lead():
    g = cat.Group(key="k", molecule="CO", segment="", normalised="")
    g.candidates = [{"bibcode": "a", "score": 0.4, "why": "CO in title"}, {"bibcode": "b", "score": 0.3, "why": ""}]
    cat.propose(g)
    assert g.proposal is None  # lead 0.1 < 0.15
    g.candidates[1]["score"] = 0.2
    cat.propose(g)
    assert (g.proposal, g.proposal_reason) == ("a", cat.BEST_REASON)


def test_isotopologue_title():
    g = cat.Group(key="k", molecule="13CO", segment="", normalised="")
    assert "13CO in title" in cat.score(g, {"bibcode": "x", "title": ["Excitation of CO by H2"]})[1]


def test_decisions():
    g = cat.Group(key="k", molecule="X", segment="", normalised="", proposal="2010ApJ...718.1062Y")
    assert g.bibcode is None
    g.decision = "ok"
    assert g.bibcode == "2010ApJ...718.1062Y"
    g.decision = "1999ApJ...500..100S"
    assert g.bibcode == "1999ApJ...500..100S"
    g.decision = "none"
    assert g.bibcode is None


def _review_list(path):
    """The groups of a review file with sections, as one list (dicts)."""
    return [g for part in json.loads(path.read_text()).values() for g in part]


def test_main(tmp_path, monkeypatch, capsys):
    a, b = _files(tmp_path)
    review = tmp_path / "review.json"
    monkeypatch.setenv("SCIX_API_TOKEN", "test")
    monkeypatch.setattr(cat, "HttpClient", lambda token: FakeClient())
    monkeypatch.setattr(refsearch, "_get", lambda url, cache: PAGE if url.endswith("/CO.html") else None)
    assert cat.main(["search", "--database", "prodimo", str(a), "-o", str(review), "--cache-dir", str(tmp_path)]) == 0
    data = _review_list(review)
    assert len(data) == 1 and data[0]["proposal"] == "2010ApJ...718.1062Y" and data[0]["decision"] is None
    # the reviewer decides; a second run with more files keeps the decision and adds the use
    data[0]["decision"] = "ok"
    review.write_text(json.dumps(data))
    assert cat.main(["search", "--database", "prodimo", str(b), "-o", str(review), "--cache-dir", str(tmp_path)]) == 0
    data = _review_list(review)
    assert data[0]["decision"] == "ok" and [u["file"] for u in data[0]["uses"]] == ["b.dat", "a.dat"]
    capsys.readouterr()
    assert cat.main(["show", str(review), "--open"]) == 0
    assert capsys.readouterr().out == ""
    # confirm alone accepts nothing; it moves the groups with a decision to "decided"
    data[0]["decision"] = None
    review.write_text(json.dumps(data))
    assert cat.main(["confirm", str(review)]) == 0
    assert _review_list(review)[0]["decision"] is None
    assert "1 best candidates without a decision" in capsys.readouterr().err
    sections = json.loads(review.read_text())
    sections["best candidates"][0]["decision"] = "2010ApJ...718.1062Y"  # decided by hand, still in the section
    review.write_text(json.dumps(sections))
    assert cat.main(["confirm", str(review)]) == 0
    assert [g["decision"] for g in json.loads(review.read_text())["decided"]] == ["2010ApJ...718.1062Y"]
    # --include-best accepts every best candidate, also a weaker one
    data[0]["proposal_reason"] = cat.BEST_REASON
    review.write_text(json.dumps(data))
    assert cat.main(["confirm", str(review), "--include-best"]) == 0
    assert _review_list(review)[0]["decision"] == "ok"
    monkeypatch.delenv("SCIX_API_TOKEN")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert cat.main(["search", "--database", "x", str(a), "-o", str(review)]) == 1  # no token


# ------------------------------------------------------------------- build
class ExportClient:
    def scix_export(self, bibcodes):
        entries = {
            "2010ApJ...718.1062Y": "@ARTICLE{2010ApJ...718.1062Y,\n  author = {{Yang}, Benhui},\n  year = 2010,\n"
            "  doi = {10.1088/0004-637X/718/2/1062},\n  adsurl = {https://ui.adsabs.harvard.edu/abs/x}\n}",
            "2010ApJ...999....1Y": "@ARTICLE{2010ApJ...999....1Y,\n  author = {{Yang}, A.},\n  year = 2010,\n}",
        }
        return "\n\n".join(entries[b] for b in bibcodes if b in entries)


def _group(key, bibcode, decision, file="a.dat"):
    g = cat.Group(key=key, molecule="CO", segment="", normalised=key.split("|")[1], proposal=bibcode, decision=decision)
    g.uses = [cat.Use(id=f"prodimo/{file}/collisions/p-H2", database="prodimo", file=file, role="collisions",
                      partner="p-H2", named=None, text="from Yang et al. (2010)")]  # fmt: skip
    return g


def test_build(tmp_path):
    groups = [
        _group("CO|from yang et al 2010", "2010ApJ...718.1062Y", "ok"),
        _group("CO|yang 2010 other", None, "2010ApJ...999....1Y", file="b.dat"),
        _group("CO|flower 2001", None, "none", file="c.dat"),
        _group("CO|iron project", None, "skip", file="d.dat"),
        _group("CO|open one", "2010ApJ...718.1062Y", None, file="e.dat"),
    ]
    assert cat.build(groups, ExportClient(), tmp_path) == (2, 4)
    catalogue = json.loads((tmp_path / "references.json").read_text())
    assert catalogue["entries"] == {
        "Yang2010": {"bibcode": "2010ApJ...718.1062Y", "doi": "10.1088/0004-637X/718/2/1062", "reviewed": True},
        "Yang2010a": {"bibcode": "2010ApJ...999....1Y", "doi": None, "reviewed": True},
    }
    rows = {r["file"]: (r["key"], r["status"], r["text"]) for r in catalogue["lookup"]}
    assert rows == {
        "a.dat": ("Yang2010", "found", "from yang et al 2010"),
        "b.dat": ("Yang2010a", "found", "yang 2010 other"),
        "c.dat": (None, "not in SciX", "flower 2001"),
        "d.dat": (None, "skip", "iron project"),  # reviewed: not a reference
    }  # undecided groups are not in the catalogue
    bib = (tmp_path / "references.bib").read_text()
    assert "@ARTICLE{Yang2010," in bib and "adsurl = {https://scixplorer.org/abs/2010ApJ...718.1062Y}" in bib
    # a rebuild keeps the keys, also when the order of the bibcodes changes
    groups[1].decision = "none"
    groups.append(_group("CO|yang again", None, "2010ApJ...999....1Y", file="f.dat"))
    cat.build(groups, ExportClient(), tmp_path)
    assert json.loads((tmp_path / "references.json").read_text())["entries"]["Yang2010a"]["bibcode"] == (
        "2010ApJ...999....1Y"
    )


def test_build_unknown_bibcode(tmp_path):
    with pytest.raises(SystemExit, match="not found in SciX: 1999XXX"):
        cat.build([_group("CO|x", None, "1999XXX.........1Y")], ExportClient(), tmp_path)


class FlakyExportClient(ExportClient):
    """SciX answers HTTP 404 for every export that holds one of ``bad`` (as for 1999MNRAS.306..473L)."""

    def __init__(self, bad, fail_times=None):
        self.bad, self.calls = set(bad), []
        self.fail_times = fail_times  # None: always; n: only the first n requests with a bad bibcode

    def scix_export(self, bibcodes):
        from pylamda.bib import BibError

        self.calls.append(list(bibcodes))
        if self.bad & set(bibcodes) and (self.fail_times is None or self.fail_times > 0):
            if self.fail_times is not None:
                self.fail_times -= 1
            raise BibError("SciX request /export/bibtex failed: HTTP 404")
        return super().scix_export(bibcodes)


TWO = [
    _group("CO|from yang et al 2010", "2010ApJ...718.1062Y", "ok"),
    _group("CO|yang 2010 other", None, "2010ApJ...999....1Y", file="b.dat"),
]


@pytest.fixture
def no_pause(monkeypatch):
    monkeypatch.setattr(cat, "RETRY_PAUSE", 0.0)


def test_build_retries_a_failed_export(tmp_path, no_pause):
    client = FlakyExportClient({"2010ApJ...999....1Y"}, fail_times=1)
    assert cat.build(TWO, client, tmp_path) == (2, 2)
    assert len(client.calls) == 2  # the failed request, then the same again


def test_build_exports_one_by_one_after_failures(tmp_path, no_pause, capsys):
    """One bibcode that SciX does not export: the others still come from SciX, the build stops with a report."""
    client = FlakyExportClient({"2010ApJ...999....1Y"})
    with pytest.raises(SystemExit, match=r"2010ApJ\.\.\.999\.\.\.\.1Y \(HTTP 404\)"):
        cat.build(TWO, client, tmp_path)
    assert ["2010ApJ...718.1062Y"] in client.calls  # exported alone
    assert not (tmp_path / "references.json").exists()  # nothing written


def test_build_keeps_the_bibtex_of_the_existing_catalogue(tmp_path, no_pause, capsys):
    """A bibcode that SciX does not export keeps its entry from the existing references.bib, with a warning."""
    cat.build(TWO, ExportClient(), tmp_path)
    old_bib = (tmp_path / "references.bib").read_text()
    client = FlakyExportClient({"2010ApJ...999....1Y"})
    assert cat.build(TWO, client, tmp_path) == (2, 2)
    assert (tmp_path / "references.bib").read_text() == old_bib
    err = capsys.readouterr().err
    assert "2010ApJ...999....1Y: SciX export failed (HTTP 404); kept the entry Yang2010a of the existing" in err


def test_build_stops_when_the_token_is_rejected(tmp_path, no_pause, monkeypatch, capsys):
    """HTTP 401 or a network error is no problem of one bibcode: no export one by one; main() reports it."""
    from pylamda.bib import BibError

    class Rejected:
        calls = 0

        def scix_export(self, bibcodes):
            Rejected.calls += 1
            raise BibError("SciX rejected the API token (HTTP 401); check SCIX_API_TOKEN or the token file")

    with pytest.raises(BibError, match="HTTP 401"):
        cat.build(TWO, Rejected(), tmp_path)
    assert Rejected.calls == 1
    review = tmp_path / "review.json"
    refsearch.save(TWO, review)
    monkeypatch.setenv("SCIX_API_TOKEN", "x")
    monkeypatch.setattr(cat, "HttpClient", lambda token: Rejected())
    assert cat.main(["build", str(review), "--out-dir", str(tmp_path)]) == 1
    assert "catalogue.py: SciX rejected the API token (HTTP 401)" in capsys.readouterr().err


# ------------------------------------------------------------------- merge
def _merge_group(
    key: str, decision: str | None, proposal: str | None = None, file: str = "a.dat", database: str = "user"
):
    molecule, text = key.split("|")
    use = refsearch.Use(f"{database}/{file}/collisions/p-H2", database, file, "collisions", "p-H2", None, text)
    return refsearch.Group(key, molecule, text, text, uses=[use], proposal=proposal, decision=decision)


def test_merge():
    target = [
        _merge_group("CO|yang 2010", "2010ApJ...718.1062Y", file="co.dat", database="prodimo"),
        _merge_group("CO|flower 2001", None, file="co.dat", database="prodimo"),
        _merge_group("HCN|green 1974", "none", file="hcn.dat", database="prodimo"),
    ]
    incoming = [
        _merge_group("o-H2O|faure et al 2007", "ok", proposal="2007A&A...472.1029F", file="h2o.dat"),  # new
        _merge_group("CO|yang 2010", "2010ApJ...718.1062Y", file="13co.dat"),  # known, same decision
        _merge_group("CO|flower 2001", "2001JPhB...34.2731F", file="13co.dat"),  # known, not decided there
        _merge_group("HCN|green 1974", "1974ApJ...191..653G", file="h13cn.dat"),  # conflict: "none" there
        _merge_group("CS|lique 2006", None, file="cs.dat"),  # no decision: left out
    ]
    report = cat.merge(incoming, target, database="prodimo")
    assert report.added == ["o-H2O|faure et al 2007"]
    assert report.known == ["CO|yang 2010"] and report.decided == ["CO|flower 2001"]
    assert report.conflicts == ["HCN|green 1974"] and report.open == ["CS|lique 2006"]
    by_key = {g.key: g for g in target}
    assert len(target) == 4 and "CS|lique 2006" not in by_key
    faure = by_key["o-H2O|faure et al 2007"]
    assert faure.decision == "2007A&A...472.1029F"  # "ok" stored as the bibcode
    assert [(u.id, u.database) for u in faure.uses] == [("prodimo/h2o.dat/collisions/p-H2", "prodimo")]
    assert [u.file for u in by_key["CO|yang 2010"].uses] == ["co.dat", "13co.dat"]
    assert by_key["CO|flower 2001"].decision == "2001JPhB...34.2731F"
    green = by_key["HCN|green 1974"]
    assert green.decision == "none" and [u.file for u in green.uses] == ["hcn.dat"]  # kept, uses not added
    assert incoming[0].decision == "ok" and incoming[0].uses[0].database == "user"  # incoming unchanged
    # merging again adds nothing
    again = cat.merge(incoming, target, database="prodimo")
    assert again.added == [] and len(by_key["CO|yang 2010"].uses) == 2
    assert again.known == ["o-H2O|faure et al 2007", "CO|yang 2010", "CO|flower 2001"]


def test_merge_command(tmp_path, capsys):
    into = tmp_path / "catalogue_review.json"
    refsearch.save([_merge_group("CO|yang 2010", "2010ApJ...718.1062Y", database="prodimo")], into)
    review = tmp_path / "references_review.json"
    refsearch.save(
        [_merge_group("o-H2O|faure et al 2007", "2007A&A...472.1029F"), _merge_group("CS|lique 2006", None)], review
    )
    before = into.read_text()
    assert cat.main(["merge", str(review), "--into", str(into), "--dry-run"]) == 0
    assert into.read_text() == before  # nothing written
    assert "1 added, 0 decided, 0 known, 0 conflicts, 1 without a decision (left out); would be merged" in (
        capsys.readouterr().err
    )
    assert cat.main(["merge", str(review), "--into", str(into)]) == 0
    err = capsys.readouterr().err
    assert f"next: python tools/catalogue.py build {into}" in err
    groups = refsearch.load(into)
    assert [g.key for g in groups] == ["CO|yang 2010", "o-H2O|faure et al 2007"]
    assert groups[1].uses[0].database == "user"  # no --database: as in the review file
    # a conflict: exit code 1, the maintainer decision is kept
    refsearch.save([_merge_group("CO|yang 2010", "none")], review)
    assert cat.main(["merge", str(review), "--into", str(into)]) == 1
    assert "conflict: CO|yang 2010" in capsys.readouterr().err
    assert refsearch.load(into)[0].decision == "2010ApJ...718.1062Y"
    assert cat.REVIEW_FILE.name == "catalogue_review.json" and cat.REVIEW_FILE.parent.name == "tools"


def test_review_order(tmp_path):
    def g(key, proposal=None, reason=""):
        grp = _merge_group(key, None, proposal)
        grp.proposal_reason = reason
        return grp

    def scored(key, *scores):
        grp = g(key)
        grp.candidates = [{"bibcode": f"b{i}", "score": s, "why": ""} for i, s in enumerate(scores)]
        return grp

    groups = [
        g("CO|none a"),
        scored("CO|low", 0.2, 0.1),
        g("CO|first", "2010ApJ...718.1062Y", refsearch.FIRST_PASS + ": guess"),
        g("CO|best", "2010ApJ...718.1062Y", refsearch.BEST_REASON),
        g("CO|clear a", "2010ApJ...718.1062Y", "volume and page match"),
        g("CO|none b"),
        scored("CO|high", 0.35),
        g("CO|clear b", "2010ApJ...718.1062Y", "named in a hint"),
    ]
    done_clear = g("CO|done clear", "2010ApJ...718.1062Y", "volume and page match")
    done_clear.decision = "ok"
    done_none = g("CO|done none")
    done_none.decision = "none"
    groups = [done_none, *groups, done_clear]
    order = [
        "CO|clear a",
        "CO|clear b",
        "CO|best",
        "CO|first",
        "CO|high",  # no proposal: by the best candidate's score, none last
        "CO|low",
        "CO|none a",
        "CO|none b",
        "CO|done clear",
        "CO|done none",
    ]
    assert [x.key for x in refsearch.review_order(groups)] == order
    review = tmp_path / "review.json"
    refsearch.merge_review(groups, review)
    assert [x.key for x in refsearch.load(review)] == order


def test_review_sections(tmp_path):
    clear = _merge_group("CO|clear", None, "2010ApJ...718.1062Y")
    best = _merge_group("CO|best", None, "2010ApJ...718.1062Y")
    best.proposal_reason = refsearch.BEST_REASON
    unclear = _merge_group("CO|unclear", None)
    done = _merge_group("CO|done", "none")
    review = tmp_path / "review.json"
    refsearch.save([done, unclear, best, clear], review)
    data = json.loads(review.read_text())
    assert list(data) == ["best candidates", "unclear", "decided"]
    # the clear proposal first, then the weaker one
    assert [[g["key"] for g in part] for part in data.values()] == [
        ["CO|clear", "CO|best"],
        ["CO|unclear"],
        ["CO|done"],
    ]
    # a decision set by hand counts, whatever the section; the next save moves the group
    data["best candidates"][0]["decision"] = "ok"
    review.write_text(json.dumps(data))
    groups = refsearch.load(review)
    assert [g.key for g in groups if g.decision] == ["CO|clear", "CO|done"]
    refsearch.save(groups, review)
    assert [g["key"] for g in json.loads(review.read_text())["decided"]] == ["CO|clear", "CO|done"]
    # older formats are still read: other section names, a plain list
    review.write_text(json.dumps({"proposal": [refsearch.asdict(clear)], "best candidate": []}))
    assert [g.key for g in refsearch.load(review)] == ["CO|clear"]
    review.write_text(json.dumps([refsearch.asdict(clear)]))
    assert [g.key for g in refsearch.load(review)] == ["CO|clear"]
