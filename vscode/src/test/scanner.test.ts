import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, it } from "node:test";
import { folds, outline, OutlineNode } from "../outline";
import { anchorOf, num, Part, scan } from "../scanner";

/** A small valid file: 3 levels, 2 lines, 2 partners (temperatures and a row on two lines). */
const VALID = `!MOLECULE
CO
!MOLECULAR WEIGHT
28.0
!NUMBER OF ENERGY LEVELS
3
!LEVEL + ENERGIES(cm^-1) + WEIGHT + J
    1     0.000000000     1.0     0
    2     3.845033413     3.0     1
    3    11.534919938     5.0     2
!NUMBER OF RADIATIVE TRANSITIONS
2
!TRANS + UP + LOW + EINSTEINA(s^-1) + FREQ(GHz) + E_u(K)
    1     2     1  7.203e-08     115.2712018     5.53
    2     3     2  6.910e-07     230.5380000    16.60
!NUMBER OF COLL PARTNERS
2
!COLLISIONS BETWEEN
2 CO-pH2 from Yang et al. (2010)
!NUMBER OF COLL TRANS
3
!NUMBER OF COLL TEMPS
3
!COLL TEMPS
   10.0   20.0   30.0
!TRANS+ UP+ LOW+ COLLRATES(cm^3 s^-1)
    1     2     1  3.3E-11  3.4E-11  3.5E-11
    2     3     1  2.9E-11  3.0E-11  3.1E-11
    3     3     2  7.0E-11  7.1E-11  7.2E-11
!COLLISIONS BETWEEN
6 CO + He -- Ref: 2002ApJ...571.1015C
!NUMBER OF COLL TRANS
2
!NUMBER OF COLL TEMPS
4
!COLL TEMPS
   10.0   20.0
   30.0   40.0
!TRANS+ UP+ LOW+ COLLRATES(cm^3 s^-1)
    1     2     1  3.3E-11  3.4E-11
                   3.5E-11  3.6E-11
    2     3     1  2.9D-11  3.0D-11  3.1D-11  3.2D-11

! Reference: some paper
! pylamda 0.1.0 fix: C02 collision block 1: ID 1 -> 2
`;

/** Lines of a text, as the extension passes them. */
function lines(text: string): string[] {
  return text.split(/\r?\n/);
}

/** Check that every node contains its selection line and its children (recursively). */
function checkNesting(nodes: OutlineNode[], nlines: number, parent?: OutlineNode): void {
  for (const n of nodes) {
    assert.ok(n.range.start <= n.range.end, `${n.name}: start ${n.range.start} > end ${n.range.end}`);
    assert.ok(n.range.start >= 0 && n.range.end < nlines, `${n.name}: range outside the file`);
    assert.ok(n.selection >= n.range.start && n.selection <= n.range.end, `${n.name}: selection outside range`);
    if (parent) {
      assert.ok(
        n.range.start >= parent.range.start && n.range.end <= parent.range.end,
        `${n.name} not inside ${parent.name}`,
      );
    }
    checkNesting(n.children, nlines, n);
  }
}

describe("helpers", () => {
  it("reads Fortran numbers", () => {
    assert.equal(num("1.5d-3"), 1.5e-3);
    assert.equal(num("2.9D-11"), 2.9e-11);
    assert.equal(num("-3"), -3);
    assert.ok(Number.isNaN(num("CO")));
    assert.ok(Number.isNaN(num("1.0.0")));
  });

  it("knows the header comments", () => {
    assert.equal(anchorOf("!MOLECULE"), Part.Molecule);
    assert.equal(anchorOf("!MOLECULAR WEIGHT"), Part.Mass);
    assert.equal(anchorOf("!NUMBER OF ENERGY LEVELS"), Part.NLev);
    assert.equal(anchorOf("!LEVEL + ENERGIES(cm^-1) + WEIGHT + J"), Part.Levels);
    assert.equal(anchorOf("!NUMBER OF RADIATIVE TRANSITIONS"), Part.NLin);
    assert.equal(anchorOf("!TRANS + UP + LOW + EINSTEINA(s^-1) + FREQ(GHz) + E_u(K)"), Part.Lines);
    assert.equal(anchorOf("!NUMBER OF COLL PARTNERS"), Part.NPart);
    assert.equal(anchorOf("!COLLISIONS BETWEEN"), Part.Partner);
    assert.equal(anchorOf("!NUMBER OF COLL TRANS"), Part.NCol);
    assert.equal(anchorOf("!NUMBER OF COLL TEMPS"), Part.NTemp);
    assert.equal(anchorOf("!COLL TEMPS"), Part.Temps);
    assert.equal(anchorOf("!TRANS+ UP+ LOW+ COLLRATES(cm^3 s^-1)"), Part.Rates);
    assert.equal(anchorOf("! Reference: collisions between CO and H2"), undefined);
    assert.equal(anchorOf("! pylamda 0.1.0 fix: C02 collision block 1"), undefined);
  });
});

describe("scan", () => {
  it("reads a valid file", () => {
    const s = scan(lines(VALID));
    assert.equal(s.molecule?.value, "CO");
    assert.equal(s.mass?.value, 28);
    assert.equal(s.levels.count?.value, 3);
    assert.deepEqual(
      s.levels.rows.map((r) => [r.index, r.weight, r.quanta]),
      [
        [1, 1, "0"],
        [2, 3, "1"],
        [3, 5, "2"],
      ],
    );
    assert.equal(s.levels.header, 6);
    assert.deepEqual(s.levels.span, { start: 6, end: 9 });
    assert.equal(s.lines.rows.length, 2);
    assert.equal(s.lines.rows[0].freq, 115.2712018);
    assert.equal(s.npart?.value, 2);
    assert.equal(s.blocks.length, 2);

    const [b1, b2] = s.blocks;
    assert.equal(b1.id, 2);
    assert.equal(b1.text, "CO-pH2 from Yang et al. (2010)");
    assert.deepEqual(b1.temps, [10, 20, 30]);
    assert.equal(b1.nrates, 3);
    assert.equal(b1.ratesHeader, 25);
    assert.deepEqual(b1.rates, { start: 26, end: 28 });

    assert.equal(b2.id, 6);
    assert.deepEqual(b2.temps, [10, 20, 30, 40]);
    assert.equal(b2.nrates, 2, "a rate row on two lines is one row");
    assert.equal(b2.rates?.end, 41);
    assert.equal(b2.extra, false);

    assert.deepEqual(s.notes, { start: 43, end: 44 });
  });

  it("never throws on any prefix of a valid file", () => {
    const all = lines(VALID);
    for (let n = 0; n <= all.length; n++) {
      const part = all.slice(0, n);
      const s = scan(part);
      checkNesting(outline(s), Math.max(part.length, 1));
    }
  });

  it("handles an empty file", () => {
    const s = scan([""]);
    assert.equal(s.molecule, undefined);
    assert.deepEqual(outline(s), []);
    assert.deepEqual(folds(s), []);
  });

  it("follows the header comments when counts are missing (ProDiMo ro-vibration style)", () => {
    const text = `!MOLECULE
CO
!MOLECULAR WEIGHT
28.0
!NUMBER OF ENERGY LEVELS
2
!LEVEL + ENERGIES(cm^-1) + WEIGHT + j + v
  1   0.0   1   0   0
  2   3.8   3   1   0
!COLLISIONS BETWEEN
5 CO + H  ! 2015
!NUMBER OF COLL TRANS
1
!NUMBER OF COLL TEMPS
2
!COLL TEMPS
 10.0  20.0
!TRANS + UP + LOW + COLLRATES(cm^3 s^-1)
  1   2   1   1.9e-17  1.6e-17
`;
    const s = scan(lines(text));
    assert.equal(s.levels.rows.length, 2);
    assert.equal(s.levels.rows[0].quanta, "0 0");
    assert.equal(s.lines.count, undefined);
    assert.equal(s.lines.rows.length, 0);
    assert.equal(s.npart, undefined);
    assert.equal(s.blocks.length, 1);
    assert.equal(s.blocks[0].id, 5);
    assert.equal(s.blocks[0].nrates, 1);
    const names = outline(s).map((n) => `${n.name}: ${n.detail}`);
    assert.ok(names.includes("Radiative transitions: missing"), names.join("; "));
  });

  it("ends a block early when the declared count is too large", () => {
    const text = VALID.replace("!NUMBER OF ENERGY LEVELS\n3", "!NUMBER OF ENERGY LEVELS\n5");
    const s = scan(lines(text));
    assert.equal(s.levels.count?.value, 5);
    assert.equal(s.levels.rows.length, 3);
    assert.equal(s.lines.rows.length, 2, "the transitions are still found");
    assert.equal(s.blocks.length, 2);
    const lev = outline(s).find((n) => n.kind === "levels");
    assert.equal(lev?.detail, "5 declared, 3 found");
  });

  it("ends a rate block early at the next partner header", () => {
    const text = VALID.replace("!NUMBER OF COLL TRANS\n3", "!NUMBER OF COLL TRANS\n9");
    const s = scan(lines(text));
    assert.equal(s.blocks.length, 2);
    assert.equal(s.blocks[0].nrates, 3);
    assert.equal(s.blocks[1].id, 6);
  });

  it("finds a block after the declared number of partners", () => {
    const text = VALID.replace("!NUMBER OF COLL PARTNERS\n2", "!NUMBER OF COLL PARTNERS\n1");
    const s = scan(lines(text));
    assert.equal(s.blocks.length, 2);
    assert.equal(s.blocks[1].extra, true);
    assert.deepEqual(s.notes, { start: 43, end: 44 });
  });
});

describe("outline", () => {
  it("lists the parts in file order", () => {
    const nodes = outline(scan(lines(VALID)));
    assert.deepEqual(
      nodes.map((n) => [n.name, n.detail]),
      [
        ["Molecule: CO", ""],
        ["Weight: 28", "amu"],
        ["Levels", "3"],
        ["Radiative transitions", "2"],
        ["Collision partners", "2"],
        ["Notes", "2 lines"],
      ],
    );
    const lines_ = nodes[3].children;
    assert.equal(lines_[0].name, "2→1  (1 → 0)");
    assert.match(lines_[0].detail, /^115\.2712 GHz, A=7\.2e-8 s⁻¹, Eu=5\.53 K$/);
    const partners = nodes[4].children;
    assert.equal(partners[0].name, "[2] p-H2");
    assert.match(partners[0].detail, /^3 trans · 3 T \(10–30 K\) · CO-pH2/);
    assert.equal(partners[1].name, "[6] He");
    assert.equal(partners[0].children[0].name, "Rates");
    checkNesting(nodes, lines(VALID).length);
  });

  it("groups many rows", () => {
    const rows = Array.from({ length: 250 }, (_, k) => `${k + 1} ${k * 2}.0 1.0 ${k}`);
    const text = ["!MOLECULE", "X", "!MOLECULAR WEIGHT", "1.0", "!NUMBER OF ENERGY LEVELS", "250", ...rows, "0", "0"];
    const nodes = outline(scan(text));
    const lev = nodes.find((n) => n.kind === "levels")!;
    assert.deepEqual(
      lev.children.map((c) => c.name),
      ["1–100", "101–200", "201–250"],
    );
    assert.equal(lev.children[2].children.length, 50);
    checkNesting(nodes, text.length);
  });

  it("gives folding ranges inside the file", () => {
    const s = scan(lines(VALID));
    const f = folds(s);
    assert.ok(f.some((r) => r.start === 5 && r.end === 9), "levels from the count line");
    assert.ok(f.some((r) => r.comment && r.start === 43));
    for (const r of f) {
      assert.ok(r.end > r.start && r.end < s.nlines);
    }
  });
});

/** Real files: the pylamda test data, and the directories in LAMDA_TEST_DIRS (separated by ":"). */
describe("real files", () => {
  const extra = (process.env.LAMDA_TEST_DIRS ?? "").split(":").filter((d) => d !== "");
  const dirs = [join(__dirname, "../../../tests/data/lamda"), ...extra];
  const files: string[] = [];
  for (const d of dirs) {
    if (existsSync(d)) {
      for (const f of readdirSync(d)) {
        if (f.endsWith(".dat") && /lamda|lambda|^[a-z0-9@+-]+\.dat$/i.test(f)) {
          files.push(join(d, f));
        }
      }
    }
  }

  it("found test files", () => {
    assert.ok(files.length > 0);
  });

  for (const path of files) {
    it(`scans ${path}`, () => {
      const text = lines(readFileSync(path, "utf-8"));
      if (!/^\s*!\s*MOLECULE/i.test(text[0] ?? "")) {
        return; // not a LAMDA file
      }
      const s = scan(text);
      assert.ok(s.molecule, "molecule found");
      checkNesting(outline(s), text.length);
      if (s.levels.count) {
        assert.equal(s.levels.rows.length, s.levels.count.value, "levels as declared");
      }
    });
  }

  const co = files.find((f) => f.endsWith("/CO_Lambda.dat"));
  it("reads CO_Lambda.dat (ProDiMo) as declared", { skip: co === undefined }, () => {
    const s = scan(lines(readFileSync(co!, "utf-8")));
    assert.equal(s.levels.rows.length, 41);
    assert.equal(s.lines.rows.length, 40);
    assert.deepEqual(
      s.blocks.map((b) => b.id),
      [2, 3, 6, 5],
    );
    for (const b of s.blocks) {
      assert.equal(b.nrates, b.ncol?.value);
    }
    assert.ok(s.notes);
  });
});
