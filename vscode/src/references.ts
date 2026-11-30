/**
 * Reference search (`pylamda ref-search`): the pure parts.
 *
 * No `vscode` import, so that they can be tested with Node alone. The command itself is in
 * `refcommand.ts`.
 */

import { PARTNERS, ScanResult } from "./scanner";

/** A SciX candidate, as `pylamda ref-search --format json` gives it. */
export interface Candidate {
  bibcode: string;
  score: number;
  why: string;
  title: string;
  authors: string;
  pub: string;
  doi: string | null;
}

/** The result for one cited paper, as `pylamda ref-search --format json` gives it. */
export interface RefResult {
  segment: string;
  first_author: string | null;
  year: number | null;
  has_id: boolean;
  catalogue: { key: string | null; bibcode: string | null; doi: string | null; match: string } | null;
  query: string;
  proposal: string | null;
  proposal_reason: string;
  candidates: Candidate[];
  comment: string;
}

/** Where a reference text is: the partner (by ID) if the line is a partner line. */
export interface RefContext {
  /** The standard partner name, if the line is the partner line of a block with a standard ID. */
  partner?: string;
  isPartnerLine: boolean;
}

/** The context of a line: is it a partner line, and of which partner. */
export function referenceContext(s: ScanResult, line: number): RefContext {
  const b = s.blocks.find((x) => x.partnerLine === line);
  return b ? { partner: PARTNERS[b.id], isPartnerLine: true } : { isPartnerLine: false };
}

/**
 * The reference text of a whole line, used when nothing is selected.
 *
 * @param text The line.
 * @param isPartnerLine The line is a partner line: the text after the ID.
 * @returns The text (a comment line without the `!`).
 */
export function lineReferenceText(text: string, isPartnerLine: boolean): string {
  const t = text.trim();
  if (isPartnerLine) {
    return t.replace(/^\S+\s*/, "");
  }
  return t.replace(/^!+\s*/, "");
}

/** The SciX link of a bibcode (`&` encoded, as `pylamda fix` writes it). */
export function scixLink(bibcode: string): string {
  return `https://scixplorer.org/abs/${bibcode.replace(/&/g, "%26")}`;
}

/** The link of a DOI. */
export function doiLink(doi: string): string {
  return `https://doi.org/${doi}`;
}

/**
 * Where to insert the SciX link of a paper in a line.
 *
 * After the paper's text if it is found in the line (pylamda may give a longer text than
 * the selection: "from Flower (2001)"), else after the selection, else at the end of the line.
 *
 * @param line The line.
 * @param segment The paper's text, as pylamda gives it.
 * @param bibcode The bibcode.
 * @param selEnd The character after the selection, if there is a selection on this line.
 * @returns The character and the text to insert, or undefined if the line has the bibcode already.
 */
export function linkInsertion(
  line: string,
  segment: string,
  bibcode: string,
  selEnd?: number,
): { ch: number; text: string } | undefined {
  if (line.includes(bibcode) || line.includes(bibcode.replace(/&/g, "%26"))) {
    return undefined;
  }
  const at = segment ? line.indexOf(segment) : -1;
  const ch = at >= 0 ? at + segment.length : (selEnd ?? line.trimEnd().length);
  return { ch, text: ` ${scixLink(bibcode)}` };
}

/** One entry of the result list. */
export interface PickEntry {
  label: string;
  description: string;
  detail: string;
  /** Index of the paper in the results. */
  result: number;
  bibcode?: string;
  doi?: string;
  /** Not a paper: a heading or a note (no actions). */
  info: boolean;
}

/**
 * The entries of the result list: per paper, the catalogue entry first, then the SciX candidates.
 *
 * @param results The results of `pylamda ref-search`.
 * @returns The entries; papers without a catalogue entry or candidates get a note.
 */
export function pickEntries(results: RefResult[]): PickEntry[] {
  const out: PickEntry[] = [];
  results.forEach((r, k) => {
    const many = results.length > 1;
    const head = many ? `${r.segment}: ` : "";
    const hit = r.catalogue;
    if (hit && hit.key) {
      out.push({
        label: `$(book) ${hit.bibcode ?? hit.doi ?? hit.key}`,
        description: `in the pylamda catalogue (${hit.key})`,
        detail: `${head}matched by ${hit.match}`,
        result: k,
        bibcode: hit.bibcode ?? undefined,
        doi: hit.doi ?? undefined,
        info: false,
      });
    }
    for (const c of r.candidates) {
      const star = c.bibcode === r.proposal ? "$(star-full) " : "";
      out.push({
        label: `${star}${c.bibcode}`,
        description: `score ${c.score.toFixed(2)} · ${c.authors}`,
        detail: `${head}${c.title} — ${c.pub.trim()} — ${c.why}`,
        result: k,
        bibcode: c.bibcode,
        doi: c.doi ?? undefined,
        info: false,
      });
    }
    if (!(hit && hit.key) && r.candidates.length === 0) {
      out.push({ label: `$(info) ${r.segment}`, description: r.comment || "nothing found", detail: "", result: k, info: true });
    }
  });
  return out;
}
