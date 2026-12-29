// The declaration of the totals (masking-optional D15): no unknown column, no loop between the totals of a row. The contract file is read as plain
// JSON.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { TOTALS } from "../src/regle-petits-nombres.ts";

interface View {
  name: string;
  countColumns: string[];
  plainColumns: string[];
}
const { views } = JSON.parse(readFileSync(new URL("../../../contrats/vues.json", import.meta.url), "utf8")) as { views: View[] };

test("every declared total names a view of the contract and its columns", () => {
  for (const [name, totals] of Object.entries(TOTALS)) {
    const view = views.find((v) => v.name === name);
    assert.ok(view, name);
    for (const total of totals) {
      const counts = "rowTerm" in total ? [total.column, total.rowTerm] : [total.column];
      const plain = "rowTerm" in total ? [] : [...Object.keys(total.totalRow), ...total.within];
      for (const column of counts) assert.ok(view.countColumns.includes(column), name + " " + column);
      for (const column of plain) assert.ok(view.plainColumns.includes(column), name + " " + column);
    }
  }
});

test("no total of a row is, through its terms, a term of itself", () => {
  for (const [name, totals] of Object.entries(TOTALS)) {
    const terms = (column: string): string[] => totals.flatMap((t) => ("rowTerm" in t && t.column === column ? [t.rowTerm] : []));
    const reaches = (column: string, seen: string[]): void => {
      assert.ok(!seen.includes(column), name + " " + column);
      for (const term of terms(column)) reaches(term, [...seen, column]);
    };
    for (const total of totals) reaches(total.column, []);
  }
});
