// Reading 2 of the WIP-age conviction on the server (mothra-conviction-wip-age, slice 1, tasks 9.2 and 10.1): the service layer reads the two month-end views of
// the application and hands them to the contract; no masking when the option is off (design D5); the generic route never serves them (D9).
// Store double, invented figures, no database. Replaces: the masking and the refusal of the two views (decision of the author of 2026-12-23).
// Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";

import { ACCESS_KEY_HEADER } from "../src/cle-acces.ts";
import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerServiceAgeTravail } from "../src/fiches/age-travail.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const VIEWS = ["v_wip_age_monthly", "v_wip_cycle_time_reference"];
const THRESHOLDS: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
];
const monthRow = (month_end: string): LigneBase => ({
  month_end, wip_n: 12, atypical_n: 9, dormant_n: 6, start_unknown_n: 6, defects_wip_n: 6,
  median_age_days: 30, p85_age_days: null, median_age_without_atypical_days: null,
});
const ROWS: Record<string, LigneBase[]> = {
  v_wip_flow_weekly: [{ week: "pooled_year", started_n: 27, finished_n: 19, abandoned_n: 11, defects_started_n: 13, defects_finished_n: 11, defects_abandoned_n: 10 }],
  v_wip_age_monthly: [monthRow("2026-08-31"), monthRow("2026-09-30")],
  v_wip_cycle_time_reference: [{ period: "pooled_year", p85_cycle_days: 40 }],
};

class Access implements AccesVues {
  read: string[] = [];
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.read.push(vue.name);
    return ROWS[vue.name] ?? [];
  }
}

test("reading 2 is served: with masking off the body holds every count of the month ends and the reference P85", async () => {
  const depot = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const access = new Access();
  const service = creerServiceAgeTravail({
    acces: access, contrat, lireSeuil: async () => null, depot, identifiantEquipe: (x) => x,
    mode: { jeu: "synthetic" },
  });
  const body = (await service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: "2026-10-05" })) as unknown as {
    ageSnapshot: { monthEnds: Array<Record<string, unknown>>; referenceP85?: unknown };
  };
  for (const name of VIEWS) assert.ok(access.read.includes(name), name + " is read");
  assert.deepEqual(body.ageSnapshot.monthEnds.map((m) => m.monthEnd), ["2026-08-31", "2026-09-30"]);
  assert.deepEqual(body.ageSnapshot.monthEnds[1].wip, { state: "value", value: 12 });
  assert.deepEqual(body.ageSnapshot.monthEnds[1].atypical, { state: "value", value: 9 });
  assert.deepEqual(body.ageSnapshot.monthEnds[1].dormant, { state: "value", value: 6 });
  assert.deepEqual(body.ageSnapshot.monthEnds[1].p85Age, { state: "no_data" });
  assert.deepEqual(body.ageSnapshot.referenceP85, { state: "value", value: 40 });
});

// The real dataset is served behind the access key of the start: the key is given, so the answer is the one of the route, not of the guard.
test("scenario Month-end views outside the generic route: synthetic then real, 404 UNKNOWN_VIEW and nothing is read", async () => {
  for (const [dataset, accessKey] of [["synthetic", null], ["real", "invented-access-key"]] as const) {
    const access = new Access();
    const { app } = construireServeur({ contrat, acces: access, journal: false, accessKey });
    const headers: Record<string, string> = accessKey === null ? {} : { [ACCESS_KEY_HEADER]: accessKey };
    for (const name of VIEWS) {
      const answer = await app.inject({ method: "GET", url: "/api/views/" + name, headers });
      assert.equal(answer.statusCode, 404, dataset + " " + name);
      assert.deepEqual(answer.json(), { error: "UNKNOWN_VIEW" }, dataset + " " + name);
    }
    await app.close();
    assert.deepEqual(access.read, [], dataset);
  }
});
