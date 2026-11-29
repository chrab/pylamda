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
- **Checks with pylamda** on open and on save: all pylamda check codes (S, L, R, C, F, P) appear
  in the Problems panel at their lines. Command: *LAMDA: Check with pylamda*.
- **Status bar**: `CO · 41 lev · 40 lin · 4 partners`.

The outline works without pylamda. It is tolerant: it also gives a useful result for a
file that is being edited or that breaks the standard. The checks come only from pylamda.

## File detection

A file is a LAMDA file if its first line is `!MOLECULE`, if its name matches
`*lamda*.dat` or `*lambda*.dat` (any case), or if it ends with `.lamda`.
For other names, use *Change Language Mode* → *LAMDA*, or `files.associations`.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `lamda.pylamda.enable` | `true` | Run pylamda on open and on save. |
| `lamda.pylamda.path` | `pylamda` | The `pylamda` executable, or a Python interpreter (run as `python -m pylamda`). |
| `lamda.pylamda.args` | `[]` | Extra arguments for `pylamda check`, e.g. `["--physics"]`. |
| `lamda.outline.maxRows` | `200` | Rows listed one by one in the outline. |

With conda, set the full path, e.g. `~/miniforge3/envs/PYLAMDA/bin/pylamda`.

## Development

```bash
cd vscode
npm install
npm test                                  # compile and run the unit tests
LAMDA_TEST_DIRS=/path/to/data npm test    # also scan all LAMDA files in these directories
```

Open the `vscode` folder in VS Code and press `F5` to start an Extension Development Host.
Build a package with `npx @vscode/vsce package` and install it with
`code --install-extension lamda-0.1.0.vsix`.

Code layout:

- `src/scanner.ts`: tolerant scanner (no `vscode` import, unit-tested);
- `src/outline.ts`: outline tree and folding ranges (no `vscode` import, unit-tested);
- `src/diagnostics.ts`: runs `pylamda check --format json`;
- `src/extension.ts`: registers the providers;
- `syntaxes/lamda.tmLanguage.json`: TextMate grammar.
