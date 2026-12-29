// Task 22.1 (D16, "Grouped year without the old items", R-20261105-30, R-20261106-58): the four statistics without the old items of
// v_team_lead_time_throughput, in the contract and in the one rule of the application (`appliquerRegle`, masking-optional D6): each rests on its
// headcount (items_lt for the lead time, items_ct for the cycle time) minus items_old; a NULL of the view is `no_data`. Invented rows (team A).
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat } from "../src/chargeur.ts";
import { appliquerRegle } from "../src/regle-petits-nombres.ts";
import type { LigneDeVue } from "../src/regle-petits-nombres.ts";
import type { Vue } from "../src/vues.ts";

const CONTRAT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));
const VUE = CONTRAT.views.find((v) => v.name === "v_team_lead_time_throughput") as Vue;
const NOUVELLES = ["lead_median_days_excl_old", "lead_p85_days_excl_old", "cycle_median_days_excl_old", "cycle_p85_days_excl_old"];

function ligne(n: number, m: number, c: number, o: number, stats: (number | null)[] = [2, 6, 3, 7]): LigneDeVue {
  return {
    team: "A", period: "quarter", quarter_start: "2026-01-01", throughput: n, items_lt: m, lead_median_days: 3, lead_p85_days: 9, items_ct: c,
    cycle_median_days: 4, cycle_p85_days: 8, items_old: o, items_without_commitment: n - c,
    lead_median_days_excl_old: stats[0], lead_p85_days_excl_old: stats[1], cycle_median_days_excl_old: stats[2], cycle_p85_days_excl_old: stats[3],
  };
}

const lire = (l: LigneDeVue, seuil: number | null) => appliquerRegle(VUE, [l], seuil)[0];
const masquee = (x: unknown): boolean => typeof x === "object" && x !== null && (x as { state: string }).state === "masked";

test("the contract lists the four columns after the existing statistics and adds no count", () => {
  assert.deepEqual(VUE.maskableColumns, ["lead_median_days", "lead_p85_days", "cycle_median_days", "cycle_p85_days", ...NOUVELLES]);
  assert.deepEqual(VUE.countColumns, ["throughput", "items_lt", "items_ct", "items_old", "items_without_commitment"]);
});

test("the remainder at the threshold: the four statistics are shown", () => {
  for (const [seuil, o, c] of [[5, 6, 25], [5, 0, 25], [10, 0, 20], [10, 10, 20]] as const) {
    const r = lire(ligne(30, 30, c, o), seuil);
    NOUVELLES.forEach((nom, k) => assert.deepEqual(r[nom], { state: "value", value: [2, 6, 3, 7][k] }, `${seuil} ${o} ${nom}`));
  }
});

test("items_old masked: no secondary masking, the statistics of a large remainder are shown", () => {
  const r = lire(ligne(20, 20, 15, 3), 5);
  assert.equal(masquee(r.items_old), true);
  NOUVELLES.forEach((nom, k) => assert.deepEqual(r[nom], { state: "value", value: [2, 6, 3, 7][k] }, nom));
});

test("a remainder under the threshold, or none, masks the statistic", () => {
  for (const nom of NOUVELLES) assert.equal(masquee(lire(ligne(12, 12, 12, 6), 10)[nom]), true, nom);
  for (const nom of NOUVELLES) assert.equal(masquee(lire(ligne(20, 20, 20, 20), 5)[nom]), true, nom);
  // Lead side, items_lt shown (10 items without commitment): the remainder alone decides.
  const under = lire(ligne(22, 22, 12, 15), 10);
  const at = lire(ligne(22, 22, 12, 12), 10);
  assert.deepEqual(under.items_lt, { state: "value", value: 22 });
  assert.deepEqual(at.items_lt, { state: "value", value: 22 });
  for (const [k, nom] of NOUVELLES.slice(0, 2).entries()) {
    assert.equal(masquee(under[nom]), true, nom);
    assert.deepEqual(at[nom], { state: "value", value: [2, 6][k] }, nom);
  }
});

test("a masked headcount masks its statistics only", () => {
  const r = lire(ligne(40, 7, 30, 0), 10);
  assert.equal(masquee(r.items_lt), true);
  assert.equal(masquee(r.lead_median_days_excl_old), true);
  assert.equal(masquee(r.lead_p85_days_excl_old), true);
  assert.deepEqual(r.cycle_median_days_excl_old, { state: "value", value: 3 });
  assert.deepEqual(r.cycle_p85_days_excl_old, { state: "value", value: 7 });
});

test("a NULL statistic is no_data, and the existing statistics are untouched", () => {
  const r = lire(ligne(30, 30, 25, 3, [null, null, null, null]), 5);
  for (const nom of NOUVELLES) assert.deepEqual(r[nom], { state: "no_data" }, nom);
  assert.deepEqual(r.lead_median_days, { state: "value", value: 3 });
  assert.deepEqual(r.cycle_p85_days, { state: "value", value: 8 });
});
