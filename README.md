# pylamda

[![PyPI](https://img.shields.io/pypi/v/pylamda)](https://pypi.org/project/pylamda/)
[![Tests](https://img.shields.io/github/actions/workflow/status/chrab/pylamda/tests.yml?branch=main&label=tests)](https://github.com/chrab/pylamda/actions/workflows/tests.yml)
[![Python](https://img.shields.io/pypi/pyversions/pylamda)](https://pypi.org/project/pylamda/)
[![Documentation](https://img.shields.io/readthedocs/pylamda)](https://pylamda.readthedocs.io/)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/chrab/pylamda/python-coverage-comment-action-data/endpoint.json)](https://github.com/chrab/pylamda/tree/python-coverage-comment-action-data)
[![License](https://img.shields.io/pypi/l/pylamda)](https://github.com/chrab/pylamda/blob/main/LICENSE)

Python toolkit for working with spectral line data in the LAMDA format (the
[Leiden Atomic and Molecular Database](https://home.strw.leidenuniv.nl/~moldata/)).

**Documentation:** <https://pylamda.readthedocs.io/>

## Main features

- reading, writing and manipulating LAMDA files e.g.

  - add/remove collision partners,
  - rescale collision rates

- a compact summary of LAMDA files (`pylamda info`)

- validating LAMDA files e.g.

  - do they follow the LAMDA standard,
  - are the levels sorted,
  - number of partners consistent with the number of partner data blocks

- bibliography support

  - search for free-text references and add SciX link
  - extract BibTeX entries for all references in a LAMDA file
  - package includes reference databse

pylamda follows the [LAMDA standard](https://home.strw.leidenuniv.nl/~moldata/molformat.html) strictly: collision partners are identified by their ID only, and deviations are reported as issues, never silently interpreted.

## Usage

pylamda includes a command-line interface (CLI) and a Python API.

## Python API

```python
import pylamda

data = pylamda.read("co.dat")
for issue in pylamda.verify(data):  # all checks (see docs/checks.rst)
    print(issue)
pylamda.write(data, "co_normalised.dat")
```

### Command-line interface

```bash
pylamda info data/*.dat             # one summary line per file
pylamda check data/*.dat            # exit code 1 if there are errors
pylamda check --statistics data/*.dat
pylamda compare old.dat new.dat     # exit code 1 if they differ
pylamda bib data/*.dat -o refs.bib --online   # SciX needs SCIX_API_TOKEN
pylamda fix in.dat --in-place --trust id      # only the changed lines
pylamda add-partner o.dat o_chianti.dat e -o o_with_e.dat
```

## Installation

pylamda is published on [PyPI](https://pypi.org/project/pylamda/). You can install it with pip:

```bash
pip install pylamda
```

If you want to install the development version from source, you can clone the repository and install it with pip (or pixi):

```bash
pip install .                 # numpy and requests
pip install -e ".[dev]"       # development: tests, ruff, Sphinx
```

## VS code extension

There is also a VS code extension for LAMDA files that provides syntax highlighting and linting. It uses the `pylamda check` command to report issues in the editor (i.e. a pylamda installation is required).

It is available on the [Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=chrab.lamda) and also on [open-vsx](https://open-vsx.org/extension/chrab/lamda).
