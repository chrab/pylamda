import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { hoverText, inlayHints } from "../info";
import { levelByIndex, Target, targetAt, targetsOnLine, tokenSpans } from "../locate";
import { scan } from "../scanner";
import { lines, VALID } from "./fixtures";

// 0-based lines in VALID: level rows 7-9, transitions 13-14, block 1: partner 18, temperatures 24,
// rates 26-28; block 2: partner 30, temperatures 36-37, rates 39 (row 1, continued on 40) and 41.
const L = lines(VALID);
const S = scan(L);
const get = (i: number): string => L[i];

/** The target at the n-th value (0-based) of a line. */
function at(line: number, value: number): Target | undefined {
  const tok = tokenSpans(L[line])[value];
  return targetAt(S, get, line, tok.start);
}

describe("tokenSpans", () => {
  it("gives the character ranges", () => {
    assert.deepEqual(tokenSpans("  1, 2.5  x"), [
      { text: "1", start: 2, end: 3 },
      { text: "2.5", start: 5, end: 8 },
      { text: "x", start: 10, end: 11 },
    ]);
  });
});

describe("targetAt", () => {
  it("finds the levels of a radiative transition", () => {
    const up = at(13, 1);
    assert.equal(up?.kind, "levelRef");
    assert.ok(up?.kind === "levelRef" && up.level === 2 && up.role === "up" && up.block === undefined);
    const low = at(13, 2);
    assert.ok(low?.kind === "levelRef" && low.level === 1 && low.role === "low");
    const freq = at(13, 4);
    assert.ok(freq?.kind === "lineValue" && freq.field === 4);
  });

  it("finds levels, temperatures and rates in a rate row", () => {
    const up = at(27, 1);
    assert.ok(up?.kind === "levelRef" && up.level === 3 && up.block?.id === 2);
    const rate = at(27, 4);
    assert.ok(rate?.kind === "rate" && rate.column === 1 && rate.block.temps[rate.column] === 20);
    assert.equal(at(27, 0)?.kind, "rateIndex");
  });

  it("counts values over continuation lines", () => {
    // block 2, row 1: "1 2 1 3.3E-11 3.4E-11" then "3.5E-11 3.6E-11"
    const cont = at(40, 0);
    assert.ok(cont?.kind === "rate" && cont.column === 2 && cont.block.temps[2] === 30);
    const t = at(37, 1);
    assert.ok(t?.kind === "temp" && t.column === 3, "temperatures on two lines");
    const row2 = at(41, 6);
    assert.ok(row2?.kind === "rate" && row2.column === 3);
  });

  it("finds the partner ID", () => {
    const id = at(18, 0);
    assert.ok(id?.kind === "partnerId" && id.block.id === 2);
    assert.equal(at(18, 1), undefined, "the partner text has no target");
  });

  it("gives nothing on comments, counts and blanks", () => {
    assert.equal(targetsOnLine(S, get, 0).length, 0); // !MOLECULE
    assert.equal(targetsOnLine(S, get, 5).length, 0); // the number of levels
    assert.equal(targetsOnLine(S, get, 20).length, 0); // the number of rate rows
    assert.equal(targetAt(S, get, 26, 0), undefined, "blank before the first value");
  });

  it("finds a level by its number", () => {
    assert.equal(levelByIndex(S, 3)?.energy, 11.534919938);
    assert.equal(levelByIndex(S, 99), undefined);
  });
});

describe("hoverText", () => {
  it("describes a level reference", () => {
    const text = hoverText(S, at(27, 1)!)!;
    assert.match(text, /^\*Upper level\* · \[2\] p-H2/);
    assert.match(text, /\*\*Level 3\*\* · 2/);
    assert.match(text, /E = 11\.53492 cm⁻¹ = 16\.5962 K · g = 5/);
  });

  it("describes a rate value", () => {
    assert.match(hoverText(S, at(26, 3)!)!, /^\*\*T = 10 K\*\* \(column 1 of 3\) · \[2\] p-H2/);
  });

  it("compares the frequency with the level energies", () => {
    assert.match(hoverText(S, at(13, 4)!)!, /From the level energies: 115\.2712\d* GHz/);
  });

  it("names the partner ID", () => {
    assert.equal(hoverText(S, at(30, 0)!), "Collision partner **He** (LAMDA ID 6)");
  });

  it("reports a level that does not exist", () => {
    const text = VALID.replace("    2     3     2  6.910e-07", "    2     9     2  6.910e-07");
    const l = lines(text);
    const s = scan(l);
    const tok = tokenSpans(l[14])[1];
    const t = targetAt(s, (i) => l[i], 14, tok.start)!;
    assert.match(hoverText(s, t)!, /Level 9\*\*: not in the level list \(3 levels\)/);
  });
});

describe("inlayHints", () => {
  it("names the partners", () => {
    const h = inlayHints(S, get, 0, L.length - 1, { partnerNames: true, temperatures: false });
    assert.deepEqual(
      h.map((x) => [x.line, x.ch, x.label]),
      [
        [18, 1, "p-H2"],
        [30, 1, "He"],
      ],
    );
  });

  it("gives the temperatures of the visible rate rows only", () => {
    const h = inlayHints(S, get, 39, 40, { partnerNames: true, temperatures: true });
    assert.deepEqual(
      h.map((x) => [x.line, x.label]),
      [
        [39, "10K"],
        [39, "20K"],
        [40, "30K"],
        [40, "40K"],
      ],
    );
    assert.ok(h.every((x) => x.before));
  });
});
