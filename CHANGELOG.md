# Changelog

The changes of the Python package `pylamda`. The VS Code extension has its own changelog
in [vscode/CHANGELOG.md](vscode/CHANGELOG.md).

## Unreleased

## 0.2.4 (2026-12-18)

### Fixed

- Reference texts: a month before a year is a date, not the first author
  ("version April 2010 (Müller 2010, A&A 514, L6)" is Müller 2010, not April 2010).
- Reference texts: surnames with letters outside ASCII (Müller, Øvergaard, Gómez-Pérez)
  are recognised as authors, so that a bibcode with their initial counts for them (F03).
- `pylamda fix --ref` / `--add-refs`: an identifier that no cited paper takes at the end
  of the text is inserted after the paper it names. If no paper takes it there either,
  `pylamda fix` warns that F03 remains instead of reporting it as fixed
  (`FixRecord.warning`).

## 0.2.3 (2026-12-15)

### Added

- Claude skill `skills/pylamda/SKILL.md` for using pylamda from Claude Code in other
  projects (link the folder into `~/.claude/skills/`).

## 0.2.2 (2026-12-14)

### Added

- `pylamda bib --search` shows its progress (database pages, SciX search of each cited
  paper) on standard error.
- The NIST Atomic Spectra Database version 2.0 (Martin et al. 1999, `Martin1999`) is a
  database entry: `pylamda bib` adds it if a file names it, and the database note is not
  searched as a paper.
- `pylamda bib`: a comment above each entry (not for the database papers) names the
  files that cite it; also `BibEntry.files`.

### Changed

- Reference catalogue: the reviewed references of the ProDiMo S, CN, Ar III and Ne III
  files.

### Fixed

- CHIANTI's processing notes (`K. Dere - minimum branching ratio = … : 2017 December 06`,
  `File processed with wgfa_tidy by …`) and CHIANTI comments that name a paper only with
  "et al." are database notes, not papers: F03 does not report them, and `bib --search`
  does not search them.

## 0.2.1 (2026-12-03)

### Added

- `pylamda info` and `pylamda.info()`: a compact summary of LAMDA files (molecule,
  levels, radiative transitions, collision partners, origin). One file on several lines,
  several files on one line each; `--format json` and `csv`. Files that are not LAMDA
  files are skipped.

### Changed

- Built with hatchling instead of poetry-core. The sdist holds only the package source,
  the README and the license.
- Development uses pixi (`pixi run test`, `lint`, `format`, `docs`, `build`).
- The documentation also provides `llms.txt` and `llms-full.txt`.

### Removed

- The extra `plot` (matplotlib): no code used it yet. It comes back with the plots of
  comparisons.

## 0.2.0 (2026-12-01)

### Added

- `pylamda scale-partner` and `scale_partner`: scale the rates of a collision partner
  (e.g. back from H2 to He); the layout of the file is kept.
- `pylamda check --stdin-filename`: check text from standard input (used by editors).
- `pylamda check --skip-non-lamda`; files that are not LAMDA files are reported and no
  longer read to the end.
- `pylamda fix` takes several files, has `--refs-only`, and `--add-refs` is split into
  `--add-refs` and `--add-refs-from`.
- References are read at fixed places: line 1 (for the whole file), line 2, the level and
  transition count lines with the comment lines around them, and the partner lines. The
  new role "lines" holds the reference of the radiative transitions; a missing one gives
  no issue.
- BibTeX export: the CHIANTI, CDMS and JPL catalogue papers, and the CHIANTI
  acknowledgement.
- Reference catalogue: the reviewed ProDiMo references, and "skip" decisions.

### Changed

- The physics checks are off by default (`pylamda check --physics` turns them on);
  `pylamda check` is faster.
- `pylamda bib --search` only searches (writes the review file, no BibTeX).
- SciX search: co-authors and the year after the cited one are searched; refereed papers
  score higher; swapped authors and wrong pages are found; ADNDT and JPCRD are known
  journals. The review file is sorted in sections (proposal, best candidate, unclear,
  decided), and decisions are made per cited paper.
- The LAMDA papers are added only for files from LAMDA or of unknown origin.
- Rate coefficients are written in exponential notation with the same number of digits.
- Shorter messages of C13, the collision checks and the `compare` summary (all ratios as
  B/A); `compare` shows the transition number and file line of added and removed
  transitions.
- The "rates are scaled" hint moved from P02 to C13; it also finds "scaled (by 1.38)" and
  scaling notes on the line before the partner line.

### Fixed

- A citation is no longer split inside its author list.
- The bibcode of a SciX/ADS link followed by punctuation is read correctly.
- The molecule line is split on any whitespace.
- Files whose level count is followed by more numbers are rejected as not LAMDA files.
- The dry-run diff of files with CRLF line ends.

## 0.1.0 (2026-11-20)

First release on PyPI: read, check, compare, fix and combine LAMDA files, and export
their references as BibTeX.

0.1.0b2 and 0.1.0b3 (2026-11-19) were test releases on TestPyPI.
