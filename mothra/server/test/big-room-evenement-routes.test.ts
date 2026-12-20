// Task 4.1 of mothra-bigroom-event-plan (tasks 4.3 and 4.6; requirements "The big room model is one configuration per organisation, read from the
// deployment configuration", "The event date is proposed and set by the organiser, with warnings and no refusal" (scenario "Without the role"), "A release
// keeps the big room model copied at its creation", design section "Exit codes", BR25, BR27, BR36): written first by the tester agent, without reading the
// code, on synthetic models only. Level U: a storage double that records and refuses every call, no database (the behaviours that need a storage are in
// db/big-room-evenement.test.ts). Red by construction: the routes and the reader of the model do not exist yet.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: the server option is `bigRoom: { depot, fichierModele, fichierFeries }`
// (the two files named by the deployment configuration, here by their paths; the variable names are confirmed with #628 at task 4.3); the routes are
// `GET /api/big-room/releases/:releaseId/event-plan` (event date, warnings, milestones, syncs of one release), `PUT /api/big-room/releases/:releaseId/event-date`
// with the body { date: "YYYY-MM-DD" } and `GET /api/big-room/annual-calendar?year=<yyyy>`; the PUT is the action `manage_big_room_calendar`, the two GETs a
// read action of the account role agile_lead (BR36); the model is read at start (a fault is logged as a code and a position, never a value) and every
// route above answers 500 BIG_ROOM_MODEL_INVALID, before any storage, while it is invalid or absent. The synthetic model is that of
// contract/test/modele-synthetique.ts.
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { construireServeur, MATRICE_DROITS } from "../src/routes/serveur.ts";
import { avec, modeleDeuxNiveaux, modeleUnNiveau, SENTINELLE_VALEUR } from "./modele-synthetique.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const BASE = "/api/big-room";
const UN = "release-synthetique-1";
const PLAN = `${BASE}/releases/${UN}/event-plan`;
const DATE = `${BASE}/releases/${UN}/event-date`;
const ANNUEL = `${BASE}/annual-calendar?year=2027`;
const DOSSIER = mkdtempSync(join(tmpdir(), "mothra-br-evenement-"));
let compteur = 0;

function ecrire(contenu: unknown): string {
  compteur += 1;
  const chemin = join(DOSSIER, `fichier-${compteur}.json`);
  writeFileSync(chemin, typeof contenu === "string" ? contenu : JSON.stringify(contenu));
  return chemin;
}
const FERIES = () => ecrire({ calendars: { "cal-a": ["2027-12-25"] } });

function depotQuiRefuse() {
  const appels: string[] = [];
  const depot = new Proxy({}, {
    get: (_cible, propriete) => {
      if (propriete === "then" || typeof propriete === "symbol") return undefined;
      return (..._args: unknown[]) => {
        appels.push(String(propriete));
        throw new Error("storage called");
      };
    },
  });
  return { depot, appels };
}

function utilisateurs(): DepotMemoire {
  const d = new DepotMemoire();
  const roles: Record<string, string[]> = {
    "lead-a": ["agile_lead", "author"], "lead-b": ["agile_lead", "reviewer"], "manager-a": ["management"], "author-a": ["author"],
    "reviewer-a": ["reviewer"], "admin-a": ["admin"], "guest-a": [],
  };
  for (const [id, r] of Object.entries(roles)) { d.utilisateurs.add(id); d.roles.set(id, r); }
  return d;
}

async function monter(fichierModele: string | null, fichierFeries: string | null = FERIES()) {
  const journal = journalCapture();
  const { depot, appels } = depotQuiRefuse();
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: { level: "info", stream: journal.stream },
    fiches: { depot: utilisateurs(), calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    bigRoom: { depot, fichierModele, fichierFeries },
  };
  const { app, routes } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  await app.ready();
  appels.length = 0;
  return { app, routes, appels, journal };
}

const APPELS = [
  { methode: "GET", url: PLAN, corps: undefined },
  { methode: "PUT", url: DATE, corps: { date: "2027-03-08" } },
  { methode: "GET", url: ANNUEL, corps: undefined },
] as const;

test("the routes of the event plan are registered, each reserved to a role in the matrix, the write being manage_big_room_calendar", async () => {
  const { app, routes } = await monter(ecrire(modeleUnNiveau()));
  const cles = routes.map((r) => `${r.method} ${r.url}`);
  for (const attendu of [`GET ${BASE}/releases/:releaseId/event-plan`, `PUT ${BASE}/releases/:releaseId/event-date`, `GET ${BASE}/annual-calendar`]) {
    assert.ok(cles.includes(attendu), `route absente : ${attendu}`);
    assert.ok(Object.hasOwn(MATRICE_DROITS, attendu), `sans entrée dans la matrice : ${attendu}`);
    assert.notEqual(MATRICE_DROITS[attendu], "open", `route ouverte : ${attendu}`);
  }
  assert.equal(MATRICE_DROITS[`PUT ${BASE}/releases/:releaseId/event-date`], "manage_big_room_calendar");
  await app.close();
});

// Scenario "No write route" (the model) and the module rule: no route writes the big room model.
test("No write route: no route of the module names the model or the holidays, and every write route of the module is the release or its event date", async () => {
  const { app, routes } = await monter(ecrire(modeleUnNiveau()));
  const duModule = routes.filter((r) => r.url.startsWith(BASE));
  assert.ok(duModule.some((r) => r.url.includes("event-date")), "the routes of the module are present");
  for (const r of duModule) {
    assert.doesNotMatch(r.url, /model|modele|holiday|ferie|leave|conge|milestone|jalon|sync/i, `${r.method} ${r.url}`);
    if (!["GET", "HEAD", "OPTIONS"].includes(r.method)) {
      assert.match(r.url, /^\/api\/big-room\/releases(\/:releaseId(\/event-date)?)?$/, `a write route outside the release and its event date: ${r.method} ${r.url}`);
    }
  }
  await app.close();
});

// Scenario "Without the role".
test("Without the role: 403 ROLE_REQUIRED to every account without agile_lead, no data, no storage call", async () => {
  for (const utilisateur of ["manager-a", "author-a", "reviewer-a", "admin-a", "guest-a"]) {
    for (const appel of APPELS) {
      const { app, appels } = await monter(ecrire(modeleUnNiveau()));
      const r = await app.inject({ method: appel.methode, url: appel.url, headers: { "x-mothra-user": utilisateur }, payload: appel.corps });
      const quoi = `${appel.methode} ${appel.url} par ${utilisateur}`;
      assert.equal(r.statusCode, 403, quoi);
      assert.deepEqual(r.json(), { error: "ROLE_REQUIRED" }, quoi);
      assert.deepEqual(appels, [], `${quoi} : nothing read, nothing written`);
      assert.ok(!/2027|milestone|cal-a/.test(r.body), `${quoi} : nothing of the plan in the answer`);
      await app.close();
    }
  }
});

// Requirement "read from the deployment configuration": scenario "Unknown key in the model".
test("Unknown key in the model: the routes answer 500 BIG_ROOM_MODEL_INVALID before any storage, and the start log holds a code and a position, never a value", async () => {
  const fautes: Array<[string, unknown]> = [
    ["unknown top-level key", avec(modeleUnNiveau(), (m) => { m.surprise = SENTINELLE_VALEUR; })],
    ["four levels", avec(modeleUnNiveau(), (m) => { m.levels = 4; m.zzNote = SENTINELLE_VALEUR; })],
    ["address in the model", avec(modeleUnNiveau(), (m) => { m.roles.organiser.label = `${SENTINELLE_VALEUR}@example.org`; })],
    ["level-2 count in the model", avec(modeleDeuxNiveaux(), (m) => { m.groups = { level2: 1, level3: 0 }; m.zzNote = SENTINELLE_VALEUR; })],
    ["not JSON", `{ "levels": 1, ${SENTINELLE_VALEUR}`],
  ];
  for (const [nom, modele] of fautes) {
    const { app, appels, journal } = await monter(ecrire(modele));
    for (const appel of APPELS) {
      const r = await app.inject({ method: appel.methode, url: appel.url, headers: { "x-mothra-user": "lead-a" }, payload: appel.corps });
      assert.equal(r.statusCode, 500, `${nom} ${appel.methode} ${appel.url}`);
      assert.deepEqual(r.json(), { error: "BIG_ROOM_MODEL_INVALID" }, nom);
    }
    assert.deepEqual(appels, [], `${nom} : decided before any storage`);
    const texte = journal.texte();
    assert.match(texte, /BIG_ROOM_MODEL_INVALID/, `${nom} : the start log holds the code`);
    assert.ok(!texte.includes(SENTINELLE_VALEUR), `${nom} : a value of the file is in the log`);
    assert.ok(!texte.includes("example.org"), `${nom} : a value of the file is in the log`);
    await app.close();
  }
});

test("the start log of a fault holds a position (the key of the fault) next to the code", async () => {
  const { app, journal } = await monter(ecrire(avec(modeleUnNiveau(), (m) => { m.levels = 4; })));
  assert.match(journal.texte(), /BIG_ROOM_MODEL_INVALID[^\n]*levels|levels[^\n]*BIG_ROOM_MODEL_INVALID/);
  await app.close();
});

test("Model absent: no file named, a missing file or an empty one is treated as invalid, 500 BIG_ROOM_MODEL_INVALID, and the server starts all the same", async () => {
  for (const fichier of [null, join(DOSSIER, "absent.json"), ecrire("")]) {
    const { app, appels } = await monter(fichier);
    const r = await app.inject({ method: "GET", url: PLAN, headers: { "x-mothra-user": "lead-a" } });
    assert.equal(r.statusCode, 500, String(fichier));
    assert.deepEqual(r.json(), { error: "BIG_ROOM_MODEL_INVALID" });
    assert.deepEqual(appels, []);
    await app.close();
  }
});

// The write of an event date, bad body: decided before any storage, never echoed.
test("a body that is not exactly { date: ISO date } is refused 400 INVALID_REQUEST before any storage, the value never echoed", async () => {
  const corps = [{}, { date: "not-a-date" }, { date: "2027-02-30" }, { date: "2027-03-08", surprise: SENTINELLE_VALEUR }, { date: 20270308 }, { date: SENTINELLE_VALEUR }];
  for (const c of corps) {
    const { app, appels } = await monter(ecrire(modeleUnNiveau()));
    const r = await app.inject({ method: "PUT", url: DATE, headers: { "x-mothra-user": "lead-a" }, payload: c });
    assert.equal(r.statusCode, 400, JSON.stringify(c));
    assert.deepEqual(r.json(), { error: "INVALID_REQUEST" }, JSON.stringify(c));
    assert.ok(!r.body.includes("SENTINELLE"), "the value is echoed");
    assert.deepEqual(appels, [], JSON.stringify(c));
    await app.close();
  }
});

// Requirement "Holidays come from data files" (the two SHALL NOT, for the reader of task 4.3, change 4 keeping the coverage).
test("the reader of the holiday file writes no date of it in the log, valid or invalid", async () => {
  const dates = ["2027-12-25", "2027-11-11", "2027-05-08"];
  for (const feries of [ecrire({ calendars: { "cal-a": dates } }), ecrire({ calendars: { "cal-a": [...dates, "not-a-date"] } }), ecrire(`{ "calendars": { "cal-a": [${dates.map((d) => `"${d}"`).join(",")}`)]) {
    const { app, journal, routes } = await monter(ecrire(modeleUnNiveau()), feries);
    assert.ok(routes.some((r) => r.url === `${BASE}/releases/:releaseId/event-plan`), "the reader is wired to the routes (the check is not vacuous)");
    const texte = journal.texte();
    for (const d of dates) assert.ok(!texte.includes(d), `a holiday date is in the log: ${d}`);
    await app.close();
  }
});

test("the holiday list is never hard-coded: no source file of the big room module holds a literal list of dates", async () => {
  const { readFileSync, readdirSync } = await import("node:fs");
  const dossiers = [new URL("../src/big-room/", import.meta.url).pathname, new URL("../../contract/src/big-room/", import.meta.url).pathname];
  const LISTE = /\[\s*["'`]\d{4}-\d{2}-\d{2}["'`]\s*,\s*["'`]\d{4}-\d{2}-\d{2}["'`]/;
  const MOTS_DE_FETES = /(?:noel|christmas|toussaint|armistice|assumption|ascension|pentec|bastille|easter|paques|lundi de p)/i;
  for (const d of dossiers) {
    for (const f of readdirSync(d).filter((x) => x.endsWith(".ts"))) {
      const texte = readFileSync(join(d, f), "utf8");
      assert.doesNotMatch(texte, LISTE, `${f}: a literal list of dates`);
      assert.doesNotMatch(texte.replace(/^\s*\/\/.*$/gm, ""), MOTS_DE_FETES, `${f}: a named holiday in code`);
    }
  }
});
