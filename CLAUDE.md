# pylamda

Python toolkit for files in the LAMDA format (Leiden Atomic and Molecular Database):
read, write, verify, compare, combine, fix, and export references as BibTeX.

**Read `docs/design.md` first.** It holds the scope, the data model, the check codes, the
decisions (section 13) and the implementation steps (section 14).

## Guiding rule

Follow the LAMDA standard strictly (<https://home.strw.leidenuniv.nl/~moldata/molformat.html>):

- collision partners are identified by their ID (1–7) only;
- deviations are reported as issues, never silently interpreted.

## Environment and commands

- pixi (preferred): `pixi install`, then `pixi run test`, `lint`, `format`, `docs`,
  `build` (`[tool.pixi.*]` in `pyproject.toml`, `pixi.lock`; editable pylamda, the `dev`
  extra). gfortran only in the environment `fortran`: `pixi run -e fortran test`.
  Node.js 22 only in the environment `vscode` (no Python): `pixi run vscode-test`,
  `pixi run vscode-package` (VS Code extension in `vscode/`, see its CONTRIBUTING.md).
- Version: set only in `pyproject.toml`; `pixi run version-sync` (`tools/version_sync.py`)
  copies it into `vscode/package.json` and `package-lock.json`. `tests/test_version_sync.py`
  fails if they differ (skipped for a Python pre-release, which the Marketplace refuses).
- conda environment: `PYLAMDA`, defined in `environment.yml` (Python 3.12; numpy,
  requests, pytest, ruff, gfortran, python-build, Sphinx and extensions).
  pylamda itself is installed with `pip install --no-deps -e .`, so that conda keeps all
  dependencies. Never run `pip install -e ".[dev]"` in the conda environment: pip then
  installs a second copy of packages that conda already has (for example ruff).
- Without conda: a venv and `pip install -e ".[dev]"` (also used by CI). Only `gfortran`
  is missing there; the test that needs it is skipped.
- Supported Python: ≥ 3.11.
- Packaging: hatchling. The sdist holds only `src/pylamda`, `README.md`, `LICENSE` (and
  `pyproject.toml`): no tests, docs, tools or `vscode/`.
- Dependencies: numpy and requests. Extra: `dev`. Keep `environment.yml` in line
  with the dependencies and the `dev` extra in `pyproject.toml`.

```bash
pixi run test           # or, in the conda env PYLAMDA: pytest
pixi run test --cov     # with coverage
pixi run lint           # ruff format --check . && ruff check .
pixi run docs           # sphinx-build -W -b html docs docs/_build/html
```

## Code style

- Type annotations everywhere; NumPy-style docstrings for all public functions.
- ruff for formatting and linting, line length 120 (set in `pyproject.toml`).
- Tests for every new function and every issue code (pytest, synthetic files).

## Changelog

`CHANGELOG.md` lists the changes of the Python package. Changes of the reference
catalogue (`tools/catalogue_review.json`, `src/pylamda/data/references.*`, e.g. merged
review decisions) do not go into it.

## Claude skill

`skills/pylamda/SKILL.md` tells Claude how to *use* pylamda in other projects (link the
folder into `~/.claude/skills/`). Update it when a CLI command, option or public function
that it names changes. It is not part of the sdist.
