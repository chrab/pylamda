Installation
============

pylamda needs Python 3.11 or newer. The only required dependency is numpy.

From the repository:

.. code-block:: bash

   git clone https://github.com/chrab/pylamda.git
   cd pylamda
   pip install .

The dependencies are numpy and requests (requests resolves DOIs and bibcodes for the
BibTeX export).

Optional extra:

``dev``
   pytest, pytest-cov, ruff, and Sphinx with the extensions of this documentation.

For development, see :doc:`development`.
