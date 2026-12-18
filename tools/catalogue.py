"""Maintainer tool: build the reference catalogue (design document, section 10.1).

Not part of the installed package. Steps:

1. ``search``: collect the free-text references (level and partner references without
   a DOI, bibcode or arXiv ID) of LAMDA files, one item per cited paper; group equal
   texts of the same molecule (one decision per group); collect hints (the file's
   comments, the LAMDA molecule page, the EMAA species page); search SciX; score the
   candidates; pre-fill a ``proposal`` where the match is clear. All goes into a review
   file (JSON).
2. A person reviews each group and sets ``decision``:

   * ``"ok"``: the proposal is right;
   * a bibcode: this paper (also one that is not among the candidates);
   * ``"none"``: the paper is not in SciX;
   * ``"skip"``: the text is not a reference.

   ``show`` prints the review file; ``confirm --include-best`` sets ``"ok"`` for all best
   candidates (proposals) at once, after checking them with ``show --best``. ``confirm``
   alone only moves the groups with a decision to the section "decided".
3. ``merge``: the decided groups of other review files (``pylamda bib --search``, a
   user's contribution) are added to the maintainer review file
   ``tools/catalogue_review.json``. A group the file has already keeps its decision; a
   different decision is reported as a conflict, never overwritten.
4. ``build``: the decided groups become ``pylamda/data/references.json`` (entries and
   lookup rows) and ``references.bib`` (BibTeX from SciX). Keys stay the same across
   rebuilds. ``build`` writes the whole catalogue from the review file it is given:
   always build from ``tools/catalogue_review.json``, never from a partial review file.
   A failed SciX export is tried again; then the bibcodes of that request are exported
   one by one. A bibcode that SciX still does not export keeps its entry from the
   existing ``references.bib`` (a warning); without one, ``build`` stops, names each
   bibcode with the reason and writes nothing.

Usage::

    conda activate PYLAMDA        # SCIX_API_TOKEN set
    python tools/catalogue.py search --database prodimo data/CO_Lambda.dat -o review.json
    python tools/catalogue.py show review.json [--open | --best | --unclear]
    python tools/catalogue.py confirm review.json [--include-best]
    python tools/catalogue.py merge review.json --database prodimo   # into tools/catalogue_review.json
    python tools/catalogue.py build tools/catalogue_review.json
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from pylamda.bib import (
    SCIX_ABS,
    BibError,
    HttpClient,
    _set_field,
    _set_key,
    entry_field,
    entry_key,
    key_from_entry,
    scix_token,
    split_entries,
)
from pylamda.catalogue import JOURNALS, normalise, parse, split_segments  # noqa: F401 (used by the tests)
from pylamda.refsearch import (  # noqa: F401 (also used by the tests)
    BEST_MARGIN,
    BEST_MIN_SCORE,
    BEST_REASON,
    ELEMENTS,
    EMAA_URL,
    FIRST_PASS,
    LAMDA_URL,
    Group,
    Use,
    add_hints,
    ascii_fold,
    collect,
    file_hints,
    hint_matches,
    is_first_author,
    load,
    merge_review,
    name_forms,
    normalise_title,
    page_hints,
    page_names,
    propose,
    save,
    score,
    search,
    show,
    species_forms,
    title_match,
)

# ------------------------------------------------------------------- build
DATA_DIR = Path(__file__).parents[1] / "src" / "pylamda" / "data"
#: The maintainer review file: all decisions of the catalogue.
REVIEW_FILE = Path(__file__).parent / "catalogue_review.json"
CATALOGUE_VERSION = 1
#: Pause before a failed SciX export is tried again [s].
RETRY_PAUSE = 5.0


def build(groups: list[Group], client, out_dir: Path = DATA_DIR) -> tuple[int, int]:
    """Write ``references.json`` and ``references.bib`` from the decided groups.

    Returns the number of entries and of lookup rows. Keys of an existing
    ``references.json`` are kept for the same bibcode.
    """
    from datetime import date

    json_path, bib_path = out_dir / "references.json", out_dir / "references.bib"
    old_keys = {}
    if json_path.exists():
        old = json.loads(json_path.read_text(encoding="utf-8"))
        old_keys = {e["bibcode"]: k for k, e in old.get("entries", {}).items()}
    decided = [g for g in groups if g.decision]  # "skip" too: a lookup row with status "skip"
    bibcodes = sorted({g.bibcode for g in decided if g.bibcode})
    exported, failed = _export(client, bibcodes)
    old_bib = {}
    if failed and bib_path.exists():
        old_bib = {entry_key(e): e for e in split_entries(bib_path.read_text(encoding="utf-8"))}
    for b, why in failed.items():
        if old_keys.get(b) in old_bib:
            exported[b] = old_bib[old_keys[b]]
            print(f"catalogue.py: warning: {b}: SciX export failed ({why}); kept the entry {old_keys[b]} of the "
                  f"existing {bib_path.name}", file=sys.stderr)  # fmt: skip
    missing = {b: failed.get(b, "not in the export") for b in bibcodes if b not in exported}
    if missing:
        listed = ", ".join(f"{b} ({why})" for b, why in missing.items())
        raise SystemExit(f"catalogue.py: not found in SciX: {listed} (check the decisions; nothing written)")
    keys: dict[str, str] = {}
    used = set(old_keys.values()) & {old_keys.get(b) for b in bibcodes}
    for b in bibcodes:
        if b in old_keys:
            keys[b] = old_keys[b]
            continue
        base = key_from_entry(exported[b]) or re.sub(r"[^A-Za-z0-9]", "", b)
        key = base
        for suffix in "abcdefghijklmnopqrstuvwxyz":
            if key not in used:
                break
            key = base + suffix
        keys[b] = key
        used.add(key)
    entries, bib = {}, []
    for b in sorted(bibcodes, key=lambda b: keys[b]):
        e = _set_field(_set_key(exported[b], keys[b]), "adsurl", f"{SCIX_ABS}{b}")
        entries[keys[b]] = {"bibcode": b, "doi": entry_field(e, "doi"), "reviewed": True}
        bib.append(e)
    rows = []
    for g in decided:
        for u in g.uses:
            rows.append({
                "database": u.database, "molecule": g.molecule, "file": u.file, "role": u.role,
                "partner": u.partner, "text": g.normalised, "key": keys.get(g.bibcode) if g.bibcode else None,
                "status": "found" if g.bibcode else ("skip" if g.decision == "skip" else "not in SciX"),
            })  # fmt: skip
    rows.sort(key=lambda r: (r["database"], r["file"], r["role"], r["partner"] or "", r["text"]))
    catalogue = {
        "description": "Reviewed free-text references of LAMDA files (pylamda design document, section 10.1). "
        "entries: key -> bibcode, DOI. lookup: one row per place a reference text occurs (text normalised: "
        "lower case, punctuation as blanks); key null = reviewed, not in SciX (status 'not in SciX') or not a "
        "reference (status 'skip'). Built by tools/catalogue.py.",
        "version": CATALOGUE_VERSION,
        "updated": date.today().isoformat(),
        "entries": entries,
        "lookup": rows,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(catalogue, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    head = "% Reviewed references of LAMDA files (pylamda reference catalogue); BibTeX from SciX.\n"
    bib_path.write_text(head + "\n" + "\n\n".join(bib) + "\n", encoding="utf-8")
    return len(entries), len(rows)


def _http_status(exc: BibError) -> int | None:
    """The HTTP status of a failed SciX request (None: no answer, e.g. a network error)."""
    m = re.search(r"HTTP (\d{3})", str(exc))
    return int(m.group(1)) if m else None


# answers that concern the request as a whole (token, rate limit), not one of its bibcodes
_NOT_PER_BIBCODE = {401, 403, 429}


def _export_once_more(client, bibcodes: list[str]) -> str:
    """The SciX export of the bibcodes, tried a second time after a pause if it fails (not for HTTP 401)."""
    try:
        return client.scix_export(bibcodes)
    except BibError as exc:
        if _http_status(exc) == 401:
            raise
        time.sleep(RETRY_PAUSE)
        return client.scix_export(bibcodes)


def _export(client, bibcodes: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """BibTeX of the bibcodes from SciX: (bibcode -> entry, bibcode -> why its export failed).

    The bibcodes go in requests of 200. A request that fails twice (SciX sometimes
    answers HTTP 404 for one bibcode it knows, 1999MNRAS.306..473L) is split: its
    bibcodes are exported one by one, so that one bibcode does not stop the others.
    An error that is not about the bibcodes (no answer, HTTP 401, 403, 429) is raised.
    """
    exported: dict[str, str] = {}
    failed: dict[str, str] = {}
    for i in range(0, len(bibcodes), 200):
        batch = bibcodes[i : i + 200]
        try:
            texts = [_export_once_more(client, batch)]
        except BibError as exc:
            status = _http_status(exc)
            if status is None or status in _NOT_PER_BIBCODE:
                raise
            if len(batch) == 1:
                failed[batch[0]] = f"HTTP {status}"
                continue
            texts = []
            for b in batch:
                try:
                    texts.append(_export_once_more(client, [b]))
                except BibError as exc1:
                    if _http_status(exc1) is None or _http_status(exc1) in _NOT_PER_BIBCODE:
                        raise
                    failed[b] = f"HTTP {_http_status(exc1)}"
        for text in texts:
            for e in split_entries(text):
                exported[entry_key(e)] = e
    return exported, failed


def _outcome(g: Group) -> str | None:
    """What a decision means: the bibcode, ``"none"`` or ``"skip"`` (None if not decided)."""
    return g.bibcode or (g.decision if g.decision in ("none", "skip") else None)


@dataclass
class MergeReport:
    """What :func:`merge` did (group keys)."""

    added: list[str] = field(default_factory=list)  # new groups
    decided: list[str] = field(default_factory=list)  # known groups without a decision, now decided
    known: list[str] = field(default_factory=list)  # known groups with the same decision (uses added)
    conflicts: list[str] = field(default_factory=list)  # known groups with another decision (kept)
    open: list[str] = field(default_factory=list)  # groups without a decision (not merged)


def merge(incoming: list[Group], target: list[Group], database: str | None = None) -> MergeReport:
    """Add the decided groups of ``incoming`` to ``target`` (changed in place).

    Parameters
    ----------
    incoming : list of Group
        The groups of another review file.
    target : list of Group
        The groups of the maintainer review file.
    database : str or None, optional
        Database label for the uses of the incoming groups (``"prodimo"``; the IDs are
        relabelled too). Default: as they are (``pylamda bib --search`` writes ``"user"``).

    Returns
    -------
    MergeReport
        The groups added, decided, known and in conflict, and those left out (no decision).
    """
    report = MergeReport()
    by_key = {g.key: g for g in target}
    for g in incoming:
        outcome = _outcome(g)
        if outcome is None:
            report.open.append(g.key)
            continue
        uses = [copy.deepcopy(u) for u in g.uses]
        if database:
            for u in uses:
                u.id = database + u.id[u.id.index("/") :] if "/" in u.id else u.id
                u.database = database
        t = by_key.get(g.key)
        if t is None:
            new = copy.deepcopy(g)
            new.uses, new.decision = uses, outcome  # "ok" becomes the bibcode: no proposal needed
            target.append(new)
            by_key[g.key] = new
            report.added.append(g.key)
            continue
        if _outcome(t) is None:
            t.decision = outcome
            report.decided.append(g.key)
        elif _outcome(t) == outcome:
            report.known.append(g.key)
        else:
            report.conflicts.append(g.key)
            continue
        t.uses += [u for u in uses if u.id not in {x.id for x in t.uses}]
        if g.comment and not t.comment:
            t.comment = g.comment
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="catalogue.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("search", help="collect the free-text references, hints and SciX candidates")
    s.add_argument("files", nargs="+")
    s.add_argument("--database", required=True, help="lamda, emaa, prodimo, ...")
    s.add_argument("-o", "--output", required=True, help="review file (JSON); decisions in it are kept")
    s.add_argument("--lamda-page", help="LAMDA molecule page to use (default: guessed from the molecule)")
    s.add_argument("--no-hints", action="store_true", help="do not read the LAMDA/EMAA pages")
    s.add_argument(
        "--cache-dir",
        default=str(Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "pylamda" / "catalogue"),
        help="cache of the database pages",
    )
    v = sub.add_parser("show", help="show a review file")
    v.add_argument("review")
    which = v.add_mutually_exclusive_group()
    which.add_argument("--open", action="store_true", help="only groups without a decision")
    which.add_argument("--best", action="store_true", help="only the best candidates (proposals) without a decision")
    which.add_argument("--unclear", action="store_true", help="only groups without a proposal and a decision")
    which.add_argument("--first-pass", action="store_true", help="only the proposals and skips of a first pass")
    c = sub.add_parser(
        "confirm", help='move the groups with a decision to "decided"; --include-best: accept the best candidates'
    )
    c.add_argument("review")
    c.add_argument(
        "--include-best", action="store_true", help='set decision "ok" for every best candidate without a decision'
    )
    m = sub.add_parser("merge", help="add the decided groups of review files to the maintainer review file")
    m.add_argument("reviews", nargs="+", metavar="REVIEW")
    m.add_argument("--into", default=str(REVIEW_FILE), help="default: tools/catalogue_review.json")
    m.add_argument("--database", help="database label of the merged uses, e.g. prodimo (default: as in REVIEW)")
    m.add_argument("--dry-run", action="store_true", help="report only; write nothing")
    bld = sub.add_parser("build", help="write references.json and references.bib from the decided groups")
    bld.add_argument("review")
    bld.add_argument("--out-dir", default=str(DATA_DIR), help="default: src/pylamda/data")
    args = parser.parse_args(argv)

    if args.command == "show":
        only = next((k for k in ("open", "best", "unclear", "first_pass") if getattr(args, k)), None)
        show(load(Path(args.review)), only)
        return 0
    if args.command == "confirm":
        groups = load(Path(args.review))
        best = [g for g in groups if g.proposal and not g.decision]
        if args.include_best:
            for g in best:
                g.decision = "ok"
        save(groups, Path(args.review))  # the groups with a decision move to "decided"
        decided = sum(1 for g in groups if g.decision)
        if args.include_best:
            print(f"{len(best)} best candidates confirmed; {decided} groups decided", file=sys.stderr)
        else:
            print(f"{decided} groups decided; {len(best)} best candidates without a decision "
                  "(check them with show --best, accept them with --include-best)", file=sys.stderr)  # fmt: skip
        return 0

    if args.command == "merge":
        into = Path(args.into)
        target = load(into)
        report = MergeReport()
        for path in args.reviews:
            r = merge(load(Path(path)), target, args.database)
            for name in ("added", "decided", "known", "conflicts", "open"):
                getattr(report, name).extend(getattr(r, name))
        for key in report.conflicts:
            print(f"catalogue.py: conflict: {key}: another decision in {into}; kept (change it there)", file=sys.stderr)
        if not args.dry_run:
            save(target, into)
        what = "would be merged" if args.dry_run else f"merged into {into}"
        print(
            f"{len(report.added)} added, {len(report.decided)} decided, {len(report.known)} known, "
            f"{len(report.conflicts)} conflicts, {len(report.open)} without a decision (left out); {what}",
            file=sys.stderr,
        )
        if (report.added or report.decided or report.known) and not args.dry_run:
            print(f"next: python tools/catalogue.py build {into}", file=sys.stderr)
        return 1 if report.conflicts else 0

    token = scix_token()
    if args.command == "build":
        if not token:
            print("catalogue.py: needs a SciX API token (SCIX_API_TOKEN)", file=sys.stderr)
            return 1
        groups = load(Path(args.review))
        open_ = sum(1 for g in groups if not g.decision)
        try:
            n_entries, n_rows = build(groups, HttpClient(token), Path(args.out_dir))
        except BibError as exc:
            print(f"catalogue.py: {exc} (nothing written)", file=sys.stderr)
            return 1
        print(f"{n_entries} entries, {n_rows} lookup rows written to {args.out_dir}; {open_} groups still open",
              file=sys.stderr)  # fmt: skip
        return 0

    if not token:
        print("catalogue.py: needs a SciX API token (SCIX_API_TOKEN)", file=sys.stderr)
        return 1
    out = Path(args.output)
    groups, datas = collect(args.files, args.database)
    if not args.no_hints:
        add_hints(groups, datas, args.database, args.lamda_page, Path(args.cache_dir))
    search(groups, HttpClient(token))
    merged = merge_review(groups, out)
    n_prop = sum(1 for g in groups if g.proposal)
    print(f"{len(groups)} groups searched ({n_prop} with a proposal), {len(merged)} in {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
