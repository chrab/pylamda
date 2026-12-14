Command line
============

``pylamda`` (or ``python -m pylamda``) has eight commands: ``check``, ``info``, ``compare``, ``bib``, ``fix``, ``add-partner``, ``drop-partner`` and ``scale-partner``.

pylamda check
-------------

.. code-block:: text

   pylamda check [options] FILE [FILE ...]

Checks LAMDA files against the standard and prints the issues (see :doc:`checks`):

.. code-block:: text

   $ pylamda check data/CH+_Lambda.dat
   data/CH+_Lambda.dat:6: F03 info: the levels and lines have a reference only as free text (no DOI, bibcode or SciX/ADS link, not in the reference catalogue): '...' 
   data/CH+_Lambda.dat:8: L04 info: 16 of 16 levels without quanta
   data/CH+_Lambda.dat:33: R04 warning: frequency differs from the level energies beyond rounding and rtol 0.0001 in 9 lines; ...
   data/CH+_Lambda.dat:45: C02 warning: partner "CH+ + e" (ID 1 = H2): the name says e (read as H2, ProDiMo reads e)
   data/CH+_Lambda.dat:45: C04 warning: partner "CH+ + e" (ID 1 = H2): H2 together with p-H2: some codes count H2 collisions twice
   data/CH+_Lambda.dat:46: S05 error: comment line without '!' before the number of collisional transitions of collision block 1: 'NUMBER OF COLL TRANS'
   ...
   Found 12 issues (2 errors, 4 warnings, 6 infos) in 1 file.

Options:

``--select CODES``
   Report only these codes: comma-separated prefixes (``C``, ``C0``, ``C02``); can be
   repeated.
``--ignore CODES``
   Do not report these codes.
``--error-on CODES``
   Report these codes as errors, e.g. ``--select C02 --error-on C02`` in a CI job for
   ProDiMo's files.
``--physics``
   Also run the physics heuristics P01-P04 (off by default; slow on large files).
   ``--select P`` (or single P codes) runs them too.
``--no-physics``
   Never run the physics heuristics, even with ``--select P``.
``--rtol X``
   Relative tolerance of R04 and R05, on top of the rounding (default 1e-4).
``--format text|json``
   Output format. JSON is a list with one entry per file: ``path``, ``readable``,
   ``error`` and ``issues``.
``--stdin-filename PATH``
   Read the file from standard input and use ``PATH`` as its name, in the messages and
   for the reference catalogue (F03). Editors use it to check text that is not saved
   (``pylamda check --format json --stdin-filename CO.dat < CO.dat``). The file name ``-``
   also reads standard input (with the name ``-`` if this option is not given).
``--statistics``
   Show the number of issues and files per code instead of each issue.
``--list-codes``
   List all check codes with their severity and description.
``--no-catalogue``
   F03: do not use the reference catalogue.
``--skip-non-lamda``
   Leave out files that are not LAMDA files (see below); the summary gives their number.

Exit codes:

- 0: no issue of severity ``error``;
- 1: at least one error;
- 2: at least one file cannot be read (or opened), or is not a LAMDA file.

In text output, the issues of each file are printed as soon as the file is checked; the
summary line follows at the end. JSON and ``--statistics`` are printed after the last
file.

A file whose header does not read is reported with one line, not with its structure
issues, and the rest of it is not read (see :doc:`usage`, "Not a LAMDA file"):

.. code-block:: text

   $ pylamda check data/*.dat
   ...
   data/ATOM_Al.dat: not a LAMDA file: line 1: the molecule name '30' is a number
   data/DustChem.dat: not a LAMDA file: line 2: cannot read the molecular weight from '============'
   Found 633 issues (155 errors, 237 warnings, 241 infos) in 184 files; 70 not LAMDA files; 1 not readable.

With ``--format json``, such a file has ``"readable": false`` and ``"error": "not a LAMDA
file: <reason>"``.

``--skip-non-lamda`` leaves such files out: they give no output line and no JSON entry,
they are not counted as checked files, and they do not change the exit code. The summary
gives their number, so that nothing disappears without notice. Files that are LAMDA
files but cannot be read after the header ("not readable"), and files that cannot be
opened, are still reported (exit code 2):

.. code-block:: text

   $ pylamda check --skip-non-lamda data/*.dat
   ...
   Found 379 issues (60 errors, 153 warnings, 166 infos) in 105 files; 71 non-LAMDA files skipped.

pylamda info
------------

.. code-block:: text

   pylamda info [--format text|json|csv] FILE [FILE ...]

A compact summary of each file:

- the molecule, with the molecular weight in brackets;
- the levels: number, lowest and highest energy [K];
- the radiative transitions: number, shortest and longest wavelength (from the frequency
  column, or from the level energies where it is empty), and the highest upper-level
  energy if it is below the highest level;
- each collision partner: name, number of transitions, number of temperatures,
  temperature range, and ``complete`` if the block has all N(N-1)/2 level pairs;
- the origin: the ``!SOURCE:`` line, or ``UNKNOWN`` if the file has none; the dataset
  DOI (EMAA) if there is one.

One file is shown on several lines:

.. code-block:: console

   $ pylamda info hco+.dat
   hco+.dat
     molecule  HCO+ (29)
     levels    22 (0-988 K)
     lines     21 (160 um - 3.36 mm)
     partners  p-H2 (231, 9 T: 10-200 K, complete)
               o-H2 (231, 9 T: 10-200 K, complete)
     source    LAMDA https://home.strw.leidenuniv.nl/~moldata/datafiles/hco+.dat (...)

Several files are shown on one line each, in aligned columns. The origin is then one
word: the database on the ``!SOURCE:`` line (``LAMDA``, ``CHIANTI``, ...), ``other`` for
another ``!SOURCE:`` line, or ``UNKNOWN``.

.. code-block:: console

   $ pylamda info hco+.dat cs.dat NeII_Chianti_Lamda_plusH.dat
   hco+.dat                      HCO+ (29)    22 lev (0-988 K)    21 lin (160 um - 3.36 mm)  LAMDA    p-H2 (231, 10-200 K, complete), o-H2 (231, 10-200 K, complete)
   cs.dat                        CS (44.1)    31 lev (0-1092 K)   30 lin (205 um - 6.12 mm)  LAMDA    p-H2 (435, 5.1-306 K), o-H2 (435, 5.1-306 K)
   NeII_Chianti_Lamda_plusH.dat  Ne+ (20.18)  3 lev (0-312283 K)  3 lin (46.1 nm - 12.8 um)  CHIANTI  e (3, 10-30000 K, complete), H+ (1, 5000-30000 K), H (1, 2-10000 K)

Files that are not LAMDA files are skipped; their number is given at the end (on
standard error). A LAMDA file that cannot be read is named on standard error.

``--format json``
   A list with one object per file (all values, partners as objects).
``--format csv``
   A table with one row per file: energies in K, wavelengths in µm, the partners as text.

Exit codes:

- 0: done;
- 2: a LAMDA file cannot be read, or a file cannot be opened.

In Python, :func:`pylamda.info` returns the summary (:class:`pylamda.Info`):

.. code-block:: python

   import pylamda

   info = pylamda.info("hco+.dat")
   print(info)                  # several lines
   print(info.line())           # one line
   info.partners[0].complete    # True

pylamda compare
---------------

.. code-block:: text

   pylamda compare [options] A B

Compares two LAMDA files and prints what differs from A to B (see :doc:`comparing`), or
``no differences``.

Options:

``--match auto|quanta|energy|index``
   How levels are matched (default ``auto``).
``--rtol X``
   Relative change that counts in the exact comparison (default 1e-6).
``--atol X``
   Energy tolerance [cm⁻¹] for matching levels by energy (default 1e-3).
``--limit X``
   Relative change that counts on the union grid, per level and per E_up range
   (default 0.1).
``--format text|json``
   Output format.
``--max-items N``
   How many items of a list are named before "..." (default 5).

Exit codes, as ``diff``:

- 0: no differences;
- 1: differences;
- 2: a file cannot be read (or opened).

pylamda bib
-----------

.. code-block:: text

   pylamda bib [options] FILE [FILE ...]

Writes the references of LAMDA files as BibTeX (see :doc:`references`). Warnings and
the references without an identifier go to standard error.

Options:

``-o FILE``, ``--output FILE``
   The ``.bib`` file (default: standard output).
``--online``
   Resolve the identifiers with SciX (needs the API token) and doi.org.
``--scix-token-file FILE``
   File with the SciX API token (default: ``SCIX_API_TOKEN``, then
   ``~/.config/pylamda/scix_token``).
``--no-database-refs``
   Leave out the database papers (LAMDA, EMAA, CHIANTI, CDMS, JPL, NIST ASD 2.0).
``--keys FILE``
   JSON file identifier → key; read and updated, so that keys stay the same.
``--no-cache``
   Do not use the cache of resolved references.
``--no-catalogue``
   Do not look up free-text references in the reference catalogue.
``--search``
   Only search SciX for free-text references not in the catalogue (needs the token). The
   candidates go into the review file; no BibTeX is written. Not with ``-o``,
   ``--online`` or ``--keys`` (exit code 2).
``--review FILE``
   The review file of ``--search`` (default ``references_review.json``); decisions in it
   are kept.
``--no-hints``
   ``--search``: do not read the LAMDA/EMAA molecule pages.

``--search`` shows its progress on standard error: the database page it reads and the
cited paper it searches in SciX (``SciX search 3/37: CO: Yang et al. (2010)``). In a
terminal this is one status line that changes; otherwise one line per step.

Exit codes:

- 0: done;
- 1: online resolution or the search failed (e.g. SciX rejected the token, or no token);
- 2: a file cannot be read (the others are still exported or searched), or ``--search``
  with ``-o``, ``--online`` or ``--keys``.

pylamda fix
-----------

.. code-block:: text

   pylamda fix FILE... (-o OUT | --in-place | --dry-run) [options]

Fixes LAMDA files, one after the other (see :doc:`fixing`). The fixes made go to
standard error, followed by the fixable issues that remain and the option each one
needs. With several files, each message starts with the file name, and a summary
follows (changed, unchanged, not fixed). A file that cannot be read or fixed does not
stop the others; the exit code is then 2. A file that is not a LAMDA file is skipped
(no error): with several files, one line names them all. ``-o`` and ``--ref`` take
one FILE only. ``--in-place`` does not write a file that has nothing to fix, and
``--dry-run`` shows no diff for it.

Output (one is required):

``-o OUT``
   Write the fixed file to OUT, in the normalised layout (``--patch``: patch mode).
``--in-place``
   Change FILE itself, in patch mode (``--normalise``: normalised layout).
``--dry-run``
   Show the changes of patch mode as a unified diff; write nothing.

Fixes:

``--trust id|name``
   C02/C12: correct the partner name (``id``) or the ID (``name``).
``--inverted swap|chianti|balance``
   C08: rate rows with E(up) < E(low).
``--extra-blocks include|comment``
   S03: count extra blocks in, or comment them out.
``--recompute``
   R04/R05: also replace frequencies and E_up values that differ from the energies.
``--ref TARGET=ID``
   Append a DOI, bibcode or arXiv ID to a reference (TARGET: ``file`` for line 1,
   ``levels`` (NLEV line), ``lines`` (NLIN line), ``dataset`` or a partner); repeatable.
``--add-refs``
   Append the SciX links of all free-text references from the reference catalogue.
``--add-refs-from REVIEW``
   The same, from the decisions in a review file (``pylamda bib --search``). Use only
   one of ``--add-refs`` and ``--add-refs-from``.
``--refs-only``
   Make only the reference fixes (``--ref``, ``--add-refs``, ``--add-refs-from``), none
   of the fixes made by default. Not with ``--trust``, ``--inverted``, ``--recompute``
   or ``--extra-blocks``.
``--no-sort``
   L01: do not sort the levels.
``--no-missing-columns``
   R04/R05: do not compute missing frequencies and E_up values.

Exit codes:

- 0: done;
- 2: the file cannot be read, or a fix cannot be applied.

pylamda add-partner, pylamda drop-partner
-----------------------------------------

.. code-block:: text

   pylamda add-partner TARGET SOURCE PARTNER -o OUT [--match M] [--atol X] [--rtol-e X]
                       [--replace] [--block N] [--source-label TEXT]
   pylamda drop-partner FILE PARTNER -o OUT [--block N]

See :doc:`combining`. Both write the normalised layout to a new file (``OUT`` must not be
an input file) and print the note line. Exit codes: 0 done, 2 an error (file not
readable, partner missing or ambiguous, levels that do not fit).

pylamda scale-partner
---------------------

.. code-block:: text

   pylamda scale-partner FILE PARTNER FACTOR (-o OUT | --in-place) [--to NAME] [--keep]
                         [--block N] [--replace] [--reference TEXT] [--digits N] [--normalise]

Multiply the collision rates of one partner by ``FACTOR`` (a number or a fraction
``a/b``, e.g. ``1/1.37``). See :doc:`combining`. Keeps the layout of ``FILE``: only the
partner line and the rates of the block change, and a note line is added at the end.
``--normalise``, ``--keep`` and ``--replace`` write the normalised layout. Writes a new
file (``-o OUT``, not ``FILE``) or changes ``FILE`` (``--in-place``), prints the warnings
and the note line, and then the C issues of the result (``pylamda check --select C``). Exit codes: 0 done, 2 an error
(file not readable, partner missing or ambiguous, factor not > 0, partner exists
already).
