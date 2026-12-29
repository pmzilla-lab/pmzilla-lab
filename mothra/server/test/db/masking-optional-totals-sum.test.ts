// masking-optional D15, blocker P5 of the review of the branch (guard, no scenario), written by the tester agent: on the synthetic dataset, each total
// the contract declares equals the sum of its terms, with at least one non-zero total per view. Throwaway database only; skipped without
// tools/dbtest.sh.
import assert from "node:assert/strict";
import { test } from "node:test";

import { TOTALS } from "@mothra/contract";
import { lireEnvironnement } from "../../src/config/index.ts";
import type { LigneBase } from "../../src/db/acces.ts";
import { creerAccesPostgres } from "../../src/db/base.ts";
import { contrat, sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();

// A total of a row over a term of the same row: the other part is the items without commitment, which the view gives.
const sum = (values: unknown[]): number => values.reduce<number>((a, b) => a + Number(b), 0);

test("each declared total equals the sum of its terms on the synthetic dataset, with a non-zero total per view", { skip: saut }, async () => {
  const base = await creerBaseJetable(lireEnvironnement(), undefined, { tranche1: true });
  const access = creerAccesPostgres(base.configuration());
  try {
    const declared = Object.entries(TOTALS).filter(([, totals]) => totals.length > 0);
    assert.ok(declared.length > 0);
    for (const [name, totals] of declared) {
      const rows: LigneBase[] = await access.lireVue(contrat.views.find((v) => v.name === name)!);
      let nonZero = 0;
      for (const total of totals) {
        if ("rowTerm" in total) {
          for (const row of rows) {
            assert.equal(Number(row[total.column]), sum([row[total.rowTerm], row.items_without_commitment]), name + " " + total.column);
            nonZero += Number(row[total.column]) > 0 ? 1 : 0;
          }
          continue;
        }
        const isTotal = (r: LigneBase): boolean => Object.entries(total.totalRow).every(([key, value]) => r[key] === value);
        for (const row of rows.filter(isTotal)) {
          const terms: LigneBase[] = rows.filter((other) => !isTotal(other) && total.within.every((key) => String(other[key]) === String(row[key])));
          assert.equal(Number(row[total.column]), sum(terms.map((r) => r[total.column])), name + " " + total.column);
          nonZero += Number(row[total.column]) > 0 ? 1 : 0;
        }
      }
      assert.ok(nonZero > 0, name + ": no non-zero total");
    }
  } finally {
    await access.fermer();
    await base.supprimer();
  }
});
