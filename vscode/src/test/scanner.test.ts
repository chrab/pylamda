import assert from "node:assert/strict";
import { closeSync, existsSync, openSync, readdirSync, readFileSync, readSync } from "node:fs";
import { join } from "node:path";
import { describe, it } from "node:test";
import { folds, outline, OutlineNode } from "../outline";
import { anchorOf, num, Part, scan } from "../scanner";
import { lines, VALID } from "./fixtures";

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

/** True if the first line of a file is a LAMDA header (`!MOLECULE`, `!ION`, `!ATOM`). */
function isLamda(path: string): boolean {
  const fd = openSync(path, "r");
  try {
    const buf = Buffer.alloc(200);
    const n = readSync(fd, buf, 0, buf.length, 0);
    return /^\s*!\s*(MOLECULE|ION|ATOM)\b/i.test(buf.subarray(0, n).toString("utf-8"));
  } finally {
    closeSync(fd);
  }
}

/** The LAMDA files (`*.dat` with a LAMDA header) in a directory and its subdirectories. */
function findLamda(dir: string, depth = 4): string[] {
  if (depth < 0 || !existsSync(dir)) {
    return [];
  }
  const out: string[] = [];
  for (const e of readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    const path = join(dir, e.name);
    if (e.isDirectory() && !e.name.startsWith(".") && e.name !== "node_modules") {
      out.push(...findLamda(path, depth - 1));
    } else if (e.isFile() && e.name.endsWith(".dat") && isLamda(path)) {
      out.push(path);
    }
  }
  return out;
}

/**
 * Real files: the pylamda test data, and the LAMDA files in the directories of
 * LAMDA_TEST_DIRS (separated by ":"), searched recursively.
 */
describe("real files", () => {
  const extra = (process.env.LAMDA_TEST_DIRS ?? "").split(":").filter((d) => d !== "");
  const files = [join(__dirname, "../../../tests/data/lamda"), ...extra].flatMap((d) => findLamda(d));

  it("found test files", () => {
    assert.ok(files.length > 0);
  });

  for (const path of files) {
    it(`scans ${path}`, () => {
      const text = lines(readFileSync(path, "utf-8"));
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
