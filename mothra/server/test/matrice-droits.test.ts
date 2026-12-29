// Task 5.2: the rights matrix. Every route the server registers has an entry (`open` or an action code of the contract); a route without one
// refuses the registration; a route reserved to `agile_lead` (registered here, in a test, on a bare instance) answers ROLE_REQUIRED to a user
// without the role. No route of the application is reserved to `agile_lead` nor serves a title. Invented identifiers, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ACTIONS, DROIT_REQUIS } from "@mothra/contract/roles";
import Fastify from "fastify";

import { exigerDroitDeclare, garderRoutes, MATRICE_DROITS, construireServeur } from "../src/routes/serveur.ts";
import type { MatriceDroits } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

const MODE: ModeDonnees = { jeu: "synthetic" };

// The server with all its options: the sheet routes, the dashboard route and the four panel routes. Only the registration is exercised.
function serveurComplet() {
  return construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: false,
    fiches: { depot: new DepotMemoire(), calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-11-16" },
    tableaux: {
      calculerTableau: async () => {
        throw new Error("non appelé");
      },
      mode: MODE,
    },
    panneaux: {
      calculerPanneau: async () => {
        throw new Error("non appelé");
      },
      mode: MODE,
    },
  });
}

const cle = (route: { method: string; url: string }) => `${route.method} ${route.url}`;

test("every route of the server built with all its options has an entry in the rights matrix", () => {
  const { routes } = serveurComplet();
  assert.ok(routes.length >= 13, `routes enregistrées : ${routes.length}`);
  for (const route of routes) {
    assert.ok(Object.hasOwn(MATRICE_DROITS, cle(route)), `route sans entrée : ${cle(route)}`);
  }
});

test("each route other than GET holds an action code of the contract, never `open`", () => {
  const { routes } = serveurComplet();
  const ecritures = routes.filter((route) => route.method !== "GET");
  assert.deepEqual(ecritures.map(cle).sort(), [
    "PATCH /api/sheets/:id",
    "POST /api/sheets",
    "POST /api/sheets/:id/contests/:contest/withdraw",
    "POST /api/sheets/:id/corrections",
    "POST /api/sheets/:id/publish",
    "POST /api/sheets/:id/review",
    "POST /api/sheets/:id/versions/:version/contests",
    "POST /api/thresholds",
  ]);
  for (const route of ecritures) {
    const droit = MATRICE_DROITS[cle(route)];
    assert.ok(typeof droit === "string" && (ACTIONS as readonly string[]).includes(droit), `pas une action : ${cle(route)}`);
  }
});

test("the open routes are those of the design, and the writing routes hold the actions of the table", () => {
  const ouvertes = Object.entries(MATRICE_DROITS)
    .filter(([, droit]) => droit === "open")
    .map(([route]) => route)
    .sort();
  assert.deepEqual(ouvertes, [
    "GET /",
    "GET /*",
    "GET /api/dashboards/backlog_age",
    "GET /api/dashboards/lead_cycle",
    "GET /api/panels/blocked-share",
    "GET /api/panels/correction-share",
    "GET /api/panels/defects-inout",
    "GET /api/panels/stories-inout",
    "GET /api/sheets",
    "GET /api/sheets/:id",
    "GET /api/sheets/to-review",
    "GET /api/thresholds",
    "GET /api/views/:view",
  ]);
  assert.equal(MATRICE_DROITS["POST /api/sheets"], "create_sheet");
  assert.equal(MATRICE_DROITS["PATCH /api/sheets/:id"], "complete_draft");
  assert.equal(MATRICE_DROITS["POST /api/sheets/:id/review"], "review_sheet");
  assert.equal(MATRICE_DROITS["POST /api/sheets/:id/publish"], "publish_sheet");
  assert.equal(MATRICE_DROITS["POST /api/thresholds"], "set_threshold");
  assert.equal(MATRICE_DROITS["POST /api/sheets/:id/versions/:version/contests"], "contest_sheet");
  assert.equal(MATRICE_DROITS["POST /api/sheets/:id/contests/:contest/withdraw"], "contest_sheet");
  assert.equal(MATRICE_DROITS["POST /api/sheets/:id/corrections"], "create_sheet");
});

test("a route registered without an entry refuses the registration, naming the method and the URL", async () => {
  const app = Fastify({ logger: false });
  exigerDroitDeclare(app, {});
  await assert.rejects(async () => {
    app.post("/api/sans-droit", async () => ({}));
    await app.ready();
  }, /route sans droit déclaré : POST \/api\/sans-droit/);
});

test("the matrix refuses an unlisted route of the real server too (a route added later cannot escape it)", async () => {
  const { app } = serveurComplet();
  await assert.rejects(async () => {
    const schema = { response: { 200: { type: "object", properties: {} } } };
    app.get("/api/ajoutee-plus-tard", { schema }, async () => ({}));
    await app.ready();
  }, /route sans droit déclaré : GET \/api\/ajoutee-plus-tard/);
});

// A route registered in a test only, reserved to `agile_lead`: the guard answers from the roles of the storage.
async function serveurAgileLead() {
  const depot = new DepotMemoire();
  depot.utilisateurs.add("lead-a");
  depot.utilisateurs.add("lead-b");
  depot.roles.set("lead-a", ["agile_lead", "author"]);
  depot.roles.set("lead-b", ["agile_lead", "reviewer"]);
  depot.utilisateurs.add("guest-a");
  const matrice: MatriceDroits = { "GET /essai": { role: "agile_lead" } };
  // As the server: no HEAD route is exposed for a GET one.
  const app = Fastify({ logger: false, exposeHeadRoutes: false });
  exigerDroitDeclare(app, matrice);
  garderRoutes(app, matrice, depot);
  app.get("/essai", async () => ({ ok: true }));
  await app.ready();
  return app;
}

test("a route reserved to agile_lead answers its content to lead-a", async () => {
  const app = await serveurAgileLead();
  const r = await app.inject({ method: "GET", url: "/essai", headers: { "x-mothra-user": "lead-a" } });
  assert.equal(r.statusCode, 200);
  assert.deepEqual(r.json(), { ok: true });
  await app.close();
});

test("the same route answers ROLE_REQUIRED to a user without the role, nothing about the user in the answer", async () => {
  const app = await serveurAgileLead();
  const r = await app.inject({ method: "GET", url: "/essai", headers: { "x-mothra-user": "guest-a" } });
  assert.equal(r.statusCode, 403);
  assert.deepEqual(r.json(), { error: "ROLE_REQUIRED" });
  assert.ok(!r.body.includes("guest-a") && !r.body.includes("agile_lead"));
  await app.close();
});

test("the guard answers 400 without a valid header and UNKNOWN_USER for an unknown identifier, before the role", async () => {
  const app = await serveurAgileLead();
  const sans = await app.inject({ method: "GET", url: "/essai" });
  assert.equal(sans.statusCode, 400);
  assert.deepEqual(sans.json(), { error: "INVALID_REQUEST" });
  const inconnu = await app.inject({ method: "GET", url: "/essai", headers: { "x-mothra-user": "ghost-user-7" } });
  assert.equal(inconnu.statusCode, 403);
  assert.deepEqual(inconnu.json(), { error: "UNKNOWN_USER" });
  await app.close();
});

test("only the routes of the big room planning are reserved to agile_lead, and only the actions of that module require that role", () => {
  // Element added to a closed list (BR5, BR22, R-20261116-09): the module's reads are reserved to the role, its writes hold its actions.
  for (const [route, droit] of Object.entries(MATRICE_DROITS)) {
    if (typeof droit === "string") continue;
    assert.ok(route.includes("/api/big-room/") && droit.role === "agile_lead", `droit réservé à un rôle hors du module : ${route}`);
  }
  const ACTIONS_DE_714 = ["create_sheet", "complete_draft", "review_sheet", "publish_sheet", "set_threshold", "manage_accounts", "read_self"];
  for (const [action, role] of Object.entries(DROIT_REQUIS)) {
    if (role === "agile_lead") assert.ok(!ACTIONS_DE_714.includes(action), `action de #714 réservée à agile_lead : ${action}`);
  }
  const { routes } = serveurComplet();
  assert.ok(routes.every((route) => !/title|titre/i.test(route.url)), "une route sert un titre");
});
