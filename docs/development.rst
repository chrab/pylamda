Development
===========

Environment
-----------

The development environment holds the dependencies of the code, the tests and the
documentation. You can use pixi, pip or conda.

**With pixi** (recommended):

.. code-block:: bash

   pixi install        # the environment in .pixi/, from pixi.lock
   pixi task list      # the tasks: test, lint, format, docs, build

The environment ``fortran`` (Linux and macOS) has also ``gfortran``, for the Fortran
test: ``pixi run -e fortran test``. The default environment has no compiler: the test
uses a ``gfortran`` of the system if there is one on the ``PATH``, and is skipped otherwise.

pixi installs pylamda itself in editable mode and the ``dev`` extra. The configuration
is in the ``[tool.pixi.*]`` tables of ``pyproject.toml``; ``pixi.lock`` holds the exact
versions. Run a command in the environment with ``pixi run`` (e.g. ``pixi run pylamda
check FILE``) or open a shell in it with ``pixi shell``.

**With pip** (a virtual environment; CI uses the same ``dev`` extra):

.. code-block:: bash

   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"

pip cannot install ``gfortran``. Install it with your system package manager (for
example ``apt install gfortran``) if you want to run the Fortran test.

**With conda** (``environment.yml``, includes ``gfortran``):

.. code-block:: bash

   conda env create -f environment.yml
   conda activate PYLAMDA
   pip install --no-deps -e .

``--no-deps`` makes pip install only the link to the source, so conda keeps all
dependencies. Do not use ``pip install -e ".[dev]"`` in the conda environment: pip then
installs a second copy of packages that conda already has.

The build backend is hatchling. The sdist holds only what pip needs to build and
install pylamda (``src/pylamda``, ``README.md``, ``LICENSE``, ``pyproject.toml``); the
tests, the documentation, ``tools/`` and the VS Code extension are not in it.

Commands
--------

With pixi:

.. code-block:: bash

   pixi run test                                   # tests (extra pytest options are passed on)
   pixi run test --cov                             # tests with a coverage report
   pixi run lint                                   # formatting and linting check, as CI
   pixi run format                                 # format and fix lint issues
   pixi run docs                                   # documentation (warnings are errors)
   pixi run build                                  # sdist and wheel in dist/

In an activated environment (venv or conda), or inside ``pixi shell``:

.. code-block:: bash

   pytest                                          # tests
   pytest --cov                                    # tests with a coverage report
   pytest --cov --cov-report=html                  # coverage as HTML in htmlcov/
   pytest --corpus /path/to/lamda_files            # also the round trip on real files
   ruff format . && ruff check .                   # formatting and linting
   sphinx-build -W -b html docs docs/_build/html   # documentation (warnings are errors)

``--corpus`` takes a directory (all its ``.dat``, ``.radex`` and ``.txt`` files), a
file, or a quoted glob pattern (``--corpus "data/*Lambda*.dat"``), and can be repeated.

``pytest --online`` also runs the tests that use SciX and doi.org; SciX needs
``SCIX_API_TOKEN`` or the file ``~/.config/pylamda/scix_token``.

Coverage uses pytest-cov. The settings are in ``[tool.coverage.*]`` of
``pyproject.toml``: branch coverage of the package ``pylamda``, with the missing lines
in the report. The ``tools/`` scripts are not measured.

Tests that need ``gfortran`` (a RADEX-style Fortran read of a written file) are skipped
if it is not on the ``PATH``.

Layout
------

.. code-block:: text

   src/pylamda/
     model.py        LamdaData, CollisionSet, SourceMap; partner IDs and names
     reader.py       read(): positional reader, collects issues, fills the SourceMap
     writer.py       write(): normalised layout
     verify.py       verify(): the checks L, R, C, F, P (plus the reader's S issues)
     summary.py      info(): the compact summary of a file (pylamda info)
     compare.py      compare(), match_levels(), critical_density()
     bib.py          bibtex(): BibTeX export, SciX and doi.org, token, cache
     catalogue.py    the reference catalogue: text parsing, lookup
     refsearch.py    SciX search for free-text references (bib --search, the tool)
     fix.py          fix(), patch(), add_reference(): normalised and patch mode
     combine.py      add_partner(), drop_partner()
     data/           database_refs.bib (database papers); references.json/.bib (catalogue)
   tools/
     catalogue.py    maintainer tool: builds the reference catalogue
     catalogue_review.json   the reviewed corpus
     issues.py       Issue, the check codes (CODES), LamdaReadError, NotLamdaError
     formula.py      formula mass of a molecule name (check P04)
     references.py   identifiers in reference texts (DOIs, bibcodes, arXiv IDs)
     cli.py          the command line (check, info, compare, bib, fix, add-partner, drop-partner, scale-partner)
   tests/
     data/           real LAMDA and EMAA files used as fixtures
     helpers.py      make_lamda() for small synthetic files (no issue with the defaults)
   docs/             Sphinx documentation; design.md is the design document

Conventions
-----------

- Type annotations everywhere; NumPy-style docstrings for all public functions, with
  units in square brackets.
- ruff for formatting and linting, line length 120.
- Tests for every new function and every issue code. A new code goes into
  ``issues.CODES`` and ``docs/checks.rst`` (a test checks this).
- The documentation must build with ``sphinx-build -W``, as on Read the Docs.

The reference catalogue (maintainers)
-------------------------------------

``tools/catalogue.py`` (not installed) builds the catalogue of free-text references
(design, section 10.1). It needs the SciX token (``SCIX_API_TOKEN``).

.. code-block:: bash

   python tools/catalogue.py search --database prodimo data/*Lambda*.dat -o review.json
   python tools/catalogue.py show review.json --open          # what still needs a decision
   python tools/catalogue.py show review.json --best          # the best candidates (proposals)
   python tools/catalogue.py confirm review.json --include-best  # accept all best candidates

``search`` groups equal texts of the same molecule, collects hints (the file's comments,
the LAMDA molecule page, the EMAA species page; pages cached in
``~/.cache/pylamda/catalogue``), searches SciX by first author and year (and by
co-authors, the names in any order, species and journal/volume/page, with the year after the
cited one too), and pre-fills a proposal where a hint names the paper or volume and page
match (not for a title about an ion of another element). The reviewer sets
``decision`` per group: ``"ok"`` (the proposal), a bibcode, ``"none"`` or ``"skip"``.
Running ``search`` again keeps the decisions and adds new uses.

Releases
--------

``.github/workflows/publish.yml`` publishes a release. Set the version in
``pyproject.toml``, run ``pixi run version-sync`` (it gives the VS Code extension in
``vscode/`` the same version; skip it for a pre-release), commit, then push a tag with the
same version:

.. code-block:: bash

   git tag v0.1.0b4
   git push origin v0.1.0b4

The workflow builds the package and uploads it to TestPyPI. Check the release there, for
example in a new virtual environment (the dependencies come from PyPI):

.. code-block:: bash

   pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ pylamda==0.1.0b4

Then approve the job ``pypi`` in the workflow run ("Review deployments"). It uploads the
same files to PyPI. Both uploads use Trusted Publishing.

Continuous integration
----------------------

GitHub Actions (``.github/workflows/tests.yml``) runs ruff, the tests on Python 3.11 to
3.14 with a coverage report, and the documentation build. A separate job (Python 3.12)
runs py-cov-action/python-coverage-comment-action: on ``main`` it stores the coverage
badge on the branch ``python-coverage-comment-action-data`` (used in the README); on
pull requests it posts the coverage as a comment. Read the Docs builds the
documentation from ``.readthedocs.yaml`` with the versions pinned in ``docs/requirements.txt``.
