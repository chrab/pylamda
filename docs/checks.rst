Checks
======

:func:`pylamda.verify` and ``pylamda check`` report every deviation from the `LAMDA
standard <https://home.strw.leidenuniv.nl/~moldata/molformat.html>`_ as an issue with a
code, a severity and a message, as ruff does for Python code.

.. code-block:: python

   import pylamda

   for issue in pylamda.verify("co.dat"):
       print(issue)
   # line 95: C04 warning: partner "CO + H2" (ID 1 = H2): H2 together with p-H2/o-H2: some codes count H2 collisions twice

Each issue has:

- ``code`` and ``severity`` (``error``, ``warning`` or ``info``);
- ``line``: the line in the file (for an issue about several rows, the first one);
- ``count``: the number of rows, levels or lines affected. A check of many rows gives
  one issue per block or section, with the first example, not one issue per row;
- ``fixable``: whether ``pylamda fix`` (step 5 of the design) can remove it.

Options:

- ``select`` / ``ignore`` take code prefixes: ``"C"`` (all C codes), ``"C0"``, ``"C02"``.
- ``physics``: the P checks are off by default; ``physics=True`` runs them,
  ``select=["P"]`` (or single P codes) too, and ``physics=False`` never runs them.
- ``error_on`` raises codes to ``error``, for example ``["C02"]`` for ProDiMo's files,
  which must have no C02 issue.

S: structure
------------

The reader (:func:`pylamda.read`) finds these while it reads the file.

=========  ========  =========================================================================
code       severity  issue
=========  ========  =========================================================================
``S01``    error     file shorter than its counts require (the reader stops)
``S02``    error     level or transition numbers not 1..N in order
``S03``    warning   data after the last declared block (more blocks than NPART)
``S04``    warning   more values on a line than declared (NTEMP)
``S05``    error     text line without ``!`` between blocks (read as data by Fortran)
``S06``    error     number that Fortran cannot read (``1,0e-10``), or a partner line without the ID
``S07``    error     level or radiative-transition row with fewer values than required
=========  ========  =========================================================================

L: levels
---------

=========  ===============  ==============================================================
code       severity         issue
=========  ===============  ==============================================================
``L01``    warning          energies not in increasing order
``L02``    error / info     weight g <= 0 or not finite (error); not an integer (info)
``L03``    warning          two levels with the same E, g and quanta
``L04``    info             quanta empty or not unique
``L05``    info             the lowest level has E ≠ 0
=========  ===============  ==============================================================

R: radiative transitions
------------------------

=========  ========  =========================================================================
code       severity  issue
=========  ========  =========================================================================
``R01``    error     upper or lower level outside 1..NLEV, or upper = lower
``R02``    error     E(up) <= E(low)
``R03``    error     Einstein A <= 0 or not finite
``R04``    warning   frequency missing, or not (E_up − E_low) · c
``R05``    warning   E_up [K] missing, or not E(up) · hc/k
``R06``    error     the same (up, low) twice
=========  ========  =========================================================================

R04 and R05 compare the columns with the values computed from the level energies. The
tolerance is ``rtol`` (default 1e-4, relative) plus the rounding of the numbers as
written in the file: half a unit of the last digit of the column value and of the
energies. A frequency of a hyperfine line computed from energies with six decimals is
therefore not reported. An energy of exactly 0 counts as exact.

C: collisions
-------------

=========  ========  =========================================================================
code       severity  issue
=========  ========  =========================================================================
``C01``    error     partner ID not in 1..7
``C02``    warning   the partner text names another standard partner than the ID
``C03``    error     the same partner ID twice
``C04``    warning   H2 together with p-H2 or o-H2 (counted twice by some codes)
``C05``    error     temperatures not strictly increasing, or <= 0
``C06``    error     rate < 0 or not finite
``C07``    info      rate row that is 0 at all temperatures
``C08``    warning   E(up) < E(low) in a rate row (wrong order, or an excitation rate)
``C09``    error     the same (up, low) twice in one block
``C10``    error     upper or lower level outside 1..NLEV, or upper = lower
``C11``    warning   the partner text names a partner outside the standard (read by its ID)
``C12``    warning   the partner text names He, the ID is H2, and the text says "scaled"
``C13``    info      the partner text says the rates are scaled
=========  ========  =========================================================================

pylamda reads every block by its partner ID, as RADEX does. ProDiMo reads the name in
the partner text first. If the two disagree (C02), the codes use different rates. EMAA's
partners p-H2O, o-H2O and CO are not in the standard and reuse the IDs 2, 3 and 5 (C11,
and C03 if the file also has p-H2 or o-H2).

C12 is a special case of C02. Some files give rates for H2 that were scaled from He
rates (by about 1.37, the ratio of the reduced masses), but keep the He name:
``1 SO2 + He ! rates (Green 1995 ApJS) scaled *1.39``. The ID (1 = H2) is probably
right and the name is wrong. C12 reports such a line instead of C02 if the name is He,
the ID is 1, 2 or 3, and the text says "scaled", "scaling" or gives a factor such as
``*1.39`` or ``x1.4``.

C13 is an info: the partner text, or the comment line just before the partner line
(``!COLLISIONS BETWEEN ! scaled from HF-He ...``), says "scaled", "scaling" or "from
H2" (also "from p-H2", ...). The message quotes the matched text, with a factor that follows it, e.g.
``"scaled (*1.37)"``; check the reference for the details. :func:`pylamda.scale_partner`
can scale rates of one partner to another one, or back (:doc:`combining`).
C13 was the physics check P02 until 2026-11-23; it is a check of the partner text, so it
runs by default.

F: references
-------------

=========  ========  =========================================================================
code       severity  issue
=========  ========  =========================================================================
``F01``    warning   no reference for the levels and lines
``F02``    warning   partner without a reference
``F03``    info      cited paper without a DOI, bibcode or arXiv ID (free text only)
=========  ========  =========================================================================

The reference of the levels and lines can be on line 2, on the NLEV or NLIN line and
in the comment lines around them, in another comment line or in the notes. F01 reports
a file where none of these holds a DOI, a link, a bibcode, an arXiv ID, "et al.", a
year or a database name (CDMS, JPL, NIST, …).

F03 checks the references at fixed places (:doc:`references`, "What is collected"):
line 1, line 2 and the NLEV line with its comment lines (the levels), the NLIN line with
its comment lines (the radiative transitions) and the partner lines. A file without a
reference for the radiative transitions gets no issue: the levels reference covers
them. Free text in other comment lines and in the notes is not checked.

F03 looks at each cited paper of a reference text: the text is split into papers, one
per year (``Johnson et al. (1987) ...; Pequignot & Aldrovandi (1976) ...``). Only a DOI,
a bibcode (also in a SciX or ADS link) or an arXiv ID counts as an identifier; a link to
a homepage (``https://physics.nist.gov/...``) does not. A paper has an identifier if

- the text cites one paper only and holds an identifier (for the levels: also one in a
  comment line or the notes; the radiative transitions need their own);
- a bibcode in the text has the year and the initial of the first author of the paper,
  wherever it is: ``pylamda fix --add-refs`` appends the links at the end of the text;
- a DOI or arXiv ID follows the paper, before the next paper; after a paper whose first
  author or year is not recognised, any identifier there counts.

The first author is the first name before the year that looks like an author (followed
by "et al.", "&", a comma, an initial or the year), also with letters outside ASCII
(``Müller``, ``Øvergaard``, ``Gómez-Pérez``). A month before a year is a date, not an
author, and the year of a date is not the year of the citation if the text has another
one: ``rotation spectrum from CDMS, version April 2010 (Müller 2010, A&A 514, L6)`` is
Müller 2010. A first part with only a date and no author (``CDMS, version April 2010
(entry 013503``) belongs to the paper after it.

A part that is only a note of a database is not a paper. It names a database whose own
papers ``pylamda bib`` adds (LAMDA, EMAA, CHIANTI, CDMS, JPL, NIST ASD 2.0), and has
no year and no "et al." after CHIANTI's own notes are removed ("produced as part of the
Arcetri/Cambridge/NRL 'CHIANTI' … collaboration; Peter Young - 3-Jun-2006", "Produced
for the CHIANTI database v.8 by …, 2013 Jun 23"). Examples: ``spectroscopy from CDMS``,
``Ref: JPL``, ``CHIANTI 11.0.2: filename: ar_3.elvlc; Observed energies: … NIST
database``. A part that names the NIST Atomic Spectra Database version 2.0 is always a
note, also with its year and "et al." (``Fuhr, J.R., et al., 1999, "NIST Atomic Spectra
Database" ver. 2.0``), and so is the rest of this citation (``March 1999. NIST Physical
Reference Data``). CHIANTI's processing notes are notes too (``K. Dere - minimum
branching ratio = 1.00e-05 : 2017 December 06``, ``File processed with wgfa_tidy by
pryoung on 6-Mar-2019``). In a part with a CHIANTI note, only a year makes it a paper: an
"et al." alone (``comment: The A-values from Daw et al. are …``) names a paper that is
cited elsewhere. A part that also names HITRAN, ExoMol or BASECOL is a paper.
``CHIANTI 11.0.2: rates: Foster …, 1994, ADNDT 58, 227`` is a paper too.

F03, ``pylamda bib`` (the free-text list), ``pylamda bib --search`` and ``pylamda fix
--add-refs`` use the same papers (:func:`pylamda.bib.reference_papers`).

Line 1 can hold a reference for the whole file, after the header label:
``!MOLECULE - you have to cite Bruderer et al. (2015, A&A 575, A94)``. F03 checks it
like the other references (line 1); a link for it goes on line 1 (``--ref file=ID``,
``--add-refs``). If the NLEV line and line 2 have no reference, this one counts for the
levels and lines too.

F03 reports the papers without an identifier that are not in the reference catalogue
(:doc:`references`; ``--no-catalogue`` leaves the catalogue out). If some papers of a
text have one, the message names the others: ``1 of 2 papers only as free text: 'Faure
2012'``. For the levels, the catalogue is asked with the papers of line 2 and the NLEV
line; for the radiative transitions, with those of the NLIN line.

A check that DOIs and bibcodes resolve (F04, ``--online``) follows.

P: physics heuristics
---------------------

The P checks are off by default (decided 2026-11-23): they can give false alarms, and
P01 fits every rate row, which is slow on large files (a 80 MB rovibrational file: about
6 s). Run them with ``physics=True`` (``pylamda check --physics``) or by selecting them
(``select=["P"]``, ``--select P``). Their severity is ``info``.

=========  ========  =========================================================================
code       severity  issue
=========  ========  =========================================================================
``P01``    info      rate row that behaves like an excitation rate
``P03``    info      rate outside the plausible range
``P04``    info      mass differs from the formula mass of the molecule
=========  ========  =========================================================================

``P01``
   An excitation rate falls like exp(−ΔE/kT) at T ≪ ΔE/k, so ln k against 1/T has the
   slope −ΔE/k. P01 fits this slope over the temperatures below ΔE/2k (at least two)
   and reports rows whose slope is between 2/3 and 3/2 of −ΔE/k. A row that is labelled
   with the wrong levels has another ΔE and may not be found.
``P03``
   A rate above 1e-8 cm³ s⁻¹ for a neutral partner, 1e-7 for H+, or 1e-4 for
   electrons (:data:`pylamda.verify.P03_MAX_RATE`).
``P04``
   The molecule name is read as a formula (``13CO``, ``C18O``, ``o-H3O+``, ``A-CH3OH``)
   and its mass compared with the file's mass (tolerance 0.5 Da). Names that do not
   read as a formula are not checked.
