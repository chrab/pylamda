# Changelog

## 0.2.1 (unreleased)

- The extension now has the version of the Python package pylamda (0.2.1).

## 0.1.1 (2026-12-01)

Preview release. No functional changes since 0.1.0.

- Releases are published to the VS Code Marketplace and to Open VSX by GitHub Actions
  with trusted publishing (release tag `extension-v<version>`).
- New extension icon.

## 0.1.0

First preview release.

- **Outline** of a LAMDA file: molecule, weight, levels, radiative transitions, collision
  partners and the notes at the end. Long lists are grouped by 100
  (`lamda.outline.maxRows`).
- **Folding** of each block and **sticky scroll** of the column headers and partner lines.
- **Syntax highlighting** of header comments, comments, partner lines, numbers and the
  `! pylamda ... fix:` notes.
- **Hover** on levels, rate values, frequencies, E_u and partner IDs.
- **Go to definition** from a level number in a transition or rate row to the level row.
- **Inlay hints**: the standard partner name after a partner ID, and optionally the
  temperature before each rate value.
- **Checks with pylamda** while typing, on open and on save, in the Problems panel.
- **Status bar** with the molecule and the numbers of levels, transitions and partners.
