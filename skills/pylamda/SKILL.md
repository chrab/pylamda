---
name: pylamda
description: Use when reading, writing, checking, comparing, fixing or changing LAMDA / RADEX molecular data files (.dat in the Leiden Atomic and Molecular Database format - levels, Einstein A, collision rates), for example adding, dropping or scaling a collision partner, finding format errors, comparing two versions, or getting BibTeX for their references.
---

# pylamda

Python package and CLI for files in the LAMDA format. It follows the standard strictly:
collision partners are identified **by their ID only**, and deviations are reported as
issues with codes, never silently interpreted. It reads LAMDA, EMAA, ProDiMo and its own
layout.

## Before anything else

```bash
pylamda --version              # `info` needs 0.2.2 or newer
pylamda info co.dat            # molecule, levels, lines, partners (transitions, T range), source
```

Install: `pip install pylamda`. Run `info` first: it shows which partners a file
really has before you change anything.

## Partners

| ID | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| name | H2 | p-H2 | o-H2 | e | H | He | H+ |

Commands take the name (`e`, `p-H2`, `oH2`, `para-H2`, ...) and map it to the ID. "H2"
in a request is ambiguous: many files (e.g. LAMDA `co.dat`) have **p-H2 and o-H2** but no
H2 (ID 1). Check with `pylamda info` and ask which blocks are meant.

## CLI

| Task | Command |
| --- | --- |
| Summary | `pylamda info *.dat` (`--format json\|csv`) |
| Check against the standard | `pylamda check a.dat b.dat` (exit 0 ok, 1 errors, 2 unreadable); `--statistics`, `--format json`, `--physics` (slow), `--list-codes` |
| Compare two files | `pylamda compare old.dat new.dat` (exit 1 if they differ); `--rtol 0.3` lists only big changes; `--format json` for every detail |
| Fix unambiguous issues | `pylamda fix in.dat --dry-run` (show diff), then `-o out.dat` or `--in-place` (only changed lines) |
| Add a partner from another file | `pylamda add-partner target.dat source.dat e -o target+e.dat` (`--replace` if target has it) |
| Remove a partner | `pylamda drop-partner in.dat He -o out.dat` |
| Scale a partner's rates | `pylamda scale-partner co.dat p-H2 1.2 -o out.dat` (`FACTOR` can be `1/1.37`); the reference text stays as it was unless `--reference TEXT` is given (a note line records the factor) |
| Scale two partners | one partner per call, the second on the first's output: `pylamda scale-partner co.dat p-H2 1.2 -o tmp.dat && pylamda scale-partner tmp.dat o-H2 1.2 -o out.dat` |
| Scaled copy as another partner | `pylamda scale-partner in.dat He FACTOR --to H2 --keep -o out.dat` (keeps He, adds H2; take the factor from the user, e.g. the reduced-mass factor 1.37 for He -> H2) |
| References as BibTeX | `pylamda bib *.dat -o refs.bib` (offline); `--online` needs a SciX token (`SCIX_API_TOKEN`) |

Issue codes: `S` structure, `L` levels, `R` radiative lines, `C` collisions, `F`
references, `P` physics heuristics. `pylamda check --list-codes` explains each one.

## Python API

```python
import pylamda

data = pylamda.read("co.dat")                  # LamdaData; reader issues in data.issues
issues = pylamda.verify(data)                  # list[Issue]: code, severity, message, line
new, rec = pylamda.scale_partner(data, "p-H2", 1.2)
target, source = pylamda.read("oatom.dat"), pylamda.read("o_chianti.dat")
new, rec = pylamda.add_partner(target, source, "e")   # rec: level_map, n_transitions, max_energy_difference
new, rec = pylamda.drop_partner(data, "He")
fixed, records = pylamda.fix(data)             # unambiguous fixes, records say what changed
diff = pylamda.compare("old.dat", "new.dat")
pylamda.write(new, "out.dat")                  # normalised layout
```

`LamdaData`: `molecule`, `mass`, `level_energy` [cm-1], `level_g`, `level_quanta`,
`line_up`/`line_low` (1-based), `line_a` [s-1], `line_freq` [GHz], `line_eup` [K],
`collisions` (list of `CollisionSet`: `partner_id`, `temperatures` [K], `up`, `low`,
`rates` [cm3 s-1], shape (ncol, ntemp)), `notes`. Also `pylamda.critical_density`,
`pylamda.info`, `pylamda.bibtex`, `pylamda.partner_name`.

## Rules

- Never overwrite the user's file unless asked: write a new file (`-o`); `--in-place`
  only on request.
- `-o` and the API `write` produce the **normalised layout** (all columns reformatted,
  partner lines rewritten, a `!NOTES` block); a text diff against the original is noisy,
  use `pylamda compare`. `fix --in-place` and `scale-partner` keep the original layout.
- Do not "repair" a file by hand edits or guesses (e.g. reading a partner from its text
  instead of its ID). Report the issues from `check`, show `fix --dry-run`, let the user
  decide.
- `add-partner` copies rates only for transitions between levels that match (quanta,
  else energy within `--atol`, default 0.1 cm-1). Report how many were added and the
  largest energy difference. A source with more levels (e.g. CHIANTI) adds only part of
  its rates; its temperature grid stays its own.
- Files downloaded with astrolinedata (`ald`) have `.json`/`.kv` metadata next to the
  `.dat`. For them `ald add-partner target.dat source.dat e` (writes
  `target+e.dat` with `.json`/`.kv`; `-o`, `--match`, `--atol`, `--replace`) keeps the
  metadata; `pylamda add-partner` writes only the `.dat`.

Documentation: <https://pylamda.readthedocs.io>
