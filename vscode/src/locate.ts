/**
 * What is at a position of a LAMDA file: the basis of hover, go to definition and inlay hints.
 *
 * Pure functions (no `vscode` import), tested with Node alone. Lines and characters are
 * 0-based.
 */

import { CollisionBlock, LevelRow, LineRow, ScanResult } from "./scanner";

/** A value on a line: its text and its character range [start, end). */
export interface Tok {
  text: string;
  start: number;
  end: number;
}

/** The values of a line with their character ranges (separators: blanks and commas). */
export function tokenSpans(text: string): Tok[] {
  const out: Tok[] = [];
  for (const m of text.matchAll(/[^\s,]+/g)) {
    out.push({ text: m[0], start: m.index, end: m.index + m[0].length });
  }
  return out;
}

/** What a position points at. */
export type Target =
  /** A value of a level row. */
  | { kind: "level"; row: LevelRow; field: number; tok: Tok }
  /** The upper or lower level of a radiative transition or a rate row. */
  | { kind: "levelRef"; level: number; role: "up" | "low"; tok: Tok; block?: CollisionBlock; line?: LineRow }
  /** Another value of a radiative transition (0 = number, 3 = A, 4 = frequency, 5 = E_up). */
  | { kind: "lineValue"; row: LineRow; field: number; tok: Tok }
  /** The number of a rate row. */
  | { kind: "rateIndex"; block: CollisionBlock; tok: Tok }
  /** A rate value; `column` is the 0-based temperature index. */
  | { kind: "rate"; block: CollisionBlock; column: number; tok: Tok }
  /** A temperature of a collision block. */
  | { kind: "temp"; block: CollisionBlock; column: number; tok: Tok }
  /** The ID on a partner line. */
  | { kind: "partnerId"; block: CollisionBlock; tok: Tok };

/** Index of the last element with `key(e) <= x` in a list sorted by `key`, or -1. */
function lastAtOrBefore<T>(list: readonly T[], x: number, key: (e: T) => number): number {
  let lo = 0;
  let hi = list.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (key(list[mid]) <= x) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found;
}

function rowAt<R extends { line: number }>(rows: readonly R[], line: number): R | undefined {
  const k = lastAtOrBefore(rows, line, (r) => r.line);
  return k >= 0 && rows[k].line === line ? rows[k] : undefined;
}

/** Number of values on the data lines from `from` to `to` - 1 (comments and blank lines skipped). */
function valuesBefore(getLine: (i: number) => string, from: number, to: number): number {
  let n = 0;
  for (let i = from; i < to; i++) {
    const t = getLine(i).trim();
    if (t !== "" && !t.startsWith("!")) {
      n += tokenSpans(t).length;
    }
  }
  return n;
}

/** The collision block whose lines contain `line`, if any. */
function blockAt(s: ScanResult, line: number): CollisionBlock | undefined {
  const k = lastAtOrBefore(s.blocks, line, (b) => b.partnerLine);
  if (k < 0) {
    return undefined;
  }
  const b = s.blocks[k];
  return line <= b.span.end ? b : undefined;
}

/**
 * The values of a line with what each one is.
 *
 * @param s The scan result of the document.
 * @param getLine Returns the text of a line.
 * @param line The line.
 * @returns One target per value that has a meaning (empty for comments, counts, ...).
 */
export function targetsOnLine(s: ScanResult, getLine: (i: number) => string, line: number): Target[] {
  const text = getLine(line);
  if (text.trim() === "" || text.trim().startsWith("!")) {
    return [];
  }
  const toks = tokenSpans(text);
  const out: Target[] = [];

  const lev = rowAt(s.levels.rows, line);
  if (lev) {
    toks.slice(0, 3).forEach((tok, field) => out.push({ kind: "level", row: lev, field, tok }));
    return out;
  }

  const lin = rowAt(s.lines.rows, line);
  if (lin) {
    toks.forEach((tok, field) => {
      if (field === 1 || field === 2) {
        out.push({ kind: "levelRef", level: field === 1 ? lin.up : lin.low, role: field === 1 ? "up" : "low", tok, line: lin });
      } else if (field <= 5) {
        out.push({ kind: "lineValue", row: lin, field, tok });
      }
    });
    return out;
  }

  const b = blockAt(s, line);
  if (!b) {
    return out;
  }
  if (line === b.partnerLine) {
    if (toks.length > 0) {
      out.push({ kind: "partnerId", block: b, tok: toks[0] });
    }
    return out;
  }
  if (b.tempsLine !== undefined && b.tempsEnd !== undefined && line >= b.tempsLine && line <= b.tempsEnd) {
    const before = valuesBefore(getLine, b.tempsLine, line);
    toks.forEach((tok, k) => out.push({ kind: "temp", block: b, column: before + k, tok }));
    return out;
  }
  if (b.rates && line >= b.rates.start && line <= b.rates.end) {
    const r = lastAtOrBefore(b.rowLines, line, (l) => l);
    if (r < 0) {
      return out;
    }
    const before = valuesBefore(getLine, b.rowLines[r], line);
    toks.forEach((tok, k) => {
      const v = before + k; // value index in the row
      if (v === 0) {
        out.push({ kind: "rateIndex", block: b, tok });
      } else if (v === 1 || v === 2) {
        out.push({ kind: "levelRef", level: Number(tok.text), role: v === 1 ? "up" : "low", tok, block: b });
      } else {
        out.push({ kind: "rate", block: b, column: v - 3, tok });
      }
    });
  }
  return out;
}

/**
 * What the character `ch` of `line` points at.
 *
 * @returns The target, or undefined if the position is not on a value with a meaning.
 */
export function targetAt(s: ScanResult, getLine: (i: number) => string, line: number, ch: number): Target | undefined {
  return targetsOnLine(s, getLine, line).find((t) => ch >= t.tok.start && ch <= t.tok.end);
}

/** The level row with the number `index`, if any. */
export function levelByIndex(s: ScanResult, index: number): LevelRow | undefined {
  const rows = s.levels.rows;
  // usually rows are numbered 1..N in order
  const guess = rows[index - 1];
  if (guess && guess.index === index) {
    return guess;
  }
  return rows.find((r) => r.index === index);
}
