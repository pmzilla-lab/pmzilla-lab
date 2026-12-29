// Change mothra-conviction-hypothesis-criterion, slice 1, task 5.1 (design D5), written before the code. Invented figures, no team, no key, no name.
// Scenario "Every served conviction kind declares its validation criterion" through the service layer, hypothesis 5 (same fixtures as
// criterion-sheet.test.ts). The governance wait has no body built by the server today: nothing to test here for it. Replaces: nothing. Removal: permanent.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";
import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const DATE = "2026-10-05";
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic" };

class AccesParVue implements AccesVues {
  lignes = new Map<string, LigneBase[]>();
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    return this.lignes.get(vue.name) ?? [];
  }
}
function brute(debut: string | null): LigneBase {
  return {
    team: "team-a", period: debut === null ? "pooled_year" : "quarter", quarter_start: debut, throughput: 40, items_lt: 40, items_ct: 40, items_old: 0, items_without_commitment: 40,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  };
}
function acces(): AccesParVue {
  const a = new AccesParVue();
  a.lignes.set("v_team_lead_time_throughput", [...DEBUTS.map(brute), brute(null)]);
  a.lignes.set("v_task_without_team_share", DEBUTS.map((d) => ({ quarter_start: d, tasks_done: 40, tasks_without_team: 8, share_percent: 20 })));
  a.lignes.set("v_unplanned_share", DEBUTS.map((d) => ({ quarter_start: d, unplanned: 5, unplanned_n: 40, share_percent: 12.5 })));
  a.lignes.set("v_team_ready_queue", [{ team: "team-a", quarter_start: DEBUTS[2], ready: 6 }]);
  a.lignes.set("v_team_blocked_share", [{ team: "team-a", quarter_start: DEBUTS[2], blocked_n: 40, blocked: 12, share_percent: 30 }]);
  return a;
}
const SEUILS: Array<[string, number]> = [
  ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
];
async function depotAvecSeuils(setOn: string, aujourdHui = "2026-10-30"): Promise<DepotMemoire> {
  const depot = new DepotMemoire();
  depot.aujourdHui = aujourdHui;
  for (const [code, value] of SEUILS) await depot.ajouterSeuil({ code, value, setOn, setBy: "author-1", setByRole: "author" });
  return depot;
}
function monter(depot: DepotMemoire) {
  const a = acces();
  const calcul = creerCalculCorps({ acces: a, contrat, lireSeuil: async () => 5, depot, identifiantEquipe, mode: SYNTHETIQUE });
  return { calcul };
}
const calculer = async (depot: DepotMemoire, calcul: ReturnType<typeof monter>["calcul"], chart: string) => {
  const id = await depot.creer({ chart, scope: SCOPE, dataDate: DATE, createdBy: "agile-lead-1" });
  return calcul.calculerCorps({ id, chart, scope: SCOPE, dataDate: DATE });
};

test("a hypothesis 5 body carries its criterion: set, the adopted values of each rule of the design (D2), the criterion date", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { calcul } = monter(depot);
  const corps = (await calculer(depot, calcul, "lead_cycle_h5")) as Record<string, any>;
  assert.equal(corps.criterion?.state, "set");
  assert.equal(corps.criterion?.setOn, "2026-10-27");
  assert.deepEqual(corps.criterion?.rules.holds.values, { h5_band: 0.2, h5_floor: 0.8, attachment_threshold_points: 10 });
  assert.deepEqual(corps.criterion?.rules.fails.values, { h5_double_band: 0.4, h5_run_rises: 2, h5_run_min_cumulative_rise: 0.1, h5_low_floor: 0.6 });
  assert.deepEqual(corps.criterion?.rules.sample.values, { sample_median_min_items: 10, sample_p85_min_items: 20 });
});
