"""Search of one reference text (pylamda ref-search), without network."""

from __future__ import annotations

import json

import pytest

from pylamda import bib
from pylamda.catalogue import load_catalogue
from pylamda.cli import main
from pylamda.refsearch import line_reference, search_text

YANG = {
    "bibcode": "2010ApJ...718.1062Y",
    "title": ["Rotational Quenching of CO due to H<SUB>2</SUB> Collisions"],
    "author": ["Yang, Benhui", "Stancil, P. C.", "Balakrishnan, N.", "Forrey, R. C."],
    "year": "2010",
    "volume": "718",
    "page": ["1062"],
    "pub": "The Astrophysical Journal",
    "doctype": "article",
    "property": ["REFEREED"],
    "doi": ["10.1088/0004-637X/718/2/1062"],
}

LINE = "2 CO + p-H2 ! from Flower (2001) & Wernli et al. (2006) + extrapolation"


class FakeClient:
    """SciX without network: knows Yang et al. (2010)."""

    def __init__(self):
        self.queries: list[str] = []

    def scix_search(self, query: str, fields: str) -> list[dict]:
        self.queries.append(query)
        return [YANG] if 'author:"^Yang"' in query else []


def test_line_reference():
    assert line_reference(LINE, "p-H2") == "from Flower (2001) & Wernli et al. (2006) + extrapolation"
    assert line_reference("! Levels: Smith (1999)") == "Levels: Smith (1999)"


def test_catalogue_hit_through_the_line():
    # "Flower (2001)" alone is not a catalogue text; in the line it is "from Flower (2001)"
    client = FakeClient()
    res = search_text(
        "Flower (2001)", "13CO", client=client, partner="p-H2", file="13CO_Lambda.dat",
        catalogue=load_catalogue(), line=LINE,
    )  # fmt: skip
    assert [r.group.segment for r in res] == ["from Flower (2001)"]
    assert res[0].catalogue is not None and res[0].catalogue.key == "Flower2001"
    assert res[0].catalogue.bibcode == "2001JPhB...34.2731F"
    assert client.queries == [], "no SciX search for a catalogue hit"


def test_two_papers_in_the_selection():
    res = search_text(
        "Flower (2001) & Wernli et al. (2006)", "13CO", client=None, partner="p-H2",
        file="13CO_Lambda.dat", catalogue=load_catalogue(), line=LINE,
    )  # fmt: skip
    assert [r.catalogue.key for r in res if r.catalogue] == ["Flower2001", "Wernli2006"]


def test_scix_search():
    client = FakeClient()
    res = search_text("Yang et al. (2010)", "CO", client=client, partner="p-H2")
    assert len(res) == 1
    d = res[0].as_dict()
    assert d["first_author"] == "Yang" and d["year"] == 2010 and d["catalogue"] is None
    assert d["candidates"][0]["bibcode"] == YANG["bibcode"]
    assert d["query"] == 'author:"^Yang" year:2010'
    assert client.queries


def test_no_search_for_a_paper_with_an_identifier_or_without_client():
    client = FakeClient()
    res = search_text("Yang (2010) https://scixplorer.org/abs/2010ApJ...718.1062Y", "CO", client=client)
    assert res[0].has_id and res[0].group.candidates == [] and client.queries == []
    res = search_text("Smith (1999)", "CO", client=None)
    assert res[0].group.candidates == [] and "no SciX token" in res[0].group.comment
    assert search_text("   ", "CO", client=client) == []


@pytest.fixture
def no_token(monkeypatch, tmp_path):
    monkeypatch.delenv("SCIX_API_TOKEN", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


def test_cli_json(monkeypatch, capsys):
    monkeypatch.setenv("SCIX_API_TOKEN", "test")
    monkeypatch.setattr(bib, "HttpClient", lambda token: FakeClient())
    assert main(["ref-search", "Yang et al. (2010)", "--molecule", "CO", "--partner", "p-H2", "--format", "json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out[0]["segment"] == "Yang et al. (2010)"
    assert out[0]["candidates"][0]["bibcode"] == YANG["bibcode"]


def test_cli_text_and_exit_codes(no_token, capsys):
    args = ["ref-search", "Flower (2001)", "--molecule", "13CO", "--partner", "p-H2", "--file", "13CO_Lambda.dat"]
    assert main([*args, "--line", LINE]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[:2] == [
        "from Flower (2001)",
        "  catalogue: 2001JPhB...34.2731F (Flower2001, match by place)",
    ]
    # not in the catalogue and no token: exit 1 with a message
    assert main(["ref-search", "Smith (1999)", "--molecule", "CO"]) == 1
    assert "needs an API token" in capsys.readouterr().err
    assert main(["ref-search", " ", "--molecule", "CO"]) == 2
