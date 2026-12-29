// Optional masking of small numbers (change masking-optional, design D3 and D6): the one simple rule, applied by the server to the rows of a
// view and to a frozen body. `null` is masking off. Synthetic rows only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat } from "../src/chargeur.ts";
import { appliquerRegle, masquerCorps } from "../src/regle-petits-nombres.ts";
import type { Vue } from "../src/vues.ts";
import { fiche } from "./fiche-de-vues.ts";

const CONTRAT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));
const vue = (nom: string): Vue => {
  const v = CONTRAT.views.find((x) => x.name === nom);
  assert.ok(v, nom);
  return v;
};
const valeur = (value: number) => ({ state: "value", value });
const masquee = (threshold: number) => ({ state: "masked", threshold });
const DEBIT = vue("v_team_lead_time_throughput");
const ligne = (surcharge: Record<string, number | string | null> = {}) => ({
  team: "team-a",
  period: "quarter",
  quarter_start: "2026-07-01",
  throughput: 10,
  items_lt: 4,
  items_ct: 6,
  items_old: 0,
  items_without_commitment: 1,
  lead_median_days: 12.5,
  lead_p85_days: 20,
  cycle_median_days: 7,
  cycle_p85_days: 9,
  lead_median_days_excl_old: 12.5,
  lead_p85_days_excl_old: 20,
  cycle_median_days_excl_old: 7,
  cycle_p85_days_excl_old: 9,
  ...surcharge,
});

test("Small counts shown: with masking off, 0, 1 and 4 are value cells", () => {
  const [r] = appliquerRegle(DEBIT, [ligne()], null);
  assert.deepEqual(r.items_old, valeur(0));
  assert.deepEqual(r.items_without_commitment, valeur(1));
  assert.deepEqual(r.items_lt, valeur(4));
  assert.deepEqual(r.lead_median_days, valeur(12.5));
});

test("NULL from the database is no_data, with or without a threshold", () => {
  for (const seuil of [null, 5]) {
    const [r] = appliquerRegle(DEBIT, [ligne({ items_ct: null, cycle_median_days: null })], seuil);
    assert.deepEqual(r.items_ct, { state: "no_data" });
    assert.deepEqual(r.cycle_median_days, { state: "no_data" });
  }
});

test("Value absent from the answer: a count of 4 and its median are masked at 5", () => {
  const [r] = appliquerRegle(DEBIT, [ligne()], 5);
  assert.deepEqual(r.items_lt, masquee(5));
  assert.deepEqual(r.lead_median_days, masquee(5));
  assert.deepEqual(r.lead_p85_days, masquee(5));
  assert.equal(JSON.stringify(r).includes("12.5"), false);
  assert.deepEqual(r.cycle_median_days, valeur(7));
});

test("Activation at 3, zero masked too: 0 and 2 are masked, 3 is shown", () => {
  const [r] = appliquerRegle(DEBIT, [ligne({ items_old: 0, items_without_commitment: 2, items_lt: 3 })], 3);
  assert.deepEqual(r.items_old, masquee(3));
  assert.deepEqual(r.items_without_commitment, masquee(3));
  assert.deepEqual(r.items_lt, valeur(3));
});

test("Activation at 5: a count of 4 is masked and a count of 5 is shown", () => {
  const [r] = appliquerRegle(DEBIT, [ligne({ items_lt: 4, items_ct: 5 })], 5);
  assert.deepEqual(r.items_lt, masquee(5));
  assert.deepEqual(r.items_ct, valeur(5));
});

test("Neighbour stays visible: 6 and the total 10 are shown next to a masked 4", () => {
  const [r] = appliquerRegle(DEBIT, [ligne({ items_lt: 4, items_ct: 6, throughput: 10 })], 5);
  assert.deepEqual(r.items_lt, masquee(5));
  assert.deepEqual(r.items_ct, valeur(6));
  assert.deepEqual(r.throughput, valeur(10));
});

test("a share is masked when its part or its whole is under the number", () => {
  const bloque = vue("v_team_blocked_share");
  const lire = (blocked: number, blocked_n: number) =>
    appliquerRegle(bloque, [{ team: "team-a", quarter_start: "2026-07-01", blocked, blocked_n, share_percent: 31 }], 5)[0];
  assert.deepEqual(lire(4, 30).share_percent, masquee(5));
  assert.deepEqual(lire(2, 4).share_percent, masquee(5));
  assert.deepEqual(lire(9, 30).share_percent, valeur(31));
});

test("a column that is not a count, a statistic or a share keeps its plain value", () => {
  const [r] = appliquerRegle(DEBIT, [ligne()], 20);
  assert.equal(r.team, "team-a");
  assert.equal(r.quarter_start, "2026-07-01");
});

const corpsDeTemoin = () => {
  const options = { ltN: 15, ctN: 15, lm: 137 };
  return fiche("lead_cycle_h1", [options, options, options], options);
};

test("Deactivation on a frozen body: with no threshold the body is unchanged", () => {
  const corps = corpsDeTemoin();
  assert.deepEqual(masquerCorps(corps, null), corps);
});

test("Sheet frozen before the activation: its small numbers are masked at reading and the stored body is unchanged", () => {
  const corps = corpsDeTemoin();
  const stocke = JSON.stringify(corps);
  assert.ok(stocke.includes("137"));
  const servi = masquerCorps(corps, 20);
  assert.equal(JSON.stringify(servi).includes("137"), false);
  assert.ok(JSON.stringify(servi).includes('"masked"'));
  assert.notEqual(corps.verdict, "masked", "control: the stored verdict is shown");
  assert.deepEqual([servi.verdict, (servi as { verdictHidden?: string }).verdictHidden], ["masked", "other_masking_setting"]);
  assert.equal(JSON.stringify(corps), stocke);
});

test("Cell frozen masked: it stays masked with masking off and no value is computed for it", () => {
  const options = { ltN: 15, ctN: 15, lm: "m" as const };
  const corps = fiche("lead_cycle_h1", [options, options, options], options);
  const servi = masquerCorps(corps, null);
  assert.deepEqual(servi, corps);
  assert.ok(JSON.stringify(servi).includes('"masked"'));
});
