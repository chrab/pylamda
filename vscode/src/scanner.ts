/**
 * Tolerant scanner for LAMDA files.
 *
 * The scanner gives the structure of a file for the outline, folding and hover. It does
 * not check the file: pylamda does that (`pylamda check`). It must never throw and must
 * give a useful result for a file that is being edited or that breaks the standard.
 *
 * Rules (as the pylamda reader and Fortran list-directed reads):
 * - a line whose first non-blank character is `!` is a comment; blank lines are skipped;
 * - the declared counts decide how many rows a block has;
 * - values are separated by blanks or commas; Fortran `d` exponents are accepted.
 *
 * Tolerance (not in the reader):
 * - a known header comment (e.g. `!COLLISIONS BETWEEN`) that names another part of the
 *   file ends the current block, so that one wrong count does not shift the rest;
 * - a row with too few values or with text ends a block of rows early.
 *
 * All line numbers are 0-based (as in VS Code).
 */

/** Standard collision partners of LAMDA, by ID. */
export const PARTNERS: Readonly<Record<number, string>> = {
  1: "H2",
  2: "p-H2",
  3: "o-H2",
  4: "e",
  5: "H",
  6: "He",
  7: "H+",
};

/** hc/k in K cm: converts an energy in cm^-1 to K. */
export const HC_OVER_K = 1.438776877;

/** Parts of a LAMDA file, in file order. Each state names what the next data line is. */
export enum Part {
  Molecule,
  Mass,
  NLev,
  Levels,
  NLin,
  Lines,
  NPart,
  Partner,
  NCol,
  NTemp,
  Temps,
  Rates,
  Notes,
}

export interface Span {
  /** First line (0-based). */
  start: number;
  /** Last line (0-based, inclusive). */
  end: number;
}

export interface Value<T> {
  value: T;
  line: number;
}

export interface LevelRow {
  line: number;
  index: number;
  energy: number;
  weight: number;
  /** The text after the weight (quantum numbers), may be empty. */
  quanta: string;
}

export interface LineRow {
  line: number;
  index: number;
  up: number;
  low: number;
  einsteinA: number;
  /** Frequency in GHz, NaN if missing. */
  freq: number;
  /** Upper level energy in K, NaN if missing. */
  eup: number;
}

export interface RowBlock<R> {
  /** The declared count, undefined if missing or not readable. */
  count?: Value<number>;
  /** Last comment line before the first row (usually the column header), if any. */
  header?: number;
  rows: R[];
  /** From the header (or first row) to the last row; undefined if there are no rows. */
  span?: Span;
}

export interface CollisionBlock {
  /** The comment lines right before the partner line (e.g. `!COLLISIONS BETWEEN`). */
  comment?: number;
  partnerLine: number;
  /** The partner ID (first value of the partner line), NaN if not a number. */
  id: number;
  /** The text after the ID. */
  text: string;
  ncol?: Value<number>;
  ntemp?: Value<number>;
  temps: number[];
  tempsLine?: number;
  /** Last line of the temperatures. */
  tempsEnd?: number;
  /** Last comment line before the first rate row (usually the column header), if any. */
  ratesHeader?: number;
  /** First and last line of the rate rows; undefined if there are none. */
  rates?: Span;
  /** Number of complete rate rows. */
  nrates: number;
  /** The first line of each complete rate row (as `nrates`). */
  rowLines: number[];
  /** From the partner line to the last line of the block. */
  span: Span;
  /** The block is after the declared number of blocks. */
  extra: boolean;
}

export interface ScanResult {
  molecule?: Value<string>;
  mass?: Value<number>;
  levels: RowBlock<LevelRow>;
  lines: RowBlock<LineRow>;
  npart?: Value<number>;
  /** Comment line right before the number of partners, if any. */
  npartHeader?: number;
  blocks: CollisionBlock[];
  /** Everything after the last declared block, if anything is there. */
  notes?: Span;
  /** Number of lines of the document. */
  nlines: number;
}

/** Header comments that name a part of the file, and the part of the next data line. */
const ANCHORS: ReadonlyArray<[RegExp, Part]> = [
  [/^!\s*MOLECULAR\s+(WEIGHT|MASS)/i, Part.Mass],
  [/^!\s*MOLECULE\b/i, Part.Molecule],
  [/^!\s*N(UMBER|R\.?)?\s*(OF\s+)?(ENERGY\s+)?LEVELS/i, Part.NLev],
  [/^!\s*LEVEL\b.*ENERG/i, Part.Levels],
  [/^!\s*N(UMBER|R\.?)?\s*(OF\s+)?RADIATIVE/i, Part.NLin],
  [/^!\s*TRANS\b.*EINSTEIN/i, Part.Lines],
  [/^!\s*N(UMBER|R\.?)?\s*(OF\s+)?COLL(ISION(AL)?)?\.?\s+PARTNERS/i, Part.NPart],
  [/^!\s*COLLISIONS?\s+BETWEEN/i, Part.Partner],
  [/^!\s*N(UMBER|R\.?)?\s*(OF\s+)?COLL(ISION(AL)?)?\.?\s+TRANS/i, Part.NCol],
  [/^!\s*N(UMBER|R\.?)?\s*(OF\s+)?COLL(ISION(AL)?)?\.?\s+TEMP/i, Part.NTemp],
  [/^!\s*COLL(ISION(AL)?)?\.?\s+TEMP/i, Part.Temps],
  [/^!\s*TRANS\b.*COLL/i, Part.Rates],
];

/** The part a header comment names, or undefined. `text` starts with `!`. */
export function anchorOf(text: string): Part | undefined {
  for (const [re, part] of ANCHORS) {
    if (re.test(text)) {
      return part;
    }
  }
  return undefined;
}

/** The values of a data line, as Fortran list-directed input splits them. */
export function tokens(text: string): string[] {
  const t = text.trim();
  return t === "" ? [] : t.split(/[\s,]+/);
}

/** A number in Fortran notation (`1.0d-10` too), NaN if not a number. */
export function num(token: string | undefined): number {
  if (token === undefined || !/^[+-]?(\d+\.?\d*|\.\d+)([eEdD][+-]?\d+)?$/.test(token)) {
    return NaN;
  }
  return Number(token.replace(/[dD]/, "e"));
}

/** An integer, NaN if not an integer. */
export function int(token: string | undefined): number {
  return token !== undefined && /^[+-]?\d+$/.test(token) ? Number(token) : NaN;
}

function allNumbers(toks: string[]): boolean {
  return toks.every((t) => !Number.isNaN(num(t)));
}

/**
 * Scan the lines of a LAMDA file.
 *
 * @param lines The lines of the document, without line ends.
 * @returns The structure found; parts that are missing are undefined or empty.
 */
export function scan(lines: readonly string[]): ScanResult {
  const res: ScanResult = {
    levels: { rows: [] },
    lines: { rows: [] },
    blocks: [],
    nlines: lines.length,
  };
  let part = Part.Molecule;
  let lastComment: number | undefined; // last comment line since the last data line
  let firstComment: number | undefined; // first comment line since the last data line
  let block: CollisionBlock | undefined;
  let rowValues = 0; // values of the current rate row read so far
  let rowStart = -1; // first line of the current rate row

  const lastLine = (): number => Math.max(0, lines.length - 1);

  const closeLevels = (): void => {
    const b = res.levels;
    if (b.rows.length > 0) {
      b.span = { start: b.header ?? b.rows[0].line, end: b.rows[b.rows.length - 1].line };
    }
  };
  const closeLines = (): void => {
    const b = res.lines;
    if (b.rows.length > 0) {
      b.span = { start: b.header ?? b.rows[0].line, end: b.rows[b.rows.length - 1].line };
    }
  };
  const blockEnd = (b: CollisionBlock, line: number): void => {
    b.span.end = Math.max(b.span.end, line);
  };
  const nextBlockPart = (): Part => {
    const declared = res.npart?.value;
    if (declared !== undefined && res.blocks.length >= declared) {
      return Part.Notes;
    }
    return Part.Partner;
  };

  /** Leave the current part for `next` (closing a block of rows). */
  const leave = (next: Part): void => {
    if (part === Part.Levels) {
      closeLevels();
    } else if (part === Part.Lines) {
      closeLines();
    }
    if (part === Part.Rates && rowValues > 0) {
      rowValues = 0; // incomplete last row: not counted
    }
    part = next;
  };

  for (let i = 0; i < lines.length; i++) {
    const text = lines[i].trim();
    if (text === "") {
      continue;
    }
    if (text.startsWith("!")) {
      if (part === Part.Notes) {
        // In the notes only a new collision block counts (more blocks than declared).
        if (anchorOf(text) !== Part.Partner) {
          continue;
        }
      }
      const anchor = anchorOf(text);
      if (anchor !== undefined && anchor !== part && !(part === Part.Rates && rowValues > 0)) {
        const inRows = part === Part.Levels || part === Part.Lines || part === Part.Rates || part === Part.Temps;
        if (inRows || anchor > part || (part === Part.Notes && anchor === Part.Partner)) {
          // A header for a later part (or any other part while reading rows): follow it.
          if (part === Part.Notes) {
            res.notes = undefined;
          }
          leave(anchor);
        }
      }
      firstComment ??= i;
      lastComment = i;
      continue;
    }

    // A data line.
    const toks = tokens(text);
    let handled = false;
    while (!handled) {
      handled = true;
      switch (part) {
        case Part.Molecule:
          res.molecule = { value: text, line: i };
          part = Part.Mass;
          break;
        case Part.Mass:
          res.mass = { value: num(toks[0]), line: i };
          part = Part.NLev;
          break;
        case Part.NLev: {
          const n = int(toks[0]);
          res.levels.count = Number.isNaN(n) ? undefined : { value: n, line: i };
          part = Part.Levels;
          if (Number.isNaN(n)) {
            handled = false; // maybe a level row: try it as one
          }
          break;
        }
        case Part.Levels: {
          const b = res.levels;
          const index = int(toks[0]);
          const energy = num(toks[1]);
          const weight = num(toks[2]);
          if (toks.length < 3 || Number.isNaN(index) || Number.isNaN(energy) || Number.isNaN(weight)) {
            leave(Part.NLin);
            handled = false;
            break;
          }
          if (b.rows.length === 0) {
            b.header = lastComment;
          }
          b.rows.push({ line: i, index, energy, weight, quanta: toks.slice(3).join(" ") });
          if (b.count !== undefined && b.rows.length >= b.count.value) {
            leave(Part.NLin);
          }
          break;
        }
        case Part.NLin: {
          const n = int(toks[0]);
          res.lines.count = Number.isNaN(n) ? undefined : { value: n, line: i };
          part = Part.Lines;
          if (Number.isNaN(n)) {
            handled = false;
          } else if (n === 0) {
            part = Part.NPart;
          }
          break;
        }
        case Part.Lines: {
          const b = res.lines;
          const [index, up, low] = [int(toks[0]), int(toks[1]), int(toks[2])];
          const a = num(toks[3]);
          if (toks.length < 4 || [index, up, low, a].some(Number.isNaN) || !allNumbers(toks.slice(0, 6))) {
            leave(Part.NPart);
            handled = false;
            break;
          }
          if (b.rows.length === 0) {
            b.header = lastComment;
          }
          b.rows.push({ line: i, index, up, low, einsteinA: a, freq: num(toks[4]), eup: num(toks[5]) });
          if (b.count !== undefined && b.rows.length >= b.count.value) {
            leave(Part.NPart);
          }
          break;
        }
        case Part.NPart: {
          const n = int(toks[0]);
          if (toks.length === 1 && !Number.isNaN(n)) {
            res.npart = { value: n, line: i };
            res.npartHeader = lastComment;
            part = Part.Partner;
            if (n === 0) {
              part = Part.Notes; // no collision data: the notes start after this line
              res.notes = i + 1 <= lastLine() ? { start: i + 1, end: lastLine() } : undefined;
            }
          } else {
            part = Part.Partner; // the number is missing: read a partner line
            handled = false;
          }
          break;
        }
        case Part.Partner: {
          const id = int(toks[0]);
          block = {
            comment: firstComment,
            partnerLine: i,
            id,
            text: text.replace(/^\S+\s*/, ""),
            temps: [],
            nrates: 0,
            rowLines: [],
            span: { start: i, end: i },
            extra: res.npart !== undefined && res.blocks.length >= res.npart.value,
          };
          res.blocks.push(block);
          part = Part.NCol;
          break;
        }
        case Part.NCol:
        case Part.NTemp: {
          const n = int(toks[0]);
          if (block !== undefined) {
            const v = Number.isNaN(n) ? undefined : { value: n, line: i };
            if (part === Part.NCol) {
              block.ncol = v;
            } else {
              block.ntemp = v;
            }
            blockEnd(block, i);
          }
          part = part === Part.NCol ? Part.NTemp : Part.Temps;
          break;
        }
        case Part.Temps: {
          if (block === undefined || !allNumbers(toks)) {
            leave(Part.Rates);
            handled = false;
            break;
          }
          block.tempsLine ??= i;
          block.tempsEnd = i;
          block.temps.push(...toks.map(num));
          blockEnd(block, i);
          const nt = block.ntemp?.value;
          if (nt === undefined || block.temps.length >= nt) {
            part = Part.Rates;
          }
          break;
        }
        case Part.Rates: {
          if (block === undefined) {
            part = nextBlockPart();
            handled = false;
            break;
          }
          const nt = block.ntemp?.value ?? block.temps.length;
          const need = 3 + nt;
          const startsRow = rowValues === 0;
          // Only the first values are checked: enough to find a partner or count line, and
          // fast for files with 10^5 rate rows.
          if (!allNumbers(toks.slice(0, 3)) || (startsRow && toks.length < 3)) {
            // Not a rate row: the block ends here.
            leave(nextBlockPart());
            if ((part as Part) === Part.Notes) { // leave() changed part
              res.notes = { start: firstComment ?? i, end: lastLine() };
            }
            handled = false;
            break;
          }
          if (startsRow) {
            rowStart = i;
            if (block.nrates === 0) {
              block.ratesHeader = lastComment !== undefined && lastComment > block.partnerLine ? lastComment : undefined;
            }
          }
          rowValues += toks.length;
          if (rowValues >= need) {
            block.nrates += 1;
            block.rowLines.push(rowStart);
            rowValues = 0;
            block.rates = { start: block.rates?.start ?? rowStart, end: i };
          }
          blockEnd(block, i);
          if (block.ncol !== undefined && block.nrates >= block.ncol.value) {
            leave(nextBlockPart());
            if ((part as Part) === Part.Notes) { // leave() changed part
              const start = i + 1;
              res.notes = start <= lastLine() ? { start, end: lastLine() } : undefined;
            }
          }
          break;
        }
        case Part.Notes:
          // Data in the notes (pylamda: S03); the notes span already covers it.
          res.notes ??= { start: i, end: lastLine() };
          break;
      }
    }
    firstComment = undefined;
    lastComment = undefined;
  }

  // End of file.
  if (part === Part.Levels) {
    closeLevels();
  } else if (part === Part.Lines) {
    closeLines();
  }
  if (res.notes !== undefined) {
    // Trim trailing blank lines; drop notes that are only blank.
    let end = res.notes.end;
    while (end >= res.notes.start && lines[end].trim() === "") {
      end--;
    }
    let start = res.notes.start;
    while (start <= end && lines[start].trim() === "") {
      start++;
    }
    res.notes = start <= end ? { start, end } : undefined;
  }
  return res;
}
