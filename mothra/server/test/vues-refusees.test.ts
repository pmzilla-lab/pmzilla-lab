// Task 15.4a of the refusal of the closed views (design V2, V4, V5; R-20261123-26, R-20261123-29 G1 to G3, R-20261116-43, R-20261124-20): on real
// data the server refuses by itself every view of `contrats/vues-refusees.json`, before any read, with 500 MASKING_REFUSED and the reason
// masking_not_guaranteed, no count and nothing stored. The views are read from the file at run time, never written in a list here (V5).
// Fake access and storage, no database; invented figures with distinctive sentinel counts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { RefusVueFermee } from "@mothra/contract";
import type { ListeVuesRefusees, Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { BaseIndisponible, envelopperAcces } from "../src/db/acces.ts";
import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { nomsDEquipes } from "../src/fiches/equipes.ts";
import { creerCalculTableau } from "../src/fiches/tableau.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { lireVueMasquee } from "../src/service.ts";
import type { ModeDonnees } from "../src/service.ts";
import { AccesFictif, contrat, journalCapture, listeVuesRefusees, refusReel, refusSynthetique } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const FICHIER = new URL("../../../contrats/vues-refusees.json", import.meta.url);
const liste = JSON.parse(readFileSync(FICHIER, "utf8")) as ListeVuesRefusees;

const VUE_DELAI = "v_team_lead_time_throughput";
const S1 = 7919;
const S2 = 6007;
const S3 = 4999;
const DATE = "2026-10-05";
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const REEL: ModeDonnees = { jeu: "real", comptesAutorises: false };
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic", comptesAutorises: false };

// A view of the contract shape, named from an entry of the file: the refusal is by name, before any column is looked at.
const vueNommee = (nom: string): Vue => ({ name: nom, schema: "flow", roleKind: "flow", countColumns: ["tickets"], plainColumns: [] });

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
  appels: string[] = [];
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.appels.push(vue.name);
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
  a.lignes.set(VUE_DELAI, [...DEBUTS.map(brute), brute(null)]);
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

const CORPS_REFUS = { error: "MASKING_REFUSED", reason: "masking_not_guaranteed" };

// The server as the start builds it, with the access given: the service lock (refus), the sheet, dashboard and panel routes.
async function monter(mode: ModeDonnees, refus: Parameters<typeof construireServeur>[0]["refus"], extra: { vuesFermees?: boolean; a?: AccesParVue } = {}) {
  const a = extra.a ?? acces();
  const depot = await depotAvecSeuils();
  const journal = journalCapture();
  const calcul = creerCalculCorps({ acces: a, contrat, seuil: 5, depot, identifiantEquipe, mode, refus });
  const tableau = creerCalculTableau({ acces: a, contrat, seuil: 5, depot, identifiantEquipe, aujourdhui: () => "2026-11-12", refus });
  const { app } = construireServeur({
    contrat,
    acces: a,
    reglageSeuil: null,
    journal: { level: "info", stream: journal.stream },
    refus,
    vuesServies: [VUE_DELAI],
    ...(extra.vuesFermees === undefined ? {} : { vuesFermees: extra.vuesFermees }),
    fiches: {
      depot,
      calculerCorps: calcul.calculerCorps,
      verifierCreation: calcul.verifierCreation,
      verifierLecture: calcul.verifierLecture,
      motifsNoms: [],
      reduite: mode.jeu === "real",
      aujourdhui: () => "2026-11-12",
    },
    tableaux: { calculerTableau: tableau.calculerTableau, mode },
  });
  return { app, depot, a, journal };
}

test("R-20261123-26 : chaque vue de contrats/vues-refusees.json est refusée sur le jeu réel", async (t) => {
  assert.ok(liste.refused.length > 0, "the file lists at least one refused view: a test over an empty file proves nothing");
  for (const entree of liste.refused) {
    await t.test(entree.view, async () => {
      const a = new AccesFictif([]);
      await assert.rejects(() => lireVueMasquee(a, vueNommee(entree.view), 5, refusReel()), RefusVueFermee);
      assert.deepEqual(a.appels, [], "the access is never called");
      // A dataset value other than `synthetic` is read as real (G1), absent included.
      for (const jeu of ["Synthetic", "", undefined]) {
        await assert.rejects(() => lireVueMasquee(a, vueNommee(entree.view), 5, { liste: listeVuesRefusees, jeu }), RefusVueFermee, String(jeu));
      }
      assert.deepEqual(a.appels, []);
      // The second lock: the wrapped access throws the same refusal and sends no query.
      const enveloppe = envelopperAcces(a, refusReel());
      await assert.rejects(() => enveloppe.lireVue(vueNommee(entree.view)), RefusVueFermee);
      assert.deepEqual(a.appels, []);
      // On the synthetic dataset the same view passes the lock: the access is reached.
      await lireVueMasquee(a, vueNommee(entree.view), 5, refusSynthetique()).catch((erreur: unknown) => {
        assert.equal(erreur instanceof RefusVueFermee, false);
      });
      assert.equal((a.appels as string[]).includes(entree.view), true, "the synthetic dataset is not refused (G1)");
    });
  }
});

test("a view of the guard of the migrations is refused by its name on real data, whatever the catalogue holds (G2)", async (t) => {
  assert.ok(liste.migrationGuard.length > 0);
  for (const garde of liste.migrationGuard) {
    await t.test(garde.view, async () => {
      const a = new AccesFictif([]);
      await assert.rejects(() => lireVueMasquee(a, { ...vueNommee(garde.view), schema: garde.schema, roleKind: garde.schema }, 5, refusReel()), RefusVueFermee);
      assert.deepEqual(a.appels, []);
    });
  }
});

test("a service built without the list refuses every view, the synthetic dataset included (fail closed)", async () => {
  const a = new AccesFictif([]);
  for (const refus of [undefined, { liste: undefined, jeu: "synthetic" }, { liste: undefined, jeu: "real" }]) {
    await assert.rejects(() => lireVueMasquee(a, vueNommee("v_team_status"), 5, refus), RefusVueFermee);
  }
  assert.deepEqual(a.appels, []);
});

test("the weekly resolved view of the relation T3 is refused before its internal read, and the refusal is not turned into DATABASE_UNAVAILABLE", async () => {
  const vueDelai = contrat.views.find((v) => v.name === VUE_DELAI);
  assert.ok(vueDelai !== undefined);
  // A list where the weekly view stays closed and the lead time view is lifted: the weekly read is refused, the lead time rows were read.
  const sansDelai: ListeVuesRefusees = { ...liste, refused: liste.refused.filter((e) => e.view !== VUE_DELAI) };
  const a = acces();
  await assert.rejects(() => lireVueMasquee(a, vueDelai, 5, { liste: sansDelai, jeu: "real" }), RefusVueFermee);
  assert.deepEqual(a.appels, [VUE_DELAI]);
  // With the whole list the lead time view is refused first: the weekly view is never read, nor any other.
  const b = acces();
  await assert.rejects(() => lireVueMasquee(b, vueDelai, 5, refusReel()), (erreur: unknown) => erreur instanceof RefusVueFermee && !(erreur instanceof BaseIndisponible));
  assert.deepEqual(b.appels, []);
  // A refusal thrown by the wrapped access inside the service read goes through, never DATABASE_UNAVAILABLE.
  const c = acces();
  const videe: ListeVuesRefusees = { ...liste, refused: [], migrationGuard: [] };
  await assert.rejects(() => lireVueMasquee(envelopperAcces(c, refusReel()), vueDelai, 5, { liste: videe, jeu: "real" }), RefusVueFermee);
  assert.deepEqual(c.appels, []);
});

test("the refusal error names no view, and the wrapped access passes an open view and an access failure through", async () => {
  const a = new AccesFictif([]);
  const erreur = await envelopperAcces(a, refusReel())
    .lireVue(vueNommee(liste.refused[0].view))
    .then(() => null, (e: unknown) => e);
  assert.ok(erreur instanceof RefusVueFermee);
  assert.equal(JSON.stringify(erreur.message).includes(liste.refused[0].view), false);
  const ouverte = await envelopperAcces(new AccesFictif([{ tickets: 1 }]), refusSynthetique()).lireVue(vueNommee(liste.refused[0].view));
  assert.deepEqual(ouverte, [{ tickets: 1 }]);
  const panne = new AccesFictif([], new BaseIndisponible());
  await assert.rejects(() => envelopperAcces(panne, refusSynthetique()).lireVue(vueNommee("v_team_status")), BaseIndisponible);
});

test("the dashboard of the lead time view answers 500 MASKING_REFUSED on real data: no count, no read of a closed view, the log holds the code and the reason only", async () => {
  const { app, a, journal } = await monter(REEL, refusReel());
  const r = await app.inject({ method: "GET", url: "/api/dashboards/lead_cycle" });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  assert.deepEqual(sentinelles(r.json()), []);
  assert.equal(a.appels.includes(VUE_DELAI), false);
  const lignes = journal
    .texte()
    .split("\n")
    .filter((l) => l.trim() !== "")
    .map((l) => JSON.parse(l) as Record<string, unknown>);
  const refus = lignes.filter((l) => l.code === "MASKING_REFUSED");
  assert.equal(refus.length, 1);
  assert.equal(refus[0].reason, "masking_not_guaranteed");
  assert.equal(refus[0].msg, "request refused");
  assert.equal(journal.texte().includes(VUE_DELAI), false, "the log names no view");
  await app.close();
});

test("the creation of a sheet of hypothesis 1 answers 500 MASKING_REFUSED on real data and stores nothing", async () => {
  const { app, depot } = await monter(REEL, refusReel());
  const r = await app.inject({
    method: "POST",
    url: "/api/sheets",
    headers: { "x-mothra-user": "agile-lead-1" },
    payload: { chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE },
  });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  assert.equal(depot.fiches.size, 0);
  await app.close();
});

test("the sheet read of a draft whose chart reads the lead time view answers 500 MASKING_REFUSED on real data, no body", async () => {
  const { app, depot } = await monter(REEL, refusReel());
  const id = await depot.creer({ chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE, createdBy: "agile-lead-1" });
  const r = await app.inject({ method: "GET", url: `/api/sheets/${id}` });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  assert.deepEqual(sentinelles(r.json()), []);
  await app.close();
});

test("the table of counts answers 500 MASKING_REFUSED behind the reduced-form check, and the reduced form does not bypass the refusal", async () => {
  // Reduced form off (as task 15.4b will set it): the route reaches the service and the refusal answers.
  const ouverte = await monter(REEL, refusReel(), { vuesFermees: false });
  const r = await ouverte.app.inject({ method: "GET", url: `/api/views/${VUE_DELAI}` });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  assert.deepEqual(sentinelles(r.json()), []);
  assert.deepEqual(ouverte.a.appels, []);
  await ouverte.app.close();
  // Reduced form on (REAL_DATA_COUNTS_ALLOWED false): the existing 404 comes first; no statistic of a closed view is served by any route.
  const fermee = await monter(REEL, refusReel(), { vuesFermees: true });
  const q = await fermee.app.inject({ method: "GET", url: `/api/views/${VUE_DELAI}` });
  assert.equal(q.statusCode, 404);
  for (const url of ["/api/dashboards/lead_cycle", `/api/views/${VUE_DELAI}`]) {
    const reponse = await fermee.app.inject({ method: "GET", url });
    assert.notEqual(reponse.statusCode, 200, url);
    assert.deepEqual(sentinelles(reponse.json()), [], url);
  }
  await fermee.app.close();
});

test("a dataset value other than synthetic is refused as real by the server (G1)", async () => {
  const { app } = await monter(REEL, { liste: listeVuesRefusees, jeu: "autre" });
  const r = await app.inject({ method: "GET", url: "/api/dashboards/lead_cycle" });
  assert.equal(r.statusCode, 500);
  assert.deepEqual(r.json(), CORPS_REFUS);
  await app.close();
});

test("on the synthetic dataset the same requests answer as before: the dashboard, the table of counts and the creation of a sheet", async () => {
  const { app, depot } = await monter(SYNTHETIQUE, refusSynthetique(), { vuesFermees: false });
  const tableau = await app.inject({ method: "GET", url: "/api/dashboards/lead_cycle" });
  assert.equal(tableau.statusCode, 200);
  assert.equal((tableau.json() as { dataset: string }).dataset, "synthetic");
  const vue = await app.inject({ method: "GET", url: `/api/views/${VUE_DELAI}` });
  assert.equal(vue.statusCode, 200);
  const cree = await app.inject({
    method: "POST",
    url: "/api/sheets",
    headers: { "x-mothra-user": "agile-lead-1" },
    payload: { chart: "lead_cycle_h1", scope: SCOPE, dataDate: DATE },
  });
  assert.equal(cree.statusCode, 200);
  assert.equal(depot.fiches.size, 1);
  await app.close();
});

test("the start check of the team identifiers reads no closed view: its names are not read either", async () => {
  const a = acces();
  await nomsDEquipes(a, contrat, 5, refusReel());
  for (const entree of liste.refused) assert.equal(a.appels.includes(entree.view), false, "a closed view was read");
  assert.equal(a.appels.includes(VUE_DELAI), false);
  // Without the list nothing is read at all (fail closed).
  const b = acces();
  assert.deepEqual(await nomsDEquipes(b, contrat, 5, undefined), []);
  assert.deepEqual(b.appels, []);
  // On the synthetic dataset the view is read as before.
  const c = acces();
  await nomsDEquipes(c, contrat, 5, refusSynthetique());
  assert.equal(c.appels.includes(VUE_DELAI), true);
});
