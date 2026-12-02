"""A compact summary of a LAMDA file: ``pylamda info`` and :func:`info`.

The summary gives the molecule and its weight, the levels (number and energy range),
the radiative transitions (number, wavelength range, highest upper level), the collision
partners (transitions, temperatures, completeness) and the origin of the data.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np

from .bib import SOURCE_DATABASES
from .model import LamdaData
from .reader import read

#: hc/k [cm K]: level energy [cm-1] to temperature [K].
HC_K = 1.438776877
#: Speed of light [m s-1].
C_LIGHT = 299_792_458.0
#: The origin when the file has no ``!SOURCE:`` line.
UNKNOWN = "UNKNOWN"


@dataclass
class PartnerInfo:
    """The summary of one collision block.

    Attributes
    ----------
    name : str
        The standard partner name of the ID (``"p-H2"``), or ``"ID <n>"``.
    partner_id : int
        The partner ID as written in the file.
    n_transitions : int
        Number of collisional transitions.
    n_temperatures : int
        Number of temperatures.
    t_min, t_max : float
        Lowest and highest temperature [K].
    complete : bool
        The block has rates for all level pairs, N(N-1)/2 for N levels.
    """

    name: str
    partner_id: int
    n_transitions: int
    n_temperatures: int
    t_min: float
    t_max: float
    complete: bool

    def text(self, temperatures: bool = True) -> str:
        """The partner in short form: ``p-H2 (820, 10 T: 2-3000 K, complete)``.

        Parameters
        ----------
        temperatures : bool, optional
            Give the number of temperatures (default True).

        Returns
        -------
        str
            The text.
        """
        temps = f"{_num(self.t_min)}-{_num(self.t_max)} K"
        if temperatures:
            temps = f"{self.n_temperatures} T: {temps}"
        done = ", complete" if self.complete else ""
        return f"{self.name} ({self.n_transitions}, {temps}{done})"


@dataclass
class Info:
    """The summary of a LAMDA file (see :func:`info`).

    ``str(info)`` gives the summary on several lines, :meth:`line` on one line,
    :meth:`as_dict` as a JSON-compatible dict.

    Attributes
    ----------
    path : str or None
        The file (None if the data were not read from a file).
    molecule : str
        The molecule name (line 2).
    mass : float
        The molecular weight [amu].
    n_levels : int
        Number of energy levels.
    e_min, e_max : float or None
        Lowest and highest level energy [K] (None without levels).
    n_lines : int
        Number of radiative transitions.
    wavelength_min, wavelength_max : float or None
        Shortest and longest wavelength of the radiative transitions [µm] (None without
        lines). From the frequency column, or from the level energies where it is empty.
    eup_max : float or None
        Highest upper-level energy of a radiative transition [K] (None without lines).
    partners : list of PartnerInfo
        The collision blocks, in file order.
    source : str
        The ``!SOURCE:`` line of the file, or ``"UNKNOWN"``.
    dataset_doi : str or None
        The dataset DOI (EMAA), if the file has one.
    """

    path: str | None
    molecule: str
    mass: float
    n_levels: int
    e_min: float | None
    e_max: float | None
    n_lines: int
    wavelength_min: float | None
    wavelength_max: float | None
    eup_max: float | None
    partners: list[PartnerInfo] = field(default_factory=list)
    source: str = UNKNOWN
    dataset_doi: str | None = None

    @property
    def origin(self) -> str:
        """str: The origin in one word: the database named on the ``!SOURCE:`` line
        (``"LAMDA"``, ``"CHIANTI"``, ...), ``"other"`` for another ``!SOURCE:`` line, or
        ``"UNKNOWN"`` without one."""
        if self.source == UNKNOWN:
            return UNKNOWN
        first = self.source.split()[0].rstrip(",;:") if self.source.split() else ""
        return {d.lower(): d for d in SOURCE_DATABASES}.get(first.lower(), "other")

    @property
    def name(self) -> str:
        """str: The file name (without directories), or the molecule if there is no file."""
        return os.path.basename(self.path) if self.path else self.molecule

    def fields(self) -> list[str]:
        """The parts of the one-line summary: file, molecule, levels, lines, origin, partners.

        Returns
        -------
        list of str
            The parts, for :meth:`line` or for columns aligned over several files.
        """
        partners = ", ".join(p.text(temperatures=False) for p in self.partners) or "no partners"
        return [
            self.name,
            f"{self.molecule} ({_mass(self.mass)})",
            f"{self.n_levels} lev" + (f" ({_num(self.e_min)}-{_num(self.e_max)} K)" if self.n_levels else ""),
            f"{self.n_lines} lin" + (f" ({self._wavelengths()})" if self.n_lines else ""),
            self.origin,
            partners,
        ]

    def line(self) -> str:
        """The summary on one line: the parts of :meth:`fields`, separated by two spaces.

        For several files with aligned columns, see :func:`lines`.
        """
        return "  ".join(self.fields())

    def __str__(self) -> str:
        rows = [("molecule", f"{self.molecule} ({_mass(self.mass)})")]
        levels = f"{self.n_levels}"
        if self.n_levels:
            levels += f" ({_num(self.e_min)}-{_num(self.e_max)} K)"
        rows.append(("levels", levels))
        lines = f"{self.n_lines}"
        if self.n_lines:
            lines += f" ({self._wavelengths()}"
            if self.e_max is not None and self.eup_max is not None and self.eup_max < self.e_max:
                lines += f"; E_up <= {_num(self.eup_max)} K"
            lines += ")"
        rows.append(("lines", lines))
        if self.partners:
            for k, p in enumerate(self.partners):
                rows.append(("partners" if k == 0 else "", p.text()))
        else:
            rows.append(("partners", "none"))
        rows.append(("source", self.source))
        if self.dataset_doi:
            rows.append(("doi", self.dataset_doi))
        width = max(len(label) for label, _ in rows)
        return "\n".join([self.name, *(f"  {label:<{width}}  {text}" for label, text in rows)])

    def as_dict(self) -> dict:
        """The summary as a JSON-compatible dict (``pylamda info --format json``)."""
        return {
            "path": self.path,
            "molecule": self.molecule,
            "mass": self.mass,
            "n_levels": self.n_levels,
            "e_min": self.e_min,
            "e_max": self.e_max,
            "n_lines": self.n_lines,
            "wavelength_min": self.wavelength_min,
            "wavelength_max": self.wavelength_max,
            "eup_max": self.eup_max,
            "partners": [
                {
                    "name": p.name,
                    "partner_id": p.partner_id,
                    "n_transitions": p.n_transitions,
                    "n_temperatures": p.n_temperatures,
                    "t_min": p.t_min,
                    "t_max": p.t_max,
                    "complete": p.complete,
                }
                for p in self.partners
            ],
            "source": self.source,
            "origin": self.origin,
            "dataset_doi": self.dataset_doi,
        }

    def _wavelengths(self) -> str:
        """The wavelength range with units, e.g. ``32.5 um - 2.6 mm`` (one value if both are the same)."""
        low, high = wavelength_text(self.wavelength_min), wavelength_text(self.wavelength_max)
        return low if low == high else f"{low} - {high}"


def lines(items: list[Info]) -> list[str]:
    """One summary line per file, with aligned columns (partners last, not aligned).

    Parameters
    ----------
    items : list of Info
        The summaries.

    Returns
    -------
    list of str
        The lines, in the order of ``items``.
    """
    rows = [item.fields() for item in items]
    if not rows:
        return []
    widths = [max(len(row[k]) for row in rows) for k in range(len(rows[0]) - 1)]
    return ["  ".join([*(part.ljust(w) for part, w in zip(row[:-1], widths, strict=True)), row[-1]]) for row in rows]


#: The columns of ``pylamda info --format csv``.
CSV_COLUMNS = (
    "file",
    "molecule",
    "mass",
    "n_levels",
    "e_min_K",
    "e_max_K",
    "n_lines",
    "wavelength_min_um",
    "wavelength_max_um",
    "eup_max_K",
    "partners",
    "origin",
    "source",
    "dataset_doi",
)


def csv_row(item: Info) -> list:
    """The values of :data:`CSV_COLUMNS` for one file (partners in short form, ``"; "``-separated).

    Parameters
    ----------
    item : Info
        The summary.

    Returns
    -------
    list
        The values; None for a missing value.
    """
    return [
        item.path or item.name,
        item.molecule,
        item.mass,
        item.n_levels,
        item.e_min,
        item.e_max,
        item.n_lines,
        item.wavelength_min,
        item.wavelength_max,
        item.eup_max,
        "; ".join(p.text() for p in item.partners),
        item.origin,
        item.source,
        item.dataset_doi,
    ]


def wavelength_text(um: float | None) -> str:
    """A wavelength with a fitting unit: nm, um, mm, cm or m (3 significant digits).

    Parameters
    ----------
    um : float or None
        The wavelength [µm].

    Returns
    -------
    str
        The text, e.g. ``"656 nm"``, ``"32.5 um"``, ``"2.60 mm"``; ``"?"`` for None.
    """
    if um is None or not np.isfinite(um):
        return "?"
    for limit, factor, unit in ((1.0, 1e3, "nm"), (1e3, 1.0, "um"), (1e4, 1e-3, "mm"), (1e6, 1e-4, "cm")):
        if um < limit:
            return f"{um * factor:.3g} {unit}"
    return f"{um * 1e-6:.3g} m"


def info(source: str | os.PathLike | LamdaData) -> Info:
    """The summary of a LAMDA file.

    Parameters
    ----------
    source : str, os.PathLike or LamdaData
        A file name, or data already read.

    Returns
    -------
    Info
        The summary. ``print(info)`` shows it.

    Raises
    ------
    NotLamdaError
        If the file is not a LAMDA file.
    LamdaReadError
        If the file cannot be read.

    Examples
    --------
    >>> import pylamda
    >>> print(pylamda.info("co.dat"))                    # doctest: +SKIP
    co.dat
      molecule  CO (28.0)
      levels    41 (0-6338 K)
      ...
    """
    if isinstance(source, LamdaData):
        data, path = source, (source.source_map.path if source.source_map else None)
    else:
        data, path = read(source), os.fspath(source)
    energy_k = np.asarray(data.level_energy, dtype=float) * HC_K
    n_lev = data.n_levels
    wl_min = wl_max = eup_max = None
    if data.n_lines:
        up = np.asarray(data.line_up, dtype=int) - 1
        low = np.asarray(data.line_low, dtype=int) - 1
        inside = (up >= 0) & (up < n_lev) & (low >= 0) & (low < n_lev)
        freq = np.asarray(data.line_freq, dtype=float).copy()  # GHz
        de = np.full(len(freq), np.nan)  # cm-1
        de[inside] = np.asarray(data.level_energy, dtype=float)[up[inside]] - np.asarray(data.level_energy)[low[inside]]
        missing = ~np.isfinite(freq) | (freq <= 0)
        freq[missing] = de[missing] * C_LIGHT * 1e-7  # cm-1 -> GHz: c [cm s-1] * 1e-9
        wl = C_LIGHT / (freq * 1e9) * 1e6  # um
        wl = wl[np.isfinite(wl) & (wl > 0)]
        if wl.size:
            wl_min, wl_max = float(wl.min()), float(wl.max())
        if inside.any():
            eup_max = float(energy_k[up[inside]].max())
    partners = []
    n_pairs = n_lev * (n_lev - 1) // 2
    for c in data.collisions:
        pairs = {(int(u), int(lo)) for u, lo in zip(c.up, c.low, strict=True) if u != lo}
        partners.append(
            PartnerInfo(
                name=c.label,
                partner_id=c.partner_id,
                n_transitions=c.n_transitions,
                n_temperatures=len(c.temperatures),
                t_min=float(np.min(c.temperatures)) if len(c.temperatures) else float("nan"),
                t_max=float(np.max(c.temperatures)) if len(c.temperatures) else float("nan"),
                complete=n_pairs > 0 and len(pairs) == n_pairs,
            )
        )
    return Info(
        path=path,
        molecule=data.molecule,
        mass=float(data.mass),
        n_levels=n_lev,
        e_min=float(energy_k.min()) if n_lev else None,
        e_max=float(energy_k.max()) if n_lev else None,
        n_lines=data.n_lines,
        wavelength_min=wl_min,
        wavelength_max=wl_max,
        eup_max=eup_max,
        partners=partners,
        source=data.source.strip() or UNKNOWN,
        dataset_doi=data.dataset_doi,
    )


def _num(value: float | None) -> str:
    """A number in short form: from 100 on without decimals, below with 3 significant digits."""
    if value is None or not np.isfinite(value):
        return "?"
    if abs(value) >= 100 or float(value).is_integer():
        return f"{value:.0f}"
    return f"{value:.3g}"


def _mass(value: float) -> str:
    """The molecular weight as in the file (up to 6 significant digits)."""
    return f"{value:g}"
