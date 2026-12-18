"""The reference catalogue: reviewed free-text references of LAMDA files (design document, section 10.1).

Many files give a reference only as free text ("Yang et al. (2010)"). The catalogue
``pylamda/data/references.json`` (with ``references.bib``) maps such texts to reviewed
SciX records. It is built by the maintainer tool ``tools/catalogue.py``; every match was
confirmed by a person.

A reference text is split into the parts that cite one paper each
(:func:`split_segments`) and normalised (:func:`normalise`); each part is looked up
(:meth:`Catalogue.find`):

1. at the same place: file name, molecule, role (levels/collisions) and partner;
2. else the same text for the same molecule in another file, if it names one paper;
3. else the same text anywhere in the catalogue, if it names one paper.

A part that is only a note of a database (:func:`is_database_note`) is not a paper.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from importlib.resources import files
from unicodedata import normalize as _unicode_normalize

from .references import find_identifiers

# journal names as written in LAMDA/ProDiMo files -> ADS bibstem
JOURNALS = {
    "mnras": "MNRAS",
    "m.n.r.a.s.": "MNRAS",
    "mon. not. r. astron. soc.": "MNRAS",
    "apj": "ApJ",
    "ap. j.": "ApJ",
    "astrophys. j.": "ApJ",
    "apjs": "ApJS",
    "apjl": "ApJL",
    "a&a": "A&A",
    "astron. astrophys.": "A&A",
    "j. chem. phys.": "JChPh",
    "jchph": "JChPh",
    "j. phys. b": "JPhB",
    "j. phys b": "JPhB",
    "j.phys.b": "JPhB",
    "j phys b": "JPhB",
    "jphysb": "JPhB",
    "jpb": "JPhB",
    "pccp": "PCCP",
    "phys. chem. chem. phys.": "PCCP",
    "phys. rev. a": "PhRvA",
    "atoms": "Atoms",
    "jqsrt": "JQSRT",
    "chem. phys. lett.": "CPL",
    "mol. phys.": "MolPh",
    "adndt": "ADNDT",
    "at. data nucl. data tables": "ADNDT",
    "atomic data and nuclear data tables": "ADNDT",
    "jpcrd": "JPCRD",
    "j. phys. chem. ref. data": "JPCRD",
}
_JOURNAL = re.compile("|".join(re.escape(j) for j in sorted(JOURNALS, key=len, reverse=True)), re.I)
YEAR = re.compile(r"\b(19\d\d|20\d\d)[a-z]?\b")
# databases whose own papers ``pylamda bib`` adds (bib.py: LAMDA, EMAA, CHIANTI, CDMS, JPL)
_COVERED_DATABASE = re.compile(r"\b(?:LAMDA|EMAA|CHIANTI|CDMS|JPL)\b", re.I)
#: The NIST Atomic Spectra Database, version 2.0 (``"NIST Atomic Spectra Database" ver. 2.0``,
#: ``NIST Atomic Spectra Database Version 2.0``): ``pylamda bib`` adds its entry (Martin1999).
NIST_ASD_2 = re.compile(r"NIST\s+Atomic\s+Spectra\s+Database\W{0,3}\s*(?:ver(?:sion)?\.?\s*)2\.0\b", re.I)
# the rest of the NIST ASD 2.0 citation after a ";": "March 1999. NIST Physical Reference Data"
_NIST_PRD_NOTE = re.compile(r"(?:[A-Za-z]+\.?\s+)?(?:\d{4}\.?\s*)?NIST\s+Physical\s+Reference\s+Data\W*", re.I)
# databases whose papers it does not add: a part that names one still cites a source
_OTHER_DATABASE = re.compile(r"\b(?:HITRAN|ExoMol|BASECOL)\b", re.I)
# CHIANTI's own notes, up to their date: "produced as part of the Arcetri/Cambridge/NRL
# 'CHIANTI' atomic data base collaboration; Peter Young - 3-Jun-2006", "Produced for the
# CHIANTI database v.8 by Giulio Del Zanna, 2013 Jun 23"
_CHIANTI_NOTE = re.compile(
    r"\bproduced\s+(?:as\s+part\s+of|for)\b[^;]*?\bCHIANTI\b.*?\b(?:19|20)\d\d\b(?:\s+[A-Z][a-z]{2,8}\s+\d{1,2}\b)?",
    re.I | re.S,
)
# CHIANTI's processing notes, a part of their own: "K. Dere - minimum branching ratio =
# 1.00e-05 : 2017 December 06", "File processed with wgfa_tidy by pryoung on 6-Mar-2019"
_CHIANTI_TOOL_NOTE = re.compile(
    r"(?:[A-Z]\.\s*)?[A-Za-z]+\s*-\s*minimum\s+branching\s+ratio\s*=.*?(?:19|20)\d\d\b.*"
    r"|File\s+processed\s+with\s+\w+\s+by\s+\w+\s+on\s+\d{1,2}-[A-Za-z]{3}-(?:19|20)\d\d\W*",
    re.I | re.S,
)
_ET_AL = re.compile(r"\bet\s+al\b", re.I)
# upper- and lower-case Latin letters with accents too (Müller, Øvergaard, Šimečková): re has no \p{Lu}
_UP = "[" + "".join(c for c in map(chr, range(0x41, 0x250)) if c.isalpha() and c.isupper()) + "]"
_LOW = "[" + "".join(c for c in map(chr, range(0x41, 0x250)) if c.isalpha() and c.islower()) + "]"
_SURNAME = re.compile(
    r"\b(?:(?:[Vv]an [Dd]e[rn]?|[Vv]on [Dd]er|[Dd]e [Ll]a|[Vv]an|[Vv]on|[Dd]e|[Dd]el|[Dd]i|[Dd]u|[Ll]e|[Ll]a)\s+)?"
    rf"{_UP}{_LOW}+(?:[-']{_UP}?{_LOW}+)*\b"
)
# a date: "April 2010", "Oct. 2005", "6 Oct. 2005", "Sept 12, 2009" (the month name is no
# surname, and the year is not the year of a citation if the text has another one)
_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b\.?"
)
_DATE = re.compile(rf"(?:\b\d{{1,2}}\s+)?\b{_MONTH}\s+(?:\d{{1,2}},?\s+)?(?=(?:19|20)\d\d\b)", re.I)
# the same at the end of the text before a year ("CDMS version April " + "2010")
_DATE_AT_END = re.compile(rf"{_MONTH}(?:\s+\d{{1,2}},?)?\s*$", re.I)
# capitalised words that are not surnames
_NOT_NAMES = {
    "from", "rates", "rate", "collision", "collisions", "coll", "downward", "data", "scaled", "using", "the",
    "rotational", "vibrational", "excitation", "quantum", "mechanical", "study", "transitions", "induced", "atoms",
    "molecules", "by", "of", "and", "with", "in", "astron", "astrophys", "phys", "chem", "rev", "lett", "mon",
    "not", "soc", "astrophysical", "journal", "vol", "priv", "comm", "private", "communication", "see", "also",
    "table", "extrapolation", "computed", "calculations", "ref", "note", "notes", "hyperfine", "levels",
    "spectroscopy", "corrected", "transmitted", "selected", "points", "same", "temperatures", "strictly", "valid",
}  # fmt: skip


def normalise(text: str) -> str:
    """Lower case; punctuation and blanks as one blank (the lookup key of the catalogue)."""
    return " ".join(re.sub(r"[^\w&+]+", " ", text.lower()).split())


def _citation_years(text: str) -> list[re.Match]:
    """The years of a text that can be years of a citation.

    The year of a date (``"version April 2010"``, ``"6 Oct. 2005"``) is left out, unless
    the text has no other year.
    """
    years = list(YEAR.finditer(text))
    dates = {m.end() for m in _DATE.finditer(text)}
    cited = [y for y in years if y.start() not in dates]
    return cited or years


def split_segments(text: str) -> list[str]:
    """Parts of a reference text that cite one paper each (one year per part).

    A part without an author-like name (``"oct 2019 at same temperatures"``) is merged
    into the part before it. A first part with only a date and no author
    (``"CDMS, version April 2010 (entry 013503"``) is merged into the part after it.
    """
    years = list(YEAR.finditer(text))
    if len(years) <= 1:
        return [text]
    out, start = [], 0
    for i, m in enumerate(years):
        end = m.end()
        if i + 1 < len(years):  # extend over ")" "," journal/volume/page up to the next author
            nxt = years[i + 1].start()
            cut = _cut(text[end:nxt])
            end = end + cut if cut is not None else nxt
        else:
            end = len(text)
        out.append(text[start:end])
        start = end
    merged: list[str] = []
    for part in out:
        cited = _citation_years(part)
        head = part[: cited[0].start()] if cited else part
        if merged and not _author_names(_JOURNAL.sub(" ", head)):
            merged[-1] += part
        else:
            merged.append(part)
    if len(merged) > 1 and _only_dates(merged[0]):  # a date before the first citation
        merged[:2] = [merged[0] + merged[1]]
    return [s.strip(" ,;&+") for s in merged if s.strip(" ,;&+")]


def _only_dates(part: str) -> bool:
    """Whether every year of a part is that of a date, and it has no author before them."""
    years = list(YEAR.finditer(part))
    dates = {m.end() for m in _DATE.finditer(part)}
    if not years or any(y.start() not in dates for y in years):
        return False
    return not _author_names(_JOURNAL.sub(" ", part[: years[0].start()]))


# a token with an identifier: brackets and , ; : around it stay in the text
_TOKEN = re.compile(r"^([(\[]*)(.*?)([)\],;:]*)$", re.S)


def _without_identifiers(text: str) -> tuple[str, list[tuple[int, str]]]:
    """The text without its identifiers, and (position in that text, identifier) of each."""
    kept: list[str] = []
    ids: list[tuple[int, str]] = []
    pos = 0
    tokens = list(re.finditer(r"\S+", text))
    for i, m in enumerate(tokens):
        lead, core, trail = _TOKEN.match(m.group()).groups()
        found = find_identifiers(core)
        nxt = tokens[i + 1].group() if i + 1 < len(tokens) else ""
        prefix = not found and re.fullmatch(r"(?i)doi|arxiv", core) and nxt
        if prefix:
            found = find_identifiers(f"{core}{trail} {nxt}")  # "doi: 10.1/x", "arXiv: 2004.11230"
        here = text[pos : m.start()]
        if found:
            if not lead and trail and not prefix:  # "2553 <link>; next" -> "2553; next"
                here = here.rstrip()
            kept.append(here + lead)
            at = len("".join(kept))
            ids += [(at, f) for f in found]
            if not prefix:
                kept.append(trail)
        else:
            kept.append(here + m.group())
        pos = m.end()
    kept.append(text[pos:])
    clean = "".join(kept)
    # the token after "doi:" / "arXiv:" was found with it: drop it too
    for at, ident in ids:
        bare = ident.split(":", 1)[1]
        if bare in clean[at:]:
            clean = clean[:at] + clean[at:].replace(bare, "", 1)
    return (clean.rstrip() if ids else clean), ids


# capital letters that NFKD does not turn into an ASCII letter
_NO_DECOMPOSITION = {"Ø": "O", "Ł": "L", "Æ": "A", "Œ": "O", "Đ": "D", "Þ": "T", "Ŋ": "N", "Ħ": "H"}


def _initial(name: str) -> str:
    """The first letter of a surname without accents, upper case (the last letter of a bibcode)."""
    first = _NO_DECOMPOSITION.get(name[:1].upper(), name[:1])
    folded = _unicode_normalize("NFKD", first).encode("ascii", "ignore").decode()
    return folded[:1].upper()


def is_database_note(segment: str) -> bool:
    """Whether a part of a reference text is a note of a database, not a cited paper.

    The part names a database whose own papers ``pylamda bib`` adds (LAMDA, EMAA,
    CHIANTI, CDMS, JPL), and without CHIANTI's "produced as part of / for the CHIANTI
    ..." notes it has no year and no "et al.". A part that also names HITRAN, ExoMol or
    BASECOL is not a note (pylamda has no papers of these). A part that names the NIST
    Atomic Spectra Database version 2.0 is always a note: its entry is the citation of
    the database (``"Fuhr, J.R., et al., 1999, \"NIST Atomic Spectra Database\" ver. 2.0"``);
    the rest of this citation, ``"March 1999. NIST Physical Reference Data"``, is a note too.
    CHIANTI's processing notes (``"K. Dere - minimum branching ratio = 1.00e-05 : 2017
    December 06"``, ``"File processed with wgfa_tidy by pryoung on 6-Mar-2019"``) are notes
    as well. In a part with a CHIANTI note, only a year makes it a paper: "et al." alone
    (``"comment: The A-values from Daw et al. are ..."``) names a paper cited elsewhere.

    * ``"CHIANTI 11.0.2: filename: ar_3.elvlc; Observed energies: ... NIST database"``,
      ``"comment: ...; produced as part of the ... 'CHIANTI' ... collaboration; Peter
      Young - 3-Jun-2006"``, ``"Ref: JPL"``, ``"Lamda file created with ProDiMo"``: notes;
    * ``"CDMS (Müller et al. 2005)"``, ``"CHIANTI 11.0.2: rates: Foster ..., 1994"``:
      papers.

    Parameters
    ----------
    segment : str
        One part of a reference text (:func:`split_segments`).

    Returns
    -------
    bool
        True for a database note.
    """
    if NIST_ASD_2.search(segment) or _NIST_PRD_NOTE.fullmatch(segment.strip()):
        return True
    if _CHIANTI_TOOL_NOTE.fullmatch(segment.strip()):
        return True
    if not _COVERED_DATABASE.search(segment) or _OTHER_DATABASE.search(segment):
        return False
    rest = _CHIANTI_NOTE.sub(" ", segment)
    if rest != segment:  # a CHIANTI comment: "et al." without a year names a paper cited elsewhere
        return not YEAR.search(rest)
    return not (YEAR.search(rest) or _ET_AL.search(rest))


def reference_segments(text: str, other_identifiers: list[str] | None = None) -> list[tuple[str, bool]]:
    """The papers of a reference text, each with whether an identifier names it.

    The text is split into papers (:func:`split_segments`) without its identifiers
    (DOIs, SciX/ADS links and bibcodes, arXiv IDs), so that a link does not change the
    parts or their lookup in the catalogue. Parts that are database notes
    (:func:`is_database_note`) are left out. A paper has an identifier if

    * the text cites one paper only and holds any identifier, or ``other_identifiers``
      is not empty;
    * a bibcode (in the text or in ``other_identifiers``) has the year and the initial
      of the first author of the paper: links appended at the end of the text count for
      the paper they name;
    * a DOI or arXiv ID follows the paper in the text (before the next paper).

    Parameters
    ----------
    text : str
        A reference text: the level reference or the text of a partner line.
    other_identifiers : list of str or None, optional
        Identifiers from other places that belong to the same reference (for the
        levels: comment lines and notes), as from
        :func:`~pylamda.references.find_identifiers`.

    Returns
    -------
    list of (str, bool)
        One entry per cited paper: the text of the paper (without identifiers) and
        whether it has an identifier. Empty if the text holds only identifiers
        or database notes.
    """
    clean, ids = _without_identifiers(text)
    others = list(other_identifiers or [])
    parts = split_segments(clean) if clean.strip(" ,;&+") else []
    parts = [seg for seg in parts if not is_database_note(seg)]
    if not ids and not others:
        return [(seg, False) for seg in parts]
    if len(parts) <= 1:
        return [(seg, True) for seg in parts]
    starts, cursor = [], 0
    for seg in parts:
        at = clean.find(seg, cursor)
        starts.append(max(at, cursor))
        cursor = starts[-1] + len(seg)
    bibcodes = {(b[8:12], b[-1:].upper()) for b in [i for _, i in ids] + others if b.startswith("bibcode:")}
    out = []
    for k, seg in enumerate(parts):
        end = starts[k + 1] if k + 1 < len(parts) else math.inf
        after = [i for at, i in ids if starts[k] <= at < end or (k == 0 and at < starts[0])]
        info = parse(seg)
        named = bool(info["year"] and info["first_author"]) and (
            (str(info["year"]), _initial(info["first_author"])) in bibcodes
        )
        has_id = named or any(not i.startswith("bibcode:") for i in after)
        if not info["year"] or not info["first_author"]:  # not parsed: any identifier after it
            has_id = bool(after)
        out.append((seg, has_id))
    return out


# an author list in the form "Surname, X.Y., Surname, X.Y., ..." at the end of a text, i.e.
# just before the year of the next citation ("Wiese, W.L., Smith, M.W., Glennon, B.M., 1966")
_AUTHOR_LIST_END = re.compile(rf"(?:\b{_UP}[\w'-]*(?:\s{_UP}[\w'-]*)?,\s?(?:{_UP}\.\s?-?)+,?\s*(?:(?:&|and)\s+)?)+$")


def _cut(between: str) -> int | None:
    """Where the text between two cited years splits: ``;`` or ``+``, else a comma before a
    capitalised word that is not a journal, else ``&`` or "and".

    The next citation can start with an author list "Surname, X.Y., Surname, X.Y., ...":
    a comma or "&" in it is no cut. If there is no cut before the list, the text splits
    where the list starts.
    """
    listed = _AUTHOR_LIST_END.search(between)
    limit = listed.start() if listed else len(between)
    for pattern in (r"[;+]", rf",\s(?={_UP}{_LOW})", r"&|\band\b"):
        for m in re.finditer(pattern, between):
            if pattern != r"[;+]" and m.start() >= limit:
                continue  # inside the author list of the next citation
            if pattern.startswith(",") and _JOURNAL.match(between, m.end()):
                continue
            return m.start()
    return limit if listed else None


# what follows an author name: et al., &, and, a comma, an initial, the year
_AFTER_AUTHOR = re.compile(rf"\s*(?:et\s+al|&|and\b|,|{_UP}\.|\(?(?:19|20)\d\d|$)")


def _author_names(head: str) -> list[str]:
    """Surnames in the text before the year; author-like ones (followed by et al., &, ...) first."""
    j = _JOURNAL.search(head)
    names_part = head[: j.start()] if j else head
    found = [
        m
        for m in _SURNAME.finditer(names_part)
        if not set(re.split(r"[-' ]", m.group().lower())) & _NOT_NAMES
        and len(m.group()) >= 3
        and not (_DATE.match(names_part, m.start()) or _DATE_AT_END.match(names_part, m.start()))  # "April 2010"
    ]
    authorish = [m.group() for m in found if _AFTER_AUTHOR.match(names_part, m.end())]
    if not authorish:
        return [m.group() for m in found]
    first = next(i for i, m in enumerate(found) if m.group() == authorish[0])
    # "Storzer Hollenbach 2000": a name directly before the author-like one is the first author
    while first > 0 and not names_part[found[first - 1].end() : found[first].start()].strip():
        first -= 1
    return [m.group() for m in found[first:]]


def parse(segment: str) -> dict:
    """First author, other authors, year, journal (bibstem), volume and page of one citation.

    The first author is the first name followed by "et al.", "&", "and", a comma, an
    initial or the year (so that "Coulomb-Born + recoupling (Faure 2014" gives Faure).
    Names can have letters outside ASCII (Müller). A month before a year is a date, not
    an author; the year of a date is the year only if the segment has no other year
    ("version April 2010 (Müller 2010" gives Müller 2010).
    The journal is the first one after the year, else the last one before it (a title
    can hold a journal word, "4He Atoms").
    """
    cited = _citation_years(segment)
    year_m = cited[0] if cited else None
    head = segment[: year_m.start()] if year_m else segment
    names = _author_names(head)
    out = {"first_author": names[0] if names else None, "authors": names[1:4]}
    out["year"] = int(year_m.group(1)) if year_m else None
    journals = list(_JOURNAL.finditer(segment))
    after = [j for j in journals if year_m and j.start() >= year_m.end()]
    jm = after[0] if after else (journals[-1] if journals else None)
    out["bibstem"] = JOURNALS[jm.group().lower()] if jm else None
    vp = None
    if jm:
        vp = re.search(r"(?:vol\.?\s*)?(\d{1,4})\s*[:,]?\s*(?:p\.?\s*)?([A-Z]?\d{1,6})", segment[jm.end() :])
    out["volume"], out["page"] = (vp.group(1), vp.group(2).lstrip("0") or "0") if vp else (None, None)
    return out


# ------------------------------------------------------------------- the catalogue
# the key of a lookup row whose text was reviewed as "not a reference" (status "skip")
_SKIP = "\x00skip"


@dataclass(frozen=True)
class CatalogueHit:
    """The result of a lookup.

    Attributes
    ----------
    key : str or None
        The catalogue key, or None if the text was reviewed and is not in SciX or is not
        a reference.
    bibcode, doi : str or None
        Identifiers of the paper.
    match : str
        How it was found: ``"place"``, ``"molecule"`` or ``"text"``.
    status : str
        ``"found"`` (a paper), ``"not in SciX"`` or ``"skip"`` (not a reference).
    """

    key: str | None
    bibcode: str | None
    doi: str | None
    match: str
    status: str = "found"


@dataclass
class Catalogue:
    """The shipped reference catalogue (:func:`load_catalogue`).

    Attributes
    ----------
    entries : dict
        Key -> ``{"bibcode", "doi", "reviewed"}``.
    rows : list of dict
        The lookup rows: database, molecule, file, role, partner, text (normalised), key,
        status.
    bibtex : dict of str to str
        Key -> BibTeX entry (from SciX).
    """

    entries: dict[str, dict] = field(default_factory=dict)
    rows: list[dict] = field(default_factory=list)
    bibtex: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._place: dict[tuple, dict] = {}
        self._molecule: dict[tuple, set] = {}
        self._text: dict[str, set] = {}
        for r in self.rows:
            key = _SKIP if r.get("status") == "skip" else r["key"]
            self._place[(r["file"], r["molecule"], r["role"], r["partner"], r["text"])] = {**r, "key": key}
            self._molecule.setdefault((r["molecule"], r["text"]), set()).add(key)
            self._text.setdefault(r["text"], set()).add(key)

    def _hit(self, key: str | None, match: str) -> CatalogueHit:
        if key == _SKIP:
            return CatalogueHit(None, None, None, match, "skip")
        if key is None:
            return CatalogueHit(None, None, None, match, "not in SciX")
        e = self.entries.get(key, {})
        return CatalogueHit(key, e.get("bibcode"), e.get("doi"), match)

    def find(
        self, text: str, *, molecule: str, file: str | None = None, role: str = "", partner: str | None = None
    ) -> CatalogueHit | None:
        """Look up one cited paper (a part of a reference text).

        Parameters
        ----------
        text : str
            The text of one citation (normalised here with :func:`normalise`).
        molecule : str
            The molecule of the file.
        file : str or None, optional
            The file name (without directories).
        role : str, optional
            ``"levels"`` or ``"collisions"``.
        partner : str or None, optional
            The partner by ID (``"p-H2"``).

        Returns
        -------
        CatalogueHit or None
            The hit, or None if the text is not in the catalogue (or names more than one
            paper there). A text reviewed as "not a reference" gives a hit with status
            ``"skip"`` at the same place or for the same molecule.
        """
        norm = normalise(text)
        row = self._place.get((file, molecule, role, partner, norm)) if file else None
        if row is not None:
            return self._hit(row["key"], "place")
        keys = self._molecule.get((molecule, norm), set())
        if len(keys) == 1:
            return self._hit(next(iter(keys)), "molecule")
        keys = self._text.get(norm, set())
        if len(keys) == 1 and not keys & {None, _SKIP}:  # by the text alone: only papers
            return self._hit(next(iter(keys)), "text")
        return None


def _entries_by_key(text: str) -> dict[str, str]:
    from .bib import entry_key, split_entries

    return {entry_key(e): e for e in split_entries(text)}


@lru_cache(maxsize=1)
def load_catalogue() -> Catalogue:
    """The catalogue shipped with pylamda (empty if the files are missing).

    Returns
    -------
    Catalogue
        Entries, lookup rows and BibTeX of ``pylamda/data/references.json`` and ``.bib``.
    """
    data = files("pylamda").joinpath("data")
    try:
        cat = json.loads(data.joinpath("references.json").read_text(encoding="utf-8"))
        bib = data.joinpath("references.bib").read_text(encoding="utf-8")
    except (FileNotFoundError, OSError):
        return Catalogue()
    return Catalogue(cat.get("entries", {}), cat.get("lookup", []), _entries_by_key(bib))
