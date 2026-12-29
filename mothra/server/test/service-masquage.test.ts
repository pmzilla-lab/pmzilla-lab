// Task 15.3: the server applies the masking of the contract package to every view it serves, at one point (composerReponse).
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat, estReponseVue, schemaReponseDeVue } from "@mothra/contract";
import type { Cellule } from "@mothra/contract";
import { servirVue } from "@mothra/contract";
import Value from "typebox/value";

import { composerReponse, lireVueMasquee } from "../src/service.ts";

const CONTRAT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));

function vue(nom: string) {
  const v = CONTRAT.views.find((x) => x.name === nom);
  assert.ok(v, nom);
  return v;
}

// masking-optional D6: the application keeps one simple rule. The pair, series, complement and T3 rules are gone: no further cell is
// masked to prevent a subtraction.
test("the lead time view masks each count under the threshold and the statistics resting on it, nothing further; counts read as bigint or digit strings", () => {
  const v = vue("v_team_lead_time_throughput");
  const ligne = {
    team: "A", period: "quarter", quarter_start: "2026-01-01", throughput: 20n, items_lt: "15", lead_median_days: 3, lead_p85_days: 9,
    items_ct: 6, cycle_median_days: 4, cycle_p85_days: 8, items_old: 0, items_without_commitment: 14,
  };
  // Second row: 15 items without commitment, so items_lt and throughput are shown (D15).
  const large = { ...ligne, throughput: 40n, items_lt: "30", items_ct: 15, items_without_commitment: 25 };
  const reponse = composerReponse(v, [ligne, large], 10);
  assert.ok(estReponseVue(reponse));
  assert.ok(Value.Check(schemaReponseDeVue(v), servirVue(reponse, { afficherNoms: true })));
  const [sortie, shown] = reponse.rows;
  const masquee = { state: "masked", threshold: 10 } satisfies Cellule;
  assert.deepEqual(sortie.items_without_commitment, { state: "value", value: 14 });
  for (const col of ["throughput", "items_lt", "lead_median_days", "lead_p85_days", "items_ct", "cycle_median_days", "cycle_p85_days", "items_old"]) {
    assert.deepEqual(sortie[col], masquee, col);
  }
  for (const [col, valeur] of [["throughput", 40], ["items_lt", 30], ["items_ct", 15]] as const) {
    assert.deepEqual(shown[col], { state: "value", value: valeur }, col);
  }
});

test("a share of the blocked view is masked with its part when the part is under the threshold, not when the rest is", () => {
  const v = vue("v_team_blocked_share");
  const [reste] = composerReponse(v, [{ team: "A", quarter_start: "2026-01-01", blocked_n: 30, blocked: 23, share_percent: 76.7 }], 10).rows;
  assert.deepEqual(reste.blocked_n, { state: "value", value: 30 });
  assert.deepEqual(reste.blocked, { state: "value", value: 23 });
  assert.deepEqual(reste.share_percent, { state: "value", value: 76.7 });
  const [part] = composerReponse(v, [{ team: "A", quarter_start: "2026-01-01", blocked_n: 30, blocked: 7, share_percent: 23.3 }], 10).rows;
  assert.deepEqual(part.blocked, { state: "masked", threshold: 10 });
  assert.deepEqual(part.share_percent, { state: "masked", threshold: 10 } satisfies Cellule);
});

test("a statistic read as a numeric string is served as a value cell holding the number when its headcount is shown", () => {
  const v = vue("v_team_lead_time_throughput");
  const ligne = {
    team: "A", period: "quarter", quarter_start: "2026-01-01", throughput: 40, items_lt: 30, lead_median_days: "3.50", lead_p85_days: "9.00",
    items_ct: 20, cycle_median_days: 4, cycle_p85_days: 8, items_old: 0, items_without_commitment: 20,
  };
  const reponse = composerReponse(v, [ligne], 10);
  assert.ok(Value.Check(schemaReponseDeVue(v), servirVue(reponse, { afficherNoms: true })));
  assert.deepEqual(reponse.rows[0].lead_median_days, { state: "value", value: 3.5 });
  assert.deepEqual(reponse.columns.slice(0, 3), ["team", "period", "quarter_start"]);
});

test("lireVueMasquee reads the one view asked and keeps its throughput: the weekly view no longer masks it", async () => {
  const v = vue("v_team_lead_time_throughput");
  const debit = { team: "A", period: "quarter", quarter_start: new Date(2026, 3, 1), throughput: 23, items_lt: null, lead_median_days: null, lead_p85_days: null,
    items_ct: null, cycle_median_days: null, cycle_p85_days: null, items_old: null, items_without_commitment: null };
  const appels: string[] = [];
  const acces = {
    async lireVue(x: { name: string }) {
      appels.push(x.name);
      return [debit];
    },
  };
  assert.deepEqual((await lireVueMasquee(acces, v, 5)).rows[0].throughput, { state: "value", value: 23 });
  assert.deepEqual(appels, ["v_team_lead_time_throughput"]);
});

test("the floor still applies when no threshold above it is set", () => {
  const reponse = composerReponse(vue("v_team_status"), [{ team: "A", type: "Story", status_category: "Done", status: "Closed", tickets: 4 }], 5);
  assert.deepEqual(reponse.rows[0].tickets, { state: "masked", threshold: 5 });
});
