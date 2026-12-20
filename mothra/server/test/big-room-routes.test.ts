// Task 3.1 of mothra-bigroom-release-calendar (tasks 3.4, 3.6, 3.13; requirements "Write without the role", "The calendar refuses a gap, an overlap or an
// iteration outside its release", "The size scale and the load threshold ...", "The big room planning names three functions"; BR3, BR5, BR36, section
// "Exit codes"): written first by the tester agent, without reading the code. Level U: invented identifiers, a storage double that records and refuses
// every call, no database. Scenarios: Write without the role, Another account role, Gap, Overlap, Iteration outside the release, No write route in the module.
// Assumptions of the tester not settled by the spec (to confirm, never to weaken): the server option is `bigRoom: { depot }` (as `fiches: { depot }`);
// the routes are `GET /api/big-room/releases`, `POST /api/big-room/releases` and `PUT /api/big-room/releases/:releaseId`; the body is
// { debut, fin, iterations: [{ debut, fin }] } (dates YYYY-MM-DD, as the contract of the calendar), with no iteration count.
import assert from "node:assert/strict";
import { test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { construireServeur, MATRICE_DROITS } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const BASE = "/api/big-room/releases";
const UN = "release-synthetique-1";

// A storage that records every call and refuses it: a refusal or a validation failure must reach no storage at all (design, "Exit codes": every
// refusal is decided before any read or write).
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
    "lead-a": ["agile_lead", "author"],
    "lead-b": ["agile_lead", "reviewer"],
    "manager-a": ["management"],
    "author-a": ["author"],
    "reviewer-a": ["reviewer"],
    "admin-a": ["admin"],
    "guest-a": [],
  };
  for (const [id, r] of Object.entries(roles)) {
    d.utilisateurs.add(id);
    d.roles.set(id, r);
  }
  return d;
}

async function monter() {
  const journal = journalCapture();
  const { depot, appels } = depotQuiRefuse();
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: { level: "info", stream: journal.stream },
    fiches: { depot: utilisateurs(), calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    bigRoom: { depot },
  };
  const { app, routes } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  await app.ready();
  appels.length = 0;
  return { app, routes, appels, journal };
}

const CALENDRIER = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
const APPELS = [
  { methode: "GET", url: BASE, corps: undefined },
  { methode: "POST", url: BASE, corps: CALENDRIER },
  { methode: "PUT", url: `${BASE}/${UN}`, corps: CALENDRIER },
] as const;

test("the three routes of the release are registered, each with a right other than open in the matrix", async () => {
  const { app, routes } = await monter();
  const cles = routes.map((r) => `${r.method} ${r.url}`);
  for (const attendu of [`GET ${BASE}`, `POST ${BASE}`, `PUT ${BASE}/:releaseId`]) {
    assert.ok(cles.includes(attendu), `route absente : ${attendu}`);
    assert.ok(Object.hasOwn(MATRICE_DROITS, attendu), `sans entrée dans la matrice : ${attendu}`);
    assert.notEqual(MATRICE_DROITS[attendu], "open", `route ouverte : ${attendu}`);
  }
  assert.equal(MATRICE_DROITS[`POST ${BASE}`], "manage_big_room_calendar");
  assert.equal(MATRICE_DROITS[`PUT ${BASE}/:releaseId`], "manage_big_room_calendar");
  await app.close();
});

test("every route of the module is reserved to a role, none is open", async () => {
  const { app, routes } = await monter();
  const duModule = routes.filter((r) => r.url.startsWith("/api/big-room"));
  assert.ok(duModule.length >= 3, "les routes du module sont absentes");
  for (const r of duModule) {
    const droit = MATRICE_DROITS[`${r.method} ${r.url}`];
    assert.ok(droit !== undefined && droit !== "open", `${r.method} ${r.url}`);
  }
  await app.close();
});

test("Scenario \"No write route in the module\": no route of the module names or writes the size scale or a threshold", async () => {
  const { app, routes } = await monter();
  const duModule = routes.filter((r) => r.url.startsWith("/api/big-room"));
  assert.ok(duModule.length >= 3, "les routes du module sont absentes");
  for (const r of duModule) {
    assert.doesNotMatch(r.url, /setting|scale|threshold|seuil|echelle|size|taille|reglage/i, `${r.method} ${r.url}`);
  }
  await app.close();
});

test("Scenarios \"Write without the role\" and \"Another account role\": 403 ROLE_REQUIRED to every account without agile_lead, no data, no storage call", async () => {
  for (const utilisateur of ["manager-a", "author-a", "reviewer-a", "admin-a", "guest-a"]) {
    for (const appel of APPELS) {
      const { app, appels } = await monter();
      const r = await app.inject({ method: appel.methode, url: appel.url, headers: { "x-mothra-user": utilisateur }, payload: appel.corps });
      const quoi = `${appel.methode} par ${utilisateur}`;
      assert.equal(r.statusCode, 403, quoi);
      assert.deepEqual(r.json(), { error: "ROLE_REQUIRED" }, quoi);
      assert.deepEqual(appels, [], `${quoi} : rien lu, rien écrit`);
      assert.ok(!/manager-a|author-a|reviewer-a|admin-a|guest-a|agile_lead|2027-01/.test(r.body), `${quoi} : ni identifiant, ni rôle, ni date dans la réponse`);
      await app.close();
    }
  }
});

test("an account holding agile_lead is not refused by the guard (the answer is not 403 ROLE_REQUIRED)", async () => {
  for (const utilisateur of ["lead-a", "lead-b"]) {
    for (const appel of APPELS) {
      const { app } = await monter();
      const r = await app.inject({ method: appel.methode, url: appel.url, headers: { "x-mothra-user": utilisateur }, payload: appel.corps });
      assert.notDeepEqual(r.statusCode === 403 ? r.json() : null, { error: "ROLE_REQUIRED" }, `${appel.methode} par ${utilisateur}`);
      await app.close();
    }
  }
});

// The refusals of the calendar (BR3): decided by the pure function before any storage, nothing stored, the code and the status of the table.
const REFUS: Array<[string, unknown, string]> = [
  ["release end before its start", { debut: "2027-01-29", fin: "2027-01-04", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }] }, "RELEASE_DATES_INVALID"],
  ["iteration ending before its start", { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-29", fin: "2027-01-18" }] }, "ITERATION_DATES_INVALID"],
  ["Iteration outside the release", { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-02-05" }] }, "ITERATION_OUTSIDE_RELEASE"],
  ["Overlap", { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-14", fin: "2027-01-29" }] }, "CALENDAR_OVERLAP"],
  ["Gap", { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-14" }, { debut: "2027-01-18", fin: "2027-01-29" }] }, "CALENDAR_GAP"],
  ["Release start uncovered", { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-05", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] }, "CALENDAR_GAP"],
];

test("a calendar that fails a check is refused 422 with the code of the design, before any storage, on creation and on edition", async () => {
  for (const [nom, corps, code] of REFUS) {
    for (const [methode, url] of [["POST", BASE], ["PUT", `${BASE}/${UN}`]] as const) {
      const { app, appels } = await monter();
      const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": "lead-a" }, payload: corps as object });
      assert.equal(r.statusCode, 422, `${nom} ${methode}`);
      assert.deepEqual(r.json(), { error: code }, `${nom} ${methode}`);
      assert.deepEqual(appels, [], `${nom} ${methode} : nothing stored, nothing read`);
      await app.close();
    }
  }
});

test("a typed iteration count or an undeclared field is refused 400 INVALID_REQUEST, the value never echoed, before any storage", async () => {
  for (const ajout of [{ count: 6 }, { iterationCount: 6 }, { nombre: 6 }, { surprise: "SENTINELLE-NE-DOIT-JAMAIS-SORTIR" }]) {
    const { app, appels } = await monter();
    const r = await app.inject({ method: "POST", url: BASE, headers: { "x-mothra-user": "lead-a" }, payload: { ...CALENDRIER, ...ajout } });
    assert.equal(r.statusCode, 400, JSON.stringify(ajout));
    assert.deepEqual(r.json(), { error: "INVALID_REQUEST" }, JSON.stringify(ajout));
    assert.ok(!r.body.includes("SENTINELLE"), "la valeur est renvoyée");
    assert.deepEqual(appels, []);
    await app.close();
  }
});

test("the log of a refused calendar holds the code and no date", async () => {
  const { app, journal } = await monter();
  await app.inject({ method: "POST", url: BASE, headers: { "x-mothra-user": "lead-a" }, payload: REFUS[4][1] as object });
  const texte = journal.texte();
  assert.match(texte, /CALENDAR_GAP/);
  assert.doesNotMatch(texte, /2027-0\d-\d\d/);
  await app.close();
});
