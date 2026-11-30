/**
 * Outline tree and folding ranges of a scanned LAMDA file.
 *
 * Pure functions (no `vscode` import), so that they can be tested with Node alone.
 * The extension converts the tree to `DocumentSymbol` objects.
 */

import { CollisionBlock, HC_OVER_K, LevelRow, LineRow, PARTNERS, ScanResult, Span } from "./scanner";

/** The kind of an outline node; the extension maps it to a `SymbolKind`. */
export type NodeKind =
  | "molecule"
  | "mass"
  | "levels"
  | "level"
  | "lines"
  | "line"
  | "partners"
  | "partner"
  | "rates"
  | "group"
  | "notes";

export interface OutlineNode {
  name: string;
  detail: string;
  kind: NodeKind;
  /** All lines of the node (contains `selection` and the children). */
  range: Span;
  /** The line to reveal when the node is selected. */
  selection: number;
  children: OutlineNode[];
}

export interface OutlineOptions {
  /** Rows of a block listed one by one up to this number; above, rows are grouped. */
  maxRows: number;
  /** Rows per group. */
  groupSize: number;
  /** No rows listed (only groups without children) above this number. */
  maxListed: number;
}

export const DEFAULT_OPTIONS: OutlineOptions = { maxRows: 200, groupSize: 100, maxListed: 5000 };

/** A number in a short form: up to `digits` significant digits, exponent if needed. */
export function fmt(x: number, digits = 4): string {
  if (!Number.isFinite(x)) {
    return "?";
  }
  if (x === 0) {
    return "0";
  }
  const a = Math.abs(x);
  if (a >= 1e-3 && a < 1e6) {
    return String(Number(x.toPrecision(digits)));
  }
  return x.toExponential(digits - 1).replace(/\.?0+e/, "e");
}

/** The count text of a block: "41", or "41 declared, 38 found". */
function countText(declared: number | undefined, found: number): string {
  if (declared === undefined) {
    return `${found} found (no count)`;
  }
  return declared === found ? `${declared}` : `${declared} declared, ${found} found`;
}

function levelNode(r: LevelRow): OutlineNode {
  const name = r.quanta ? `${r.index}  ${r.quanta}` : `${r.index}`;
  const detail = `E=${fmt(r.energy)} cm⁻¹ (${fmt(r.energy * HC_OVER_K)} K), g=${fmt(r.weight)}`;
  return { name, detail, kind: "level", range: { start: r.line, end: r.line }, selection: r.line, children: [] };
}

function lineNode(r: LineRow, levels: Map<number, LevelRow>): OutlineNode {
  const qu = levels.get(r.up)?.quanta;
  const ql = levels.get(r.low)?.quanta;
  const quanta = qu && ql ? `  (${qu} → ${ql})` : "";
  const parts = [`A=${fmt(r.einsteinA, 3)} s⁻¹`];
  if (Number.isFinite(r.freq)) {
    parts.unshift(`${fmt(r.freq, 7)} GHz`);
  }
  if (Number.isFinite(r.eup)) {
    parts.push(`Eu=${fmt(r.eup)} K`);
  }
  return {
    name: `${r.up}→${r.low}${quanta}`,
    detail: parts.join(", "),
    kind: "line",
    range: { start: r.line, end: r.line },
    selection: r.line,
    children: [],
  };
}

/** The children of a block of rows: all rows, groups of rows, or empty groups. */
function rowChildren<R extends { line: number; index: number }>(
  rows: R[],
  make: (r: R) => OutlineNode,
  opt: OutlineOptions,
): OutlineNode[] {
  if (rows.length <= opt.maxRows) {
    return rows.map(make);
  }
  const groups: OutlineNode[] = [];
  for (let k = 0; k < rows.length; k += opt.groupSize) {
    const part = rows.slice(k, k + opt.groupSize);
    const first = part[0];
    const last = part[part.length - 1];
    groups.push({
      name: `${first.index}–${last.index}`,
      detail: "",
      kind: "group",
      range: { start: first.line, end: last.line },
      selection: first.line,
      children: rows.length <= opt.maxListed ? part.map(make) : [],
    });
  }
  return groups;
}

function partnerNode(b: CollisionBlock): OutlineNode {
  const pname = PARTNERS[b.id] ?? "unknown ID";
  const idText = Number.isNaN(b.id) ? "?" : String(b.id);
  const details: string[] = [];
  const ncol = b.ncol?.value;
  details.push(ncol === undefined || ncol === b.nrates ? `${b.nrates} trans` : `${ncol} trans declared, ${b.nrates} found`);
  if (b.temps.length > 0) {
    const tmin = Math.min(...b.temps);
    const tmax = Math.max(...b.temps);
    details.push(`${b.temps.length} T (${fmt(tmin)}–${fmt(tmax)} K)`);
  }
  if (b.text) {
    details.push(b.text);
  }
  const children: OutlineNode[] = [];
  if (b.rates !== undefined) {
    const start = b.ratesHeader ?? b.rates.start;
    children.push({
      name: "Rates",
      detail: `${b.nrates}`,
      kind: "rates",
      range: { start, end: b.rates.end },
      selection: start,
      children: [],
    });
  }
  return {
    name: `[${idText}] ${pname}${b.extra ? " (extra block)" : ""}`,
    detail: details.join(" · "),
    kind: "partner",
    range: { start: b.partnerLine, end: b.span.end },
    selection: b.partnerLine,
    children,
  };
}

/**
 * The outline of a scanned file: a flat list of the parts, in file order.
 *
 * @param s The scan result.
 * @param opt Limits for listing rows.
 * @returns The top-level nodes.
 */
export function outline(s: ScanResult, opt: OutlineOptions = DEFAULT_OPTIONS): OutlineNode[] {
  const nodes: OutlineNode[] = [];
  if (s.molecule) {
    const l = s.molecule.line;
    nodes.push({ name: `Molecule: ${s.molecule.value}`, detail: "", kind: "molecule", range: { start: l, end: l }, selection: l, children: [] });
  }
  if (s.mass) {
    const l = s.mass.line;
    nodes.push({ name: `Weight: ${fmt(s.mass.value, 6)}`, detail: "amu", kind: "mass", range: { start: l, end: l }, selection: l, children: [] });
  }

  const lev = s.levels;
  if (lev.count || lev.rows.length > 0) {
    // Start at the column header, so that sticky scroll shows the column names.
    const start = lev.span?.start ?? lev.count!.line;
    const end = lev.span?.end ?? start;
    nodes.push({
      name: "Levels",
      detail: countText(lev.count?.value, lev.rows.length),
      kind: "levels",
      range: { start, end },
      selection: start,
      children: rowChildren(lev.rows, levelNode, opt),
    });
  }

  const lin = s.lines;
  if (lin.count || lin.rows.length > 0) {
    const byIndex = new Map(lev.rows.map((r) => [r.index, r]));
    const start = lin.span?.start ?? lin.count!.line;
    const end = lin.span?.end ?? start;
    nodes.push({
      name: "Radiative transitions",
      detail: countText(lin.count?.value, lin.rows.length),
      kind: "lines",
      range: { start, end },
      selection: start,
      children: rowChildren(lin.rows, (r) => lineNode(r, byIndex), opt),
    });
  } else if (lev.rows.length > 0) {
    const l = lev.span!.end;
    nodes.push({ name: "Radiative transitions", detail: "missing", kind: "lines", range: { start: l, end: l }, selection: l, children: [] });
  }

  if (s.npart || s.blocks.length > 0) {
    const start = s.npartHeader ?? s.npart?.line ?? s.blocks[0].partnerLine;
    const end = s.blocks.length > 0 ? s.blocks[s.blocks.length - 1].span.end : (s.npart?.line ?? start);
    nodes.push({
      name: "Collision partners",
      detail: countText(s.npart?.value, s.blocks.length),
      kind: "partners",
      range: { start, end },
      selection: start,
      children: s.blocks.map(partnerNode),
    });
  }

  if (s.notes) {
    nodes.push({ name: "Notes", detail: `${s.notes.end - s.notes.start + 1} lines`, kind: "notes", range: s.notes, selection: s.notes.start, children: [] });
  }
  return nodes;
}

/** A folding range; `comment` for the notes. */
export interface Fold extends Span {
  comment: boolean;
}

/**
 * The folding ranges of a scanned file.
 *
 * Each block folds from its count line (or partner line), so that the header comment and
 * the count stay visible: `!NUMBER OF ENERGY LEVELS` / `41 ⋯`.
 *
 * @param s The scan result.
 * @returns The ranges (only those with more than one line).
 */
export function folds(s: ScanResult): Fold[] {
  const out: Fold[] = [];
  const add = (start: number | undefined, end: number | undefined, comment = false): void => {
    if (start !== undefined && end !== undefined && end > start) {
      out.push({ start, end, comment });
    }
  };
  add(s.levels.count?.line ?? s.levels.span?.start, s.levels.span?.end);
  add(s.lines.count?.line ?? s.lines.span?.start, s.lines.span?.end);
  if (s.blocks.length > 0) {
    add(s.npart?.line, s.blocks[s.blocks.length - 1].span.end);
  }
  for (const b of s.blocks) {
    add(b.partnerLine, b.span.end);
    if (b.rates) {
      add(b.ratesHeader ?? b.rates.start, b.rates.end);
    }
  }
  if (s.notes) {
    add(s.notes.start, s.notes.end, true);
  }
  return out;
}
