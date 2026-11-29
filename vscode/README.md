# LAMDA files for VS Code

Support for files in the [LAMDA format](https://home.strw.leidenuniv.nl/~moldata/molformat.html)
(Leiden Atomic and Molecular Database), as used by RADEX and ProDiMo.

## Features

- **Outline** (Outline view, breadcrumbs, `Ctrl+Shift+O`):
  molecule, weight, levels, radiative transitions, collision partners (ID, standard name,
  number of transitions and temperatures, partner text) and the notes at the end.
  Levels and transitions are listed one by one up to `lamda.outline.maxRows` (default 200);
  above that, they are grouped by 100.
- **Folding** of each block; the header comment and the count stay visible.
- **Sticky scroll** shows the column header (e.g. `!TRANS+ UP+ LOW+ COLLRATES`) and the
  partner line while you scroll through the rows.
- **Syntax highlighting**: header comments, comments, partner lines, numbers, and the
  `! pylamda ... fix:` notes.
- **Hover**:
  - on the upper or lower level of a radiative transition or a rate row: the level energy
    (cm⁻¹ and K), the weight and the quantum numbers;
  - on a rate value: its temperature and the collision partner;
  - on a frequency or E_u: the value computed from the level energies;
  - on a partner ID: the standard partner name.
- **Go to definition** (`F12`, `Ctrl+click`) on a level number in a transition or rate row:
  jumps to the level row.
- **Inlay hints**: the standard partner name after the ID of a partner line (`2 p-H2`), and
  optionally the temperature before each rate value.
- **Checks with pylamda** while typing (after a short pause), on open and on save: all pylamda
  check codes (S, L, R, C, F, P) appear in the Problems panel at their lines. The text in the
  editor is checked, also when it is not saved (`pylamda check --stdin-filename`; an older
  pylamda without this option checks the saved file). Command: *LAMDA: Check with pylamda*.
- **Reference search** (right click → *Search reference in SciX*, or the light bulb on F03):
  select a citation such as `Flower (2001)` (or nothing: the whole reference of the line).
  `pylamda ref-search` asks the pylamda reference catalogue first, then SciX. Pick a paper,
  then: insert its SciX link after the citation (undo with `Ctrl+Z`), open it, or copy the
  bibcode or DOI. The SciX search needs the SciX API token (`SCIX_API_TOKEN` or
  `~/.config/pylamda/scix_token`, see the pylamda documentation); the catalogue does not.
- **Status bar**: `CO · 41 lev · 40 lin · 4 partners`.

The outline works without pylamda. It is tolerant: it also gives a useful result for a
file that is being edited or that breaks the standard. The checks come only from pylamda.

## File detection

A file is a LAMDA file if its first line is `!MOLECULE` (or `!ION`, `!ATOM`), if its name matches
`*lamda*.dat` or `*lambda*.dat` (any case), or if it ends with `.lamda`.
For other names, use *Change Language Mode* → *LAMDA*, or `files.associations`.

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `lamda.pylamda.enable` | `true` | Check LAMDA files with pylamda. |
| `lamda.pylamda.path` | `pylamda` | The `pylamda` executable, or a Python interpreter (run as `python -m pylamda`). |
| `lamda.pylamda.args` | `[]` | Extra arguments for `pylamda check`, e.g. `["--physics"]`. |
| `lamda.pylamda.run` | `onType` | `onType`: check the editor text after a pause in typing; `onSave`: only on open and save. |
| `lamda.pylamda.delay` | `800` | Pause in typing (ms) before the check. |
| `lamda.pylamda.maxLinesOnType` | `100000` | Larger files are checked only on open and on save. |
| `lamda.inlayHints.partnerNames` | `true` | Partner name after the ID of a partner line. |
| `lamda.inlayHints.temperatures` | `false` | Temperature before each rate value. |
| `lamda.outline.maxRows` | `200` | Rows listed one by one in the outline. |

With conda, set the full path, e.g. `~/miniforge3/envs/PYLAMDA/bin/pylamda`.

## Development

```bash
cd vscode
npm install
npm test                                  # compile and run the unit tests
LAMDA_TEST_DIRS=/path/to/prodimo/data npm test  # also scan the LAMDA files there (recursively)
```

Open the `vscode` folder in VS Code and press `F5` to start an Extension Development Host.
Build a package with `npx @vscode/vsce package` and install it with
`code --install-extension lamda-0.1.0.vsix`.

Code layout:

- `src/scanner.ts`: tolerant scanner (no `vscode` import, unit-tested);
- `src/outline.ts`: outline tree and folding ranges (no `vscode` import, unit-tested);
- `src/locate.ts`: what is at a position (no `vscode` import, unit-tested);
- `src/info.ts`: hover texts and inlay hints (no `vscode` import, unit-tested);
- `src/diagnostics.ts`: runs `pylamda check --format json --stdin-filename`;
- `src/references.ts` (unit-tested) and `src/refcommand.ts`: the reference search;
- `src/pylamda.ts`: how pylamda is run (settings);
- `src/extension.ts`: registers the providers;
- `syntaxes/lamda.tmLanguage.json`: TextMate grammar.
