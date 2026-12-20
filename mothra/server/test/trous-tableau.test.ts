// Change mothra-curve-gaps, slice 2, task 3.1 (row S1 of "Tests"; design D2, D5): the dashboard computation of the server completes the window of a team that has
// no row for a quarter, and the sheet body of the same view double does not. Raw rows through a fake view access, as the database gives them; the masking is the one
// of the service. Written before the code by the tester, without reading the code. Invented team and figures; no database, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";
import type { ReponseLeadCycle, Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { creerCalculTableau } from "../src/fiches/tableau.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { servirTableau } from "../src/service.ts";
import { SENTINELLE, contrat, refusSynthetique } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const DATE = "2027-05-10"; // the window: the quarters starting 2026-07-01, 2026-10-01 and 2027-01-01
const FENETRE = ["2026-07-01", "2026-10-01", "2027-01-01"];
const PRESENTS = ["2026-07-01", "2027-01-01"]; // the team has no row for the quarter starting 2026-10-01
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const GAP = { quarter: "2026-Q4", state: "no_data" };

class AccesParVue implements AccesVues {
  lignes = new Map<string, LigneBase[]>();
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    return this.lignes.get(vue.name) ?? [];
  }
}

function brute(debut: string | null): LigneBase {
  return {
    team: "team-a",
    period: debut === null ? "pooled_year" : "quarter",
    quarter_start: debut,
    throughput: 30,
    items_lt: 30,
    items_ct: 30,
    items_old: 5,
    items_without_commitment: 0,
    lead_median_days: 15,
    lead_p85_days: 30,
    cycle_median_days: 10,
    cycle_p85_days: 20,
    lead_median_days_excl_old: 15,
    lead_p85_days_excl_old: 30,
    cycle_median_days_excl_old: 10,
    cycle_p85_days_excl_old: 20,
    ticket_key: SENTINELLE, // a column the contract does not list: it must never come out
  };
}

function acces(): AccesParVue {
  const a = new AccesParVue();
  a.lignes.set("v_team_lead_time_throughput", [...PRESENTS.map(brute), brute(null)]);
  a.lignes.set("v_task_without_team_share", FENETRE.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })));
  a.lignes.set("v_unplanned_share", FENETRE.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })));
  a.lignes.set("v_team_ready_queue", [{ team: "team-a", quarter_start: FENETRE[2], ready: 12 }]);
  a.lignes.set("v_team_blocked_share", [{ team: "team-a", quarter_start: FENETRE[2], blocked_n: 30, blocked: 9, share_percent: 30 }]);
  return a;
}

const SEUILS: Array<[string, number]> = [
  ["h5_band", 0.2],
  ["h5_double_band", 0.4],
  ["h5_run_rises", 2],
  ["h5_run_min_cumulative_rise", 0.1],
  ["h5_floor", 0.8],
  ["h5_low_floor", 0.6],
  ["h1_lower", 1.5],
  ["h1_upper", 3],
  ["attachment_threshold_points", 10],
  ["sample_median_min_items", 10],
  ["sample_p85_min_items", 20],
];

async function depotAvecSeuils(): Promise<DepotMemoire> {
  const depot = new DepotMemoire();
  for (const [code, value] of SEUILS) await depot.ajouterSeuil({ code, value, setOn: "2027-04-27", setBy: "author-1", setByRole: "author" });
  return depot;
}

function calculTableau(a: AccesParVue, depot: DepotMemoire) {
  return creerCalculTableau({ acces: a, contrat, seuil: 5, depot, identifiantEquipe, aujourdhui: () => DATE, refus: refusSynthetique() });
}

test("S1 the dashboard computation serves the gap point of the quarter without a row, in window order, the pooled year last", async () => {
  const reponse = await calculTableau(acces(), await depotAvecSeuils()).calculerTableau();
  const points = reponse.teams[0].points;
  assert.deepEqual(points.map((p) => p.quarter), ["2026-Q3", "2026-Q4", "2027-Q1", "pooled_year"]);
  assert.deepEqual(points[1], GAP);
  assert.deepEqual(Object.keys(points[1]).sort(), ["quarter", "state"]);
});

test("S1 the dashboard route serves the same gap point, and no column beyond the contract", async () => {
  const a = acces();
  const depot = await depotAvecSeuils();
  const calcul = calculTableau(a, depot);
  const { app } = construireServeur({
    contrat,
    acces: a,
    reglageSeuil: null,
    journal: false,
    refus: refusSynthetique(),
    tableaux: { ...calcul, mode: { jeu: "synthetic", comptesAutorises: false } },
  });
  const r = await app.inject({ method: "GET", url: "/api/dashboards/lead_cycle" });
  assert.equal(r.statusCode, 200);
  const corps = r.json() as ReponseLeadCycle;
  assert.deepEqual(corps.teams[0].points[1], GAP);
  assert.ok(!r.body.includes(SENTINELLE));
  await app.close();
});

test("S1 servirTableau passes the gap point through in the reduced form of real data", async () => {
  const reponse = await calculTableau(acces(), await depotAvecSeuils()).calculerTableau();
  const reduite = servirTableau(reponse, { jeu: "real", comptesAutorises: false });
  assert.deepEqual(reduite.teams[0].points[1], GAP);
  assert.ok(!JSON.stringify(reduite).includes('"items"'));
});

test("S1 the sheet body of the same view double holds no gap point: the sheet is not completed", async () => {
  const a = acces();
  const depot = await depotAvecSeuils();
  const calcul = creerCalculCorps({ acces: a, contrat, seuil: 5, depot, identifiantEquipe, mode: { jeu: "synthetic", comptesAutorises: false }, refus: refusSynthetique() });
  const id = await depot.creer({ chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE, createdBy: "agile-lead-1" });
  const corps = await calcul.calculerCorps({ id, chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE });
  assert.ok(!JSON.stringify(corps).includes("no_data"), "no gap point anywhere in the body");
  assert.deepEqual(corps.chart?.quarters.map((p) => p.quarter).sort(), ["2026-Q3", "2027-Q1"], "the sheet keeps the quarters the view gave");
});
