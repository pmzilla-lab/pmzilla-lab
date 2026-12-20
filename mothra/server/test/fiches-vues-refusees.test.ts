// Task 15.4a of the refusal of the closed views, frozen sheets (design V6; R-20261123-29 G4, R-20261124-20): on real data a sheet whose chart reads a
// closed view is not served from its stored body, not reviewed, not frozen; the stored row is never changed; the list of sheets still answers; on
// the synthetic dataset every sheet is served as before. A sheet frozen on the synthetic dataset is replayed by a server of the real dataset over
// the same storage double. Invented team and figures.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { RefusVueFermee } from "@mothra/contract";
import type { ListeVuesRefusees, Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat, refusReel, refusSynthetique } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const S1 = 7919;
const S2 = 6007;
const S3 = 4999;
const DATE = "2026-10-05";
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const REEL: ModeDonnees = { jeu: "real", comptesAutorises: false };
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic", comptesAutorises: true };
const CORPS_REFUS = { error: "MASKING_REFUSED", reason: "masking_not_guaranteed" };
const auteur = { "x-mothra-user": "agile-lead-1" };
const relecteur = { "x-mothra-user": "agile-lead-2" };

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
    throughput: S1,
    items_lt: S1,
    items_ct: debut === null ? S3 : S1,
    items_old: 0,
    items_without_commitment: S1,
    lead_median_days: 15,
    lead_p85_days: 30,
    cycle_median_days: 10,
    cycle_p85_days: 20,
    lead_median_days_excl_old: 15,
    lead_p85_days_excl_old: 30,
    cycle_median_days_excl_old: 10,
    cycle_p85_days_excl_old: 20,
  };
}

function acces(): AccesParVue {
  const a = new AccesParVue();
  a.lignes.set("v_team_lead_time_throughput", [...DEBUTS.map(brute), brute(null)]);
  a.lignes.set("v_task_without_team_share", DEBUTS.map((d) => ({ quarter_start: d, tasks_done: S3, tasks_without_team: S3, share_percent: 20 })));
  a.lignes.set("v_unplanned_share", DEBUTS.map((d) => ({ quarter_start: d, unplanned: S3, unplanned_n: S3, share_percent: 12.5 })));
  a.lignes.set("v_team_ready_queue", [{ team: "team-a", quarter_start: DEBUTS[2], ready: S2 }]);
  a.lignes.set("v_team_blocked_share", [{ team: "team-a", quarter_start: DEBUTS[2], blocked_n: S1, blocked: S2, share_percent: 30 }]);
  return a;
}

async function depotAvecSeuils(): Promise<DepotMemoire> {
  const depot = new DepotMemoire();
  for (const [code, value] of SEUILS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  return depot;
}

const sentinelles = (x: unknown): string[] => [S1, S2, S3].map(String).filter((s) => new RegExp(`(?<![0-9.])${s}(?![0-9])`).test(JSON.stringify(x)));

function monter(depot: DepotMemoire, mode: ModeDonnees, refus: Parameters<typeof creerCalculCorps>[0]["refus"]) {
  const a = acces();
  const calcul = creerCalculCorps({ acces: a, contrat, seuil: 5, depot, identifiantEquipe, mode, refus });
  const { app } = construireServeur({
    contrat,
    acces: a,
    reglageSeuil: null,
    journal: false,
    refus,
    fiches: {
      depot,
      calculerCorps: calcul.calculerCorps,
      verifierCreation: calcul.verifierCreation,
      verifierLecture: calcul.verifierLecture,
      motifsNoms: [],
      reduite: mode.jeu === "real",
      aujourdhui: () => "2026-11-12",
    },
  });
  return { app, calcul };
}

// A sheet of the lead time chart frozen on the synthetic dataset, through the routes: the storage then holds its published body.
async function fiche(depot: DepotMemoire, jusqua: "draft" | "reviewed" | "published"): Promise<string> {
  const { app } = monter(depot, SYNTHETIQUE, refusSynthetique());
  const cree = await app.inject({
    method: "POST",
    url: "/api/sheets",
    headers: auteur,
    payload: { chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE, managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } },
  });
  assert.equal(cree.statusCode, 200);
  const id = (cree.json() as { id: string }).id;
  if (jusqua !== "draft") assert.equal((await app.inject({ method: "POST", url: `/api/sheets/${id}/review`, headers: relecteur })).statusCode, 200);
  if (jusqua === "published") assert.equal((await app.inject({ method: "POST", url: `/api/sheets/${id}/publish`, headers: auteur })).statusCode, 200);
  await app.close();
  return id;
}

test("on the synthetic dataset a frozen sheet is served as before, counts included", async () => {
  const depot = await depotAvecSeuils();
  const id = await fiche(depot, "published");
  const { app } = monter(depot, SYNTHETIQUE, refusSynthetique());
  const r = await app.inject({ method: "GET", url: `/api/sheets/${id}` });
  assert.equal(r.statusCode, 200);
  assert.ok(sentinelles(r.json()).length > 0);
  await app.close();
});

test("on real data the reading of a frozen sheet of the lead time chart answers 500 MASKING_REFUSED with no body, and the stored row is unchanged", async () => {
  const depot = await depotAvecSeuils();
  const id = await fiche(depot, "published");
  const avant = structuredClone(depot.fiches.get(id));
  const { app } = monter(depot, REEL, refusReel());
  const r = await app.inject({ method: "GET", url: `/api/sheets/${id}` });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  assert.deepEqual(sentinelles(r.json()), []);
  assert.deepEqual(depot.fiches.get(id), avant);
  // The routes that would answer the sheet with its body are refused earlier by the state of the sheet, and never store anything either.
  for (const [methode, url] of [["POST", `/api/sheets/${id}/review`], ["POST", `/api/sheets/${id}/publish`]] as const) {
    const refus = await app.inject({ method: methode, url, headers: auteur });
    assert.deepEqual(sentinelles(refus.json()), [], url);
  }
  assert.deepEqual(depot.fiches.get(id), avant);
  await app.close();
});

test("on real data the list of sheets is still served: no body, no verdict, no count", async () => {
  const depot = await depotAvecSeuils();
  const id = await fiche(depot, "published");
  const { app } = monter(depot, REEL, refusReel());
  const r = await app.inject({ method: "GET", url: "/api/sheets?state=published" });
  assert.equal(r.statusCode, 200);
  assert.deepEqual((r.json() as { sheets: Array<{ id: string }> }).sheets.map((s) => s.id), [id]);
  assert.deepEqual(sentinelles(r.json()), []);
  await app.close();
});

test("on real data the freezing of a reviewed sheet is refused 500 MASKING_REFUSED and stores nothing; so are the review and the change of a draft", async () => {
  const depot = await depotAvecSeuils();
  const revue = await fiche(depot, "reviewed");
  const brouillon = await fiche(depot, "draft");
  const avantRevue = structuredClone(depot.fiches.get(revue));
  const avantBrouillon = structuredClone(depot.fiches.get(brouillon));
  const { app } = monter(depot, REEL, refusReel());
  const publication = await app.inject({ method: "POST", url: `/api/sheets/${revue}/publish`, headers: auteur });
  assert.equal(publication.statusCode, 500);
  assert.deepEqual(publication.json(), CORPS_REFUS);
  assert.deepEqual(depot.fiches.get(revue), avantRevue);
  assert.equal(depot.appels.includes("publier"), false, "nothing was frozen");
  const relecture = await app.inject({ method: "POST", url: `/api/sheets/${brouillon}/review`, headers: relecteur });
  assert.equal(relecture.statusCode, 500);
  assert.deepEqual(relecture.json(), CORPS_REFUS);
  assert.deepEqual(depot.fiches.get(brouillon), avantBrouillon);
  const modification = await app.inject({
    method: "PATCH",
    url: `/api/sheets/${brouillon}`,
    headers: auteur,
    payload: { effect: { text: "Another effect.", lang: "en" } },
  });
  assert.equal(modification.statusCode, 500);
  assert.deepEqual(modification.json(), CORPS_REFUS);
  assert.deepEqual(depot.fiches.get(brouillon), avantBrouillon, "a refused change stores nothing");
  await app.close();
});

test("the reading of a stored sheet whose chart is not in the table of the body builder is refused on real data (fail closed), served on synthetic", async () => {
  const depot = await depotAvecSeuils();
  const id = await fiche(depot, "published");
  const stockee = depot.fiches.get(id);
  assert.ok(stockee !== undefined);
  stockee.chart = "lead_cycle_inconnu" as typeof stockee.chart;
  const reel = monter(depot, REEL, refusReel());
  assert.throws(() => reel.calcul.verifierLecture({ chart: "lead_cycle_inconnu" }), RefusVueFermee);
  const r = await reel.app.inject({ method: "GET", url: `/api/sheets/${id}` });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  await reel.app.close();
  const synthetique = monter(depot, SYNTHETIQUE, refusSynthetique());
  assert.doesNotThrow(() => synthetique.calcul.verifierLecture({ chart: "lead_cycle_inconnu" }));
  await synthetique.app.close();
});

test("the views a chart reads are those of the table of the body builder, decided by the list: a list closing another view of the table refuses the chart", async () => {
  const fichier = JSON.parse(readFileSync(new URL("../../../contrats/vues-refusees.json", import.meta.url), "utf8")) as ListeVuesRefusees;
  // A list that closes the blocked share view (read by the body builder) and nothing else: the chart is refused although the lead time view is open.
  const autre: ListeVuesRefusees = {
    ...fichier,
    refused: [{ view: "v_team_blocked_share", cause: "d2", decisions: ["R-20260101-1"], signature: ["blocked", "blocked_n", "share_percent"] }],
    migrationGuard: [],
  };
  const calcul = creerCalculCorps({ acces: acces(), contrat, seuil: 5, depot: await depotAvecSeuils(), identifiantEquipe, mode: REEL, refus: { liste: autre, jeu: "real" } });
  for (const chart of ["lead_cycle_h1", "lead_cycle_h5"]) assert.throws(() => calcul.verifierLecture({ chart }), RefusVueFermee, chart);
  const ouverte = creerCalculCorps({
    acces: acces(),
    contrat,
    seuil: 5,
    depot: await depotAvecSeuils(),
    identifiantEquipe,
    mode: REEL,
    refus: { liste: { ...autre, refused: [] }, jeu: "real" },
  });
  for (const chart of ["lead_cycle_h1", "lead_cycle_h5"]) assert.doesNotThrow(() => ouverte.verifierLecture({ chart }), chart);
});
