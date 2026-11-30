/**
 * Hover texts (Markdown) and inlay hints for LAMDA files.
 *
 * Pure functions (no `vscode` import), tested with Node alone.
 */

import { levelByIndex, Target, targetsOnLine } from "./locate";
import { fmt } from "./outline";
import { CollisionBlock, HC_OVER_K, LevelRow, PARTNERS, ScanResult } from "./scanner";

/** Speed of light in GHz cm: converts cm^-1 to GHz. */
export const C_GHZ_CM = 29.9792458;

function partnerLabel(b: CollisionBlock): string {
  const name = PARTNERS[b.id];
  return name ? `[${b.id}] ${name}` : `[${Number.isNaN(b.id) ? "?" : b.id}] not a standard partner ID`;
}

function levelText(r: LevelRow): string {
  const q = r.quanta ? ` · ${r.quanta}` : "";
  return `**Level ${r.index}**${q}  \nE = ${fmt(r.energy, 8)} cm⁻¹ = ${fmt(r.energy * HC_OVER_K, 6)} K · g = ${fmt(r.weight)}`;
}

const LINE_FIELDS: Record<number, string> = {
  0: "Number of the radiative transition",
  3: "Einstein A coefficient (s⁻¹)",
  4: "Frequency (GHz)",
  5: "Upper level energy E_u (K)",
};

/**
 * The hover text of a target, in Markdown.
 *
 * @param s The scan result of the document.
 * @param t The target under the cursor.
 * @returns The text, or undefined if there is nothing useful to say.
 */
export function hoverText(s: ScanResult, t: Target): string | undefined {
  switch (t.kind) {
    case "level": {
      if (t.field !== 1) {
        return undefined;
      }
      return `E = ${fmt(t.row.energy * HC_OVER_K, 6)} K`;
    }
    case "levelRef": {
      const where = t.block ? ` · ${partnerLabel(t.block)}` : "";
      const head = `*${t.role === "up" ? "Upper" : "Lower"} level*${where}`;
      const r = levelByIndex(s, t.level);
      if (!r) {
        return `${head}  \n**Level ${t.tok.text}**: not in the level list (${s.levels.rows.length} levels)`;
      }
      return `${head}  \n${levelText(r)}`;
    }
    case "lineValue": {
      const label = LINE_FIELDS[t.field];
      if (!label) {
        return undefined;
      }
      const up = levelByIndex(s, t.row.up);
      const low = levelByIndex(s, t.row.low);
      let calc = "";
      if (up && low && t.field === 4) {
        calc = `  \nFrom the level energies: ${fmt((up.energy - low.energy) * C_GHZ_CM, 10)} GHz`;
      } else if (up && t.field === 5) {
        calc = `  \nFrom the level energy: ${fmt(up.energy * HC_OVER_K, 7)} K`;
      }
      return `${label}${calc}`;
    }
    case "rateIndex":
      return `Rate row · ${partnerLabel(t.block)}`;
    case "rate": {
      const nt = t.block.temps.length;
      const T = t.block.temps[t.column];
      const temp = T === undefined ? `column ${t.column + 1}: no temperature (${nt} given)` : `**T = ${fmt(T, 6)} K**`;
      return `${temp} (column ${t.column + 1} of ${nt}) · ${partnerLabel(t.block)}  \nRate coefficient (cm³ s⁻¹)`;
    }
    case "temp":
      return `Temperature column ${t.column + 1} of ${t.block.temps.length} · ${partnerLabel(t.block)}`;
    case "partnerId": {
      const name = PARTNERS[t.block.id];
      const list = Object.entries(PARTNERS)
        .map(([id, n]) => `${id} = ${n}`)
        .join(", ");
      return name
        ? `Collision partner **${name}** (LAMDA ID ${t.block.id})`
        : `**${t.tok.text}** is not a standard partner ID.  \nLAMDA IDs: ${list}`;
    }
  }
}

/** An inlay hint: a label at a character of a line. */
export interface Hint {
  line: number;
  ch: number;
  label: string;
  /** Put the label before the value (true) or after it (false). */
  before: boolean;
}

export interface HintOptions {
  /** The partner name after the ID of a partner line. */
  partnerNames: boolean;
  /** The temperature before each rate value. */
  temperatures: boolean;
}

/**
 * The inlay hints of the lines `from` to `to` (inclusive).
 *
 * @param s The scan result of the document.
 * @param getLine Returns the text of a line.
 * @param from First line.
 * @param to Last line.
 * @param opt Which hints.
 * @returns The hints, in line order.
 */
export function inlayHints(
  s: ScanResult,
  getLine: (i: number) => string,
  from: number,
  to: number,
  opt: HintOptions,
): Hint[] {
  const out: Hint[] = [];
  if (!opt.partnerNames && !opt.temperatures) {
    return out;
  }
  for (const b of s.blocks) {
    if (b.span.end < from || b.partnerLine > to) {
      continue;
    }
    if (opt.partnerNames && b.partnerLine >= from && b.partnerLine <= to) {
      const id = targetsOnLine(s, getLine, b.partnerLine).find((t) => t.kind === "partnerId");
      if (id && PARTNERS[b.id]) {
        out.push({ line: b.partnerLine, ch: id.tok.end, label: PARTNERS[b.id], before: false });
      }
    }
    if (opt.temperatures && b.rates) {
      const lo = Math.max(from, b.rates.start);
      const hi = Math.min(to, b.rates.end);
      for (let line = lo; line <= hi; line++) {
        for (const t of targetsOnLine(s, getLine, line)) {
          if (t.kind === "rate" && t.block.temps[t.column] !== undefined) {
            out.push({ line, ch: t.tok.start, label: `${fmt(t.block.temps[t.column])}K`, before: true });
          }
        }
      }
    }
  }
  return out;
}
