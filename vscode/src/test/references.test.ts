import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { lineReferenceText, linkInsertion, pickEntries, referenceContext, RefResult, scixLink } from "../references";
import { scan } from "../scanner";
import { lines, VALID } from "./fixtures";

const LINE = "2 CO + p-H2 ! from Flower (2001) & Wernli et al. (2006) + extrapolation";

function result(over: Partial<RefResult>): RefResult {
  return {
    segment: "from Flower (2001)",
    first_author: "Flower",
    year: 2001,
    has_id: false,
    catalogue: null,
    query: "",
    proposal: null,
    proposal_reason: "",
    candidates: [],
    comment: "",
    ...over,
  };
}

describe("references", () => {
  it("knows the partner of a partner line", () => {
    const s = scan(lines(VALID));
    assert.deepEqual(referenceContext(s, 18), { partner: "p-H2", isPartnerLine: true });
    assert.deepEqual(referenceContext(s, 30), { partner: "He", isPartnerLine: true });
    assert.deepEqual(referenceContext(s, 43), { isPartnerLine: false });
  });

  it("gives the reference text of a line", () => {
    assert.equal(lineReferenceText(LINE, true), "CO + p-H2 ! from Flower (2001) & Wernli et al. (2006) + extrapolation");
    assert.equal(lineReferenceText("! Reference: some paper", false), "Reference: some paper");
  });

  it("makes SciX links as pylamda fix does", () => {
    assert.equal(scixLink("2006A&A...446..367W"), "https://scixplorer.org/abs/2006A%26A...446..367W");
  });

  it("inserts the link after the paper's text", () => {
    const ins = linkInsertion(LINE, "from Flower (2001)", "2001JPhB...34.2731F", 32);
    assert.deepEqual(ins, { ch: 32, text: " https://scixplorer.org/abs/2001JPhB...34.2731F" });
    const out = LINE.slice(0, ins!.ch) + ins!.text + LINE.slice(ins!.ch);
    assert.equal(
      out,
      "2 CO + p-H2 ! from Flower (2001) https://scixplorer.org/abs/2001JPhB...34.2731F & Wernli et al. (2006) + extrapolation",
    );
    // the text is not in the line (pylamda changed it): after the selection, else at the end
    assert.equal(linkInsertion(LINE, "other text", "2001JPhB...34.2731F", 10)?.ch, 10);
    assert.equal(linkInsertion(`${LINE}   `, "other text", "2001JPhB...34.2731F")?.ch, LINE.length);
    // the bibcode is there already (also encoded)
    assert.equal(linkInsertion(out, "from Flower (2001)", "2001JPhB...34.2731F"), undefined);
    assert.equal(linkInsertion("x https://scixplorer.org/abs/2006A%26A...446..367W", "x", "2006A&A...446..367W"), undefined);
  });

  it("lists the catalogue entry first, then the candidates", () => {
    const e = pickEntries([
      result({
        catalogue: { key: "Flower2001", bibcode: "2001JPhB...34.2731F", doi: "10.1088/x", match: "place" },
      }),
      result({
        segment: "Wernli et al. (2006)",
        proposal: "2006A&A...446..367W",
        candidates: [
          { bibcode: "2006A&A...446..367W", score: 0.9, why: "first author", title: "T", authors: "Wernli, M.", pub: "A&A 446, 367", doi: null },
          { bibcode: "2006X", score: 0.2, why: "", title: "U", authors: "W", pub: "", doi: "10.1/y" },
        ],
      }),
      result({ segment: "Smith (1999)", comment: "SciX found nothing for first author and year" }),
    ]);
    assert.deepEqual(
      e.map((x) => [x.label, x.result, x.info]),
      [
        ["$(book) 2001JPhB...34.2731F", 0, false],
        ["$(star-full) 2006A&A...446..367W", 1, false],
        ["2006X", 1, false],
        ["$(info) Smith (1999)", 2, true],
      ],
    );
    assert.equal(e[0].doi, "10.1088/x");
    assert.match(e[1].detail, /^Wernli et al\. \(2006\): T — A&A 446, 367 — first author$/);
    assert.equal(e[3].description, "SciX found nothing for first author and year");
  });

  it("does not list a reviewed paper that is not in SciX as a hit", () => {
    const e = pickEntries([result({ catalogue: { key: null, bibcode: null, doi: null, match: "place" }, comment: "reviewed" })]);
    assert.deepEqual(
      e.map((x) => x.info),
      [true],
    );
  });
});
