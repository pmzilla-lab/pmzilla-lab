// Change mothra-conviction-hypothesis-criterion, slice 0, task 3.1 (design D5), written before the code. The sheet answer carries the criterion of its kind,
// computed by the service layer from the threshold history, frozen with a published version; no request writes it. Synthetic rows, invented team and
// figures, no database: the double of the storage and the fake access of the views (invented fixtures).
// Scenarios: "Counter-hypothesis not writable", "Threshold changed after publication", "No computation outside the
// service layer", "Older published version", "Criterion after the reading" (the verdict does not change). Replaces: nothing.
// Removal: permanent while Mothra serves these convictions.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";
import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { empreinte } from "../src/fiches/depot.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const DATE = "2026-10-05";
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTEUR = { "x-mothra-user": "agile-lead-1" };
const RELECTEUR = { "x-mothra-user": "agile-lead-2" };
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic" };
const COMPLETE = { chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE, managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };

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
  const { app } = construireServeur({
    contrat, acces: a, lireSeuil: async () => 5, journal: false,
    fiches: { depot, calculerCorps: calcul.calculerCorps, verifierCreation: calcul.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  return { app, calcul };
}
async function appeler(app: ReturnType<typeof monter>["app"], method: "GET" | "POST" | "PATCH", url: string, headers: Record<string, string> = AUTEUR, payload?: unknown) {
  const r = await app.inject({ method, url, headers, payload: payload as object | undefined });
  return { statut: r.statusCode, corps: r.json() as Record<string, any>, brut: r.body };
}
const calculer = async (depot: DepotMemoire, calcul: ReturnType<typeof monter>["calcul"], chart: string) => {
  const id = await depot.creer({ chart, scope: SCOPE, dataDate: DATE, createdBy: "agile-lead-1" });
  return calcul.calculerCorps({ id, chart, scope: SCOPE, dataDate: DATE });
};

// ---- the criterion is computed by the service layer from the threshold history ------------------------------------------------

test("a hypothesis 1 body carries its criterion: set, the adopted values of each rule, the criterion date, no mark when the thresholds precede the sheet", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { calcul } = monter(depot);
  const corps = (await calculer(depot, calcul, "lead_cycle_h1")) as Record<string, any>;
  const critere = corps.criterion;
  assert.ok(critere !== undefined, "the body carries a criterion");
  assert.equal(critere.state, "set");
  assert.equal(critere.setOn, "2026-10-27");
  assert.equal(critere.setAfterReading, false);
  assert.deepEqual(critere.missing, []);
  assert.deepEqual(critere.rules.holds.values, { h1_upper: 3 });
  assert.deepEqual(critere.rules.fails.values, { h1_lower: 1.5 });
  assert.deepEqual(critere.rules.sample.values, { sample_median_min_items: 10, sample_p85_min_items: 20 });
});

test("scenario Criterion after the reading: thresholds set on or after the day the sheet was created carry the mark, and the verdict is the one of the same data without it", async () => {
  const avant = await depotAvecSeuils("2026-10-27", "2026-10-30");
  const apres = await depotAvecSeuils("2026-11-10", "2026-11-10");
  const a = monter(avant);
  const b = monter(apres);
  const sans = (await calculer(avant, a.calcul, "lead_cycle_h1")) as Record<string, any>;
  const avec = (await calculer(apres, b.calcul, "lead_cycle_h1")) as Record<string, any>;
  assert.equal(sans.criterion?.setAfterReading, false);
  assert.equal(avec.criterion?.setAfterReading, true, "2026-11-10 is the day of the first reading: it counts as after it");
  assert.equal(avec.verdict, sans.verdict);
  assert.deepEqual(avec.verdictReasons, sans.verdictReasons);
});

test("a hypothesis 5 body carries the criterion of its own kind, set from the history, never the one of hypothesis 1", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { calcul } = monter(depot);
  const corps = (await calculer(depot, calcul, "lead_cycle_h5")) as Record<string, any>;
  assert.equal(corps.criterion?.state, "set");
  assert.equal(corps.criterion?.setOn, "2026-10-27");
  assert.deepEqual(corps.criterion?.missing, []);
  assert.equal(corps.criterion?.rules.holds.key, "conviction.criterion.lead_cycle_h5.holds");
  assert.deepEqual(corps.criterion?.rules.holds.values, { h5_band: 0.2, h5_floor: 0.8, attachment_threshold_points: 10 });
});

// ---- freezing (scenario Threshold changed after publication) ---------------------------------------------------------------------

test("a published version freezes its criterion with its fingerprint: a threshold replaced afterwards changes neither the values nor the date it shows", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { app } = monter(depot);
  const cree = await appeler(app, "POST", "/api/sheets", AUTEUR, COMPLETE);
  assert.equal(cree.statut, 200, cree.brut);
  const id = String(cree.corps.id);
  assert.equal((await appeler(app, "POST", "/api/sheets/" + id + "/review", RELECTEUR, readContent())).statut, 200);
  const publie = await appeler(app, "POST", "/api/sheets/" + id + "/publish", AUTEUR);
  assert.equal(publie.statut, 200, publie.brut);
  const figee = depot.fiches.get(id)?.published;
  const contenu = figee?.content as Record<string, any> | undefined;
  assert.ok(contenu?.criterion !== undefined, "the frozen content holds the criterion");
  assert.deepEqual(contenu?.criterion.rules.holds.values, { h1_upper: 3 });
  assert.equal(figee?.fingerprint, empreinte(figee?.content), "the criterion is part of the fingerprinted content");
  await depot.ajouterSeuil({ code: "h1_upper", value: 4, setOn: "2026-11-12", setBy: "author-1", setByRole: "author" });
  const relu = await appeler(app, "GET", "/api/sheets/" + id);
  assert.equal(relu.statut, 200);
  assert.deepEqual(relu.corps.criterion.rules.holds.values, { h1_upper: 3 });
  assert.equal(relu.corps.criterion.setOn, "2026-10-27");
  await app.close();
});

test("scenario Older published version: a version frozen without a criterion is read back without one, never rebuilt from the current thresholds", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { app } = construireAvecDouble(depot, () => corpsSynthetique());
  const cree = await appeler(app, "POST", "/api/sheets", AUTEUR, { ...COMPLETE, scope: "team-a" });
  const id = String(cree.corps.id);
  await appeler(app, "POST", "/api/sheets/" + id + "/review", RELECTEUR, readContent());
  assert.equal((await appeler(app, "POST", "/api/sheets/" + id + "/publish", AUTEUR)).statut, 200);
  const relu = await appeler(app, "GET", "/api/sheets/" + id);
  assert.equal(relu.statut, 200);
  assert.equal("criterion" in relu.corps, false);
  await app.close();
});

// ---- the answer of a body computed by the service layer ------------------------------------------------------------------------------

function construireAvecDouble(depot: DepotMemoire, corps: () => unknown) {
  return construireServeur({
    contrat, acces: acces(), lireSeuil: async () => 5, journal: false,
    fiches: { depot, calculerCorps: async () => corps() as never, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
}

test("the answer keeps the criterion, with its rules, values and date, and the criterion holds no count", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { calcul } = monter(depot);
  const complet = (await calculer(depot, calcul, "lead_cycle_h1")) as Record<string, any>;
  const { app } = construireAvecDouble(depot, () => ({ ...complet }));
  const cree = await appeler(app, "POST", "/api/sheets", AUTEUR, { ...COMPLETE, scope: "team-a" });
  const lu = await appeler(app, "GET", "/api/sheets/" + String(cree.corps.id));
  assert.equal(lu.statut, 200, lu.brut);
  assert.ok(lu.corps.criterion !== undefined, "the answer carries the criterion");
  assert.equal(lu.corps.criterion.state, "set");
  assert.equal(lu.corps.criterion.setOn, "2026-10-27");
  assert.deepEqual(lu.corps.criterion.rules.holds.values, { h1_upper: 3 });
  assert.deepEqual(lu.corps.criterion.rules.fails.values, { h1_lower: 1.5 });
  assert.equal(/"(items|count|tasks_done)[a-z_]*"/.test(JSON.stringify(lu.corps.criterion)), false, "the criterion holds no count");
  await app.close();
});

// ---- the request never writes it (scenario Counter-hypothesis not writable) ----------------------------------------------------------

test("scenario Counter-hypothesis not writable: creating or changing a sheet with counter_hypothesis or criterion answers 400 INVALID_REQUEST and stores nothing", async () => {
  const depot = await depotAvecSeuils("2026-10-27");
  const { app } = monter(depot);
  for (const champ of ["counter_hypothesis", "criterion"]) {
    const r = await appeler(app, "POST", "/api/sheets", AUTEUR, { ...COMPLETE, [champ]: { text: "x", lang: "en" } });
    assert.equal(r.statut, 400, champ);
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" }, champ);
  }
  assert.equal(depot.fiches.size, 0, "nothing stored for the refused requests");
  const cree = await appeler(app, "POST", "/api/sheets", AUTEUR, COMPLETE);
  const id = String(cree.corps.id);
  const avant = structuredClone(depot.fiches.get(id));
  for (const champ of ["counter_hypothesis", "criterion"]) {
    const r = await appeler(app, "PATCH", "/api/sheets/" + id, AUTEUR, { [champ]: { text: "x", lang: "en" } });
    assert.equal(r.statut, 400, champ);
  }
  assert.deepEqual(depot.fiches.get(id), avant);
  await app.close();
});

// ---- scenario No computation outside the service layer ----------------------------------------------------------------------------------

function sources(dossier: string): string[] {
  return readdirSync(dossier).flatMap((nom) => {
    const chemin = join(dossier, nom);
    if (nom === "node_modules") return [];
    if (statSync(chemin).isDirectory()) return sources(chemin);
    return /\.(ts|tsx)$/.test(nom) ? [chemin] : [];
  });
}

test("scenario No computation outside the service layer: the routes and the front never call criterionOfSheet, the service layer of the server does", () => {
  const racine = new URL("../../", import.meta.url).pathname;
  const hors = [...sources(join(racine, "server/src/routes")), ...sources(join(racine, "front/src"))].filter((f) => readFileSync(f, "utf8").includes("criterionOfSheet"));
  assert.deepEqual(hors.map((f) => f.slice(racine.length)), []);
  const service = [join(racine, "server/src/fiches/corps.ts"), join(racine, "server/src/service.ts")].filter((f) => readFileSync(f, "utf8").includes("criterionOfSheet"));
  assert.equal(service.length > 0, true, "the service layer calls the contract function");
});
