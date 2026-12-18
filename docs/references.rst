References and BibTeX
=====================

:func:`pylamda.bibtex` and ``pylamda bib`` write the references of LAMDA files as one
BibTeX file.

.. code-block:: bash

   pylamda bib data/*.dat -o lamda_refs.bib            # offline
   pylamda bib data/*.dat -o lamda_refs.bib --online   # resolved with SciX and doi.org

.. code-block:: python

   import pylamda

   result = pylamda.bibtex(["co.dat", "hco+.dat"], online=True)
   result.write("lamda_refs.bib")
   result.free_text        # references without an identifier (not in the file)

What is collected
-----------------

From each file (:func:`pylamda.collect_references`):

- the dataset DOI (EMAA: ``-- EMAA_DATASET_DOI:`` on line 2);
- the reference for the whole file on line 1, after the header label, when it looks like
  a reference (``!MOLECULE - you have to cite Bruderer et al. (2015, A&A 575, A94)``);
- the reference of the levels: line 2 after the molecule name when it looks like a
  reference ("et al.", a year or a database name, as in ``CN v=0 from constants of
  Klisch et al. 1995``), and the text after the number on the NLEV line (EMAA:
  ``14 - ROTATION - Ref: ...``, or ``41 ! from CDMS 2005``) and in the comment lines
  just before and after it;
- the reference of the radiative transitions: the text after the number on the NLIN
  line and in the comment lines just before and after it (``!TRANS + UP + LOW + ... !
  A-values: ...``);
- the reference of each collision partner (the text after the partner name);
- identifiers in comment lines, on line 2 and in the notes.

At these places it does not matter whether the text is a comment (after ``!``). In
the comment lines around the counts, the standard label (``!NUMBER OF ENERGY LEVELS``,
``!TRANS + UP + LOW + ...``) is removed first; the reference is the text after a second
``!``, else a part in parentheses that looks like a reference
(``!NUMBER OF ENERGY LEVELS (source HITRAN 1996)``). Free text in other comment lines
and in the notes is not used for now.

In these texts pylamda looks for DOIs (``https://doi.org/10...``, ``doi:10...``,
``10....``), ADS/SciX bibcodes (``https://scixplorer.org/abs/<bibcode>``, ADS links, or
the bibcode alone) and arXiv IDs (``arXiv:2004.11230``). Every identifier gives one
entry; entries of the same paper (same bibcode or DOI) are merged. A comment above each
entry says what it is cited for (``% CO: collision rates with p-H2``) and, below that,
in which files (``% file: CO_Lambda.dat``, ``% files: CO_Lambda.dat, 13CO_Lambda.dat``).
The database papers have no file comment: they are cited by many files.

References given only as free text ("Flower (2001)") are looked up in the reference
catalogue (below). Those not in it are not guessed: they are listed on standard error
(``pylamda bib``) or in :attr:`BibResult.free_text <pylamda.bib.BibResult.free_text>`.
This is decided for each cited paper, as in F03: a text with a DOI for one paper can
still list another paper as free text.

The reference catalogue
-----------------------

pylamda ships a catalogue of reviewed free-text references
(``pylamda/data/references.json`` and ``references.bib``, :mod:`pylamda.catalogue`). It
was built from the free-text references of LAMDA, EMAA and ProDiMo files: each match of
a text to a SciX record was confirmed by a person. ``pylamda bib`` uses it without
asking and without network or token; such entries are marked "(pylamda reference
catalogue)" in the BibTeX file.

A reference text is split into the parts that cite one paper each ("Flower (2001) &
Wernli et al. (2006)" gives two); notes of a database ("spectroscopy from CDMS", the
CHIANTI notes) are not papers (:doc:`checks`, F03). Each part is looked up:

1. at the same place: file name, molecule, levels or partner;
2. the same text for the same molecule in another file;
3. the same text anywhere in the catalogue, if it names one paper there. This can be
   wrong for another molecule ("Green 1986"), so ``pylamda bib`` warns about such hits.

The catalogue also provides the BibTeX of a DOI or bibcode that a file gives and the
catalogue knows, offline.

``--no-catalogue`` (``catalogue=False``) switches the lookup off. ``pylamda check`` uses
the catalogue for F03 as well. The catalogue is maintained with ``tools/catalogue.py``
(see :doc:`development`).

Searching for the rest
----------------------

``pylamda bib --search`` (needs the SciX token) searches SciX for the cited papers
without an identifier (the rule of F03, :doc:`checks`) that the catalogue does not know,
with the same method as the catalogue
tool (:mod:`pylamda.refsearch`): hints from the file's comments and the LAMDA/EMAA
molecule pages, SciX queries by author and year, first author and co-authors
("Yan & Babb 2023"), the same names in any order, species, journal with volume and page,
scored candidates and proposals. All
queries but the first one also take the year after the cited one: a preprint is often
cited before the journal year. Such a candidate scores a little lower (``year + 1``).

Citations are not always right. "Bhatia & Landi, 2005, ADNDT, 89, 139" in the CHIANTI
files of Ne III names the authors in the wrong order and the page of their Ar XII paper.
The query with the names in any order finds the Ne III paper (2005ADNDT..89..195L, Landi
first). For an atom or ion, a title that names an ion of another element in spectroscopic
notation ("Ar XII") scores 0.3 lower (``title about another element``), and its volume
and page do not give a proposal.

.. code-block:: bash

   pylamda bib data/*.dat --search --review review.json
   python -m pylamda.refsearch review.json          # show the candidates

With ``--search``, ``pylamda bib`` only searches: it writes no BibTeX (``-o``,
``--online`` and ``--keys`` are refused). Run the export separately. The results are
only **candidates**: they go into the review file, never into the BibTeX file or a data
file. Set ``"decision"`` for each group in the review file
(``"ok"`` for the proposal, a bibcode, ``"none"`` or ``"skip"``). Running ``--search``
again keeps the decisions. The review file has three sections: ``"best candidates"``
(groups with a proposal, the clear ones first), ``"unclear"`` (no proposal; the highest
top score first, groups without a candidate last) and ``"decided"``. The ``proposal_reason`` of a group says how sure the proposal is; a reason
that starts with "best candidate" is a weaker one: check it. A JSON editor can fold each section. Set
the decision where the group is; the next run of a tool moves it to ``"decided"``. Only
the decision counts, not the section. Decided groups can then be written into the files
(:doc:`fixing`, ``--add-refs-from review.json``) and sent to the pylamda maintainers as
additions to the catalogue (a pull request with the review file).

Adding decisions to the catalogue (maintainers)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

All decisions of the catalogue are in the maintainer review file
``tools/catalogue_review.json``. ``merge`` adds the decided groups of another review file
to it, and ``build`` writes the catalogue from it (needs ``SCIX_API_TOKEN``):

.. code-block:: bash

   python tools/catalogue.py merge review.json --database prodimo --dry-run   # what would change
   python tools/catalogue.py merge review.json --database prodimo
   python tools/catalogue.py build tools/catalogue_review.json
   pytest

- Only decided groups are merged; open ones are left out.
- A decision ``"ok"`` is stored as the bibcode of the proposal.
- A group that the maintainer file has already keeps its decision. A different decision
  is reported as a conflict (exit code 1) and never overwritten; change it in
  ``tools/catalogue_review.json`` if the new one is right.
- ``--database`` sets the database label of the merged uses (``pylamda bib --search``
  writes ``user``); the maintainer file uses ``lamda``, ``prodimo``, ``chianti``, ...

``build`` writes the **whole** catalogue from the review file it is given. Always build
from ``tools/catalogue_review.json``: built from a partial review file, the catalogue
has only the groups of that file.

SciX sometimes answers HTTP 404 to an export that holds a bibcode it knows
(1999MNRAS.306..473L). ``build`` then tries the request again after a pause, and then
exports its bibcodes one by one, so that one bibcode does not stop the others. A
bibcode that SciX still does not export keeps its entry from the existing
``references.bib``, with a warning. Without such an entry, ``build`` names each bibcode
with the reason (``2010ApJ...999....1Y (HTTP 404)``) and writes nothing (exit code 1).
A rejected token (HTTP 401) or no answer stops ``build`` at once.

Offline and online
------------------

Offline, each identifier gives a ``@misc`` entry with the DOI, the SciX link or the
arXiv ID, and a note.

With ``--online``, **SciX is the source of all bibliographic records**:

======================  ==========================================  ==========================================
identifier              with a SciX token                           without a token
======================  ==========================================  ==========================================
bibcode                 SciX export → BibTeX                        ``@misc`` with the SciX link; a warning
arXiv ID                SciX search → bibcode → export              ``@misc``; a warning
DOI                     SciX search → bibcode → export              doi.org (``Accept: application/x-bibtex``)
DOI not in SciX         doi.org                                     doi.org
======================  ==========================================  ==========================================

- All DOIs and arXiv IDs are searched in a few requests
  (``doi:"..." OR doi:"..."``), and all bibcodes are exported in one request.
- The ``adsurl`` of each SciX entry points to ``https://scixplorer.org/abs/<bibcode>``.
- SciX entries use the journal macros of AASTeX (``\apj``, ``\mnras``, ...). With other
  document classes, load them, e.g. from ``aas_macros.sty``.
- Results are cached in ``$XDG_CACHE_HOME/pylamda/bib_cache.json`` (default
  ``~/.cache/pylamda/``); ``--no-cache`` leaves the cache out.

The SciX API token
------------------

SciX needs an API token. Create it in your SciX account settings
(https://scixplorer.org/user/settings/token). pylamda looks for it in this order:

1. ``--scix-token-file FILE`` (``token=`` in Python);
2. the environment variable ``SCIX_API_TOKEN``;
3. the file ``$XDG_CONFIG_HOME/pylamda/scix_token`` (default
   ``~/.config/pylamda/scix_token``). pylamda warns if other users can read it
   (``chmod 600``).

No token is shipped. pylamda never writes the token to files, logs, the cache or
messages.

In a conda environment, the token can be set for that environment only:

.. code-block:: bash

   conda env config vars set -n PYLAMDA SCIX_API_TOKEN=...

Keys
----

Keys are ``<first author><year>`` from the resolved entry (``Yang2010``), or guessed from
the reference text just before the identifier, else made from the identifier. A second
key with the same name gets ``a``, ``b``, ... (``Yang2010a``). ``--keys FILE`` reads and
updates a JSON file identifier → key, so that keys stay the same across runs.

The database papers
-------------------

The main papers of the databases are added from ``pylamda/data/database_refs.bib``
(shipped with the package; no token or network needed):

=================================  ==========================================================
when                               entries
=================================  ==========================================================
a file comes from LAMDA, or its    Schöier et al. 2005 (``Schoier2005``) and van der Tak et al.
origin is not known                2020, the 2020 LAMDA status review (``vanderTak2020``)
a file comes from EMAA             Faure et al. 2025 (``Faure2025``) and the EMAA dataset DOI
                                   10.17178/EMAA (``EMAA``)
a file names CHIANTI               Dere et al. 1997, the first CHIANTI paper (``Dere1997``),
                                   and the paper of each CHIANTI version named in the file
a file names CDMS                  the CDMS papers: Müller et al. 2001 (``Muller2001``),
                                   Müller et al. 2005 (``Muller2005``) and Endres et al. 2016
                                   (``Endres2016``)
a file names JPL                   Pickett et al. 1998 (``Pickett1998``), the JPL catalogue
                                   paper
a file names the NIST Atomic       Martin et al. 1999 (``Martin1999``), the NIST Atomic Spectra
Spectra Database version 2.0       Database (version 2.0), with the URL of its NIST web page
=================================  ==========================================================

This follows the citation requests on the LAMDA and EMAA web pages (checked
2026-11-18) and on the `CHIANTI referencing page
<https://www.chiantidatabase.org/referencing.html>`_ (checked 2026-11-28); the LAMDA
status review is added as well. The CDMS and JPL papers are added as decided on 2026-11-28
(a text or a link that names them: ``cdms.astro.uni-koeln.de``, ``spec.jpl.nasa.gov``). The NIST Atomic Spectra Database version 2.0 is added as decided on 2026-12-10 (a
text such as ``"NIST Atomic Spectra Database" ver. 2.0``); other versions are not
matched. LAMDA also asks to give the date when the database was
accessed; EMAA and CHIANTI ask for an acknowledgement sentence. These requests are
written as comments at the top of the BibTeX file. The databases also ask to cite the
original papers of each file (CHIANTI: for detailed work on a data set): these are the
entries from the files. ``--no-database-refs`` leaves the database papers out.

The origin of a file is the database that its ``!SOURCE:`` line names first, as
astrolinedata writes it (``!SOURCE: CHIANTI 11.0.2, ion ne_3, ...``, ``!SOURCE: LAMDA
https://...``), or EMAA for an EMAA dataset DOI (:func:`pylamda.bib.source_database`).
Most LAMDA files have no such sign: their origin is not known, and the LAMDA papers are
added. They are left out only if every file of the export comes from another database,
e.g. ``pylamda bib NeIII_Chianti_Lamda.dat`` for a file converted from CHIANTI.

pylamda finds the CHIANTI version in the texts of the file: ``CHIANTI 11.0.2``,
``CHIANTI database v.8``, ``CHIANTI version 7.1``. The papers of the versions:

=======  =====================  =======  =====================
version  paper                  version  paper
=======  =====================  =======  =====================
1        Dere et al. 1997       7.1      Landi et al. 2013
2        Landi et al. 1999      8        Del Zanna et al. 2015
3        Dere et al. 2001       9        Dere et al. 2019
4        Young et al. 2003      10       Del Zanna et al. 2021
5        Landi et al. 2006      11       Dufresne et al. 2024
6        Dere et al. 2009
7        Landi et al. 2012
=======  =====================  =======  =====================

The keys are the first author and the year (``DelZanna2015``). Version 11 is not yet on
the referencing page; its paper is Dufresne et al. 2024, ApJ 974, 71. A file that names
CHIANTI without a version gets only the first paper, and a warning.
