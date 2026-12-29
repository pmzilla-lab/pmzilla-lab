// Task 5.5 (design L1, L3, L4, L5, L7): the rights matrix replayed through the REAL storage on the throwaway database. Each synthetic user of the
// dataset against each writing route; the guard reads the roles in the stored table, never a double. Then the administrator check of L5 against
// the stored role `admin`. Skipped, never failed, without DBTEST_PORT (same guard as stockage.test.ts). Written for the author's run
// (tools/dbtest.sh) and for the database phase of the container run of the session. Invented identifiers only.
//
// This file owns its throwaway database (creerBaseJetable) and gives no role to any user: the roles read here are those of the dataset, so
// admin-a holds `admin` only (the test that checks it comes first and fails otherwise; the other tests still run, so a red first test says the matrix rests on another base).
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";
import Fastify from "fastify";
import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage, parametresStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur, exigerDroitDeclare, garderRoutes } from "../../src/routes/serveur.ts";
import type { MatriceDroits } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { readContent } from "../review-read.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
let client: pg.Client | null = null;

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement());
    depot = creerAccesStockage(base.configuration());
    client = new pg.Client(parametresStockage(base.configuration()));
    await client.connect();
  }
});

after(async () => {
  await client?.end().catch(() => undefined);
  await depot?.fermer();
  await base?.supprimer();
});

const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const DEMANDE = { chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01" };
const COMPLETE = { ...DEMANDE, managementQuestion: "predictability" as const, effect: { text: "Effect.", lang: "en" as const }, cause: { text: "Cause.", lang: "en" as const } };
const SEUIL = { code: "h5_band", value: 0.2, setOn: "2026-10-30" };

// The seven synthetic users of the dataset and their roles (design L1; tests/mothra_donnees/jeu_synthetique.py).
const UTILISATEURS: Array<[string, string[]]> = [
  ["author-synth", ["author", "reviewer"]],
  ["reviewer-synth", ["author", "reviewer"]],
  ["lead-a", ["agile_lead", "author"]],
  ["lead-b", ["agile_lead", "reviewer"]],
  ["lead-c", ["agile_lead", "author"]],
  ["guest-a", []],
  ["admin-a", ["admin"]],
];

function serveur() {
  assert.ok(depot !== null, "the storage access was not created");
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-11-12" },
  });
  return app;
}

async function appeler(app: ReturnType<typeof serveur>, methode: "POST" | "PATCH", url: string, utilisateur: string, corps?: unknown) {
  const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
  return { statut: r.statusCode, corps: r.json() as Record<string, unknown>, brut: r.body };
}

async function compter(table: "sheets" | "threshold_history"): Promise<number> {
  assert.ok(client !== null, "the database client was not created");
  const r = await client.query(`SELECT count(*) AS n FROM mothra.${table}`);
  return Number((r.rows[0] as { n: string }).n);
}

// The sheets the routes act on, written by the storage: a complete draft and a reviewed sheet, both of author-synth.
async function brouillon(): Promise<string> {
  assert.ok(depot !== null);
  return depot.creer({ ...COMPLETE, createdBy: "author-synth" });
}
async function relue(): Promise<string> {
  assert.ok(depot !== null);
  const id = await depot.creer({ ...COMPLETE, createdBy: "author-synth" });
  await depot.relire(id, "reviewer-synth");
  return id;
}

test("the base of this file is clean: the seven users hold the roles of the dataset, admin-a holds admin only", { skip: saut }, async () => {
  assert.ok(depot !== null, "the storage access was not created");
  for (const [id, roles] of UTILISATEURS) {
    assert.deepEqual(await depot.rolesDe(id), roles, id);
  }
  assert.ok(client !== null);
  const admins = await client.query("SELECT user_id FROM mothra.user_roles WHERE role = 'admin'");
  assert.deepEqual(admins.rows, [{ user_id: "admin-a" }]);
});

interface Route {
  nom: string;
  methode: "POST" | "PATCH";
  corps?: unknown;
  // The sheet the route acts on (a fresh one for each call), and its URL.
  url: (id: string) => string;
  preparer: () => Promise<string>;
  // [user, status, code of the answer] for the users holding the role, whom their own check may refuse; every other user answers ROLE_REQUIRED.
  permis: Array<[string, number, string?]>;
}

const ROUTES: Route[] = [
  {
    nom: "create_sheet",
    methode: "POST",
    corps: DEMANDE,
    url: () => "/api/sheets",
    preparer: async () => "0",
    permis: [["author-synth", 200], ["reviewer-synth", 200], ["lead-a", 200], ["lead-c", 200]],
  },
  {
    nom: "complete_draft",
    methode: "PATCH",
    corps: { managementQuestion: "scope_growth" },
    url: (id) => `/api/sheets/${id}`,
    preparer: brouillon,
    permis: [["author-synth", 200], ["reviewer-synth", 403, "NOT_AUTHOR"], ["lead-a", 403, "NOT_AUTHOR"], ["lead-c", 403, "NOT_AUTHOR"]],
  },
  {
    nom: "review_sheet",
    methode: "POST",
    corps: readContent(),
    url: (id) => `/api/sheets/${id}/review`,
    preparer: brouillon,
    permis: [["author-synth", 403, "SELF_REVIEW_REFUSED"], ["reviewer-synth", 200], ["lead-b", 200]],
  },
  {
    nom: "publish_sheet",
    methode: "POST",
    url: (id) => `/api/sheets/${id}/publish`,
    preparer: relue,
    permis: [["author-synth", 200], ["reviewer-synth", 403, "NOT_AUTHOR"], ["lead-a", 403, "NOT_AUTHOR"], ["lead-c", 403, "NOT_AUTHOR"]],
  },
  {
    nom: "set_threshold",
    methode: "POST",
    corps: SEUIL,
    url: () => "/api/thresholds",
    preparer: async () => "0",
    permis: [["author-synth", 200], ["reviewer-synth", 200], ["lead-a", 200], ["lead-c", 200]],
  },
];

test("each synthetic user against each writing route, through the real storage: its own answer with the role, ROLE_REQUIRED without, nothing written on a refusal", { skip: saut }, async () => {
  assert.ok(depot !== null, "the storage access was not created");
  for (const route of ROUTES) {
    for (const [utilisateur] of UTILISATEURS) {
      const id = await route.preparer();
      const app = serveur();
      const avant: { fiches: number; seuils: number; etat: string | undefined | null } = { fiches: await compter("sheets"), seuils: await compter("threshold_history"), etat: id === "0" ? null : (await depot.lire(id))?.state };
      const r = await appeler(app, route.methode, route.url(id), utilisateur, route.corps);
      const quoi = `${route.nom} par ${utilisateur}`;
      const attendu = route.permis.find(([u]) => u === utilisateur);
      if (attendu === undefined) {
        assert.equal(r.statut, 403, quoi);
        assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" }, quoi);
        assert.ok(!r.brut.includes(utilisateur) && !/author|reviewer|agile_lead|admin/.test(r.brut), `${quoi} : ni identifiant ni rôle dans la réponse`);
        assert.equal(await compter("sheets"), avant.fiches, `${quoi} : aucune fiche écrite`);
        assert.equal(await compter("threshold_history"), avant.seuils, `${quoi} : aucun seuil écrit`);
        if (id !== "0") assert.equal((await depot.lire(id))?.state, avant.etat, `${quoi} : la fiche n'a pas changé d'état`);
      } else {
        assert.equal(r.statut, attendu[1], quoi);
        if (attendu[2] !== undefined) assert.deepEqual(r.corps, { error: attendu[2] }, quoi);
        // A success is really written by the storage.
        if (attendu[1] === 200 && route.nom === "create_sheet") assert.equal(await compter("sheets"), avant.fiches + 1, `${quoi} : fiche écrite`);
        if (attendu[1] === 200 && route.nom === "set_threshold") assert.equal(await compter("threshold_history"), avant.seuils + 1, `${quoi} : seuil écrit`);
      }
      await app.close();
    }
  }
});

test("A-64 through the real storage: lead-b and admin-a cannot set a threshold, lead-a can and the stored entry carries the role author", { skip: saut }, async () => {
  assert.ok(client !== null, "the database client was not created");
  const app = serveur();
  const avant = await compter("threshold_history");
  for (const interdit of ["lead-b", "admin-a", "guest-a"]) {
    const r = await appeler(app, "POST", "/api/thresholds", interdit, { code: "h5_band", value: 0.31, setOn: "2026-10-31" });
    assert.deepEqual([r.statut, r.corps], [403, { error: "ROLE_REQUIRED" }], interdit);
  }
  assert.equal(await compter("threshold_history"), avant, "nothing stored by a refusal");
  const ok = await appeler(app, "POST", "/api/thresholds", "lead-a", { code: "h5_band", value: 0.32, setOn: "2026-10-31" });
  assert.equal(ok.statut, 200);
  const ligne = await client.query("SELECT set_by, set_by_role FROM mothra.threshold_history WHERE value = 0.32");
  assert.deepEqual(ligne.rows, [{ set_by: "lead-a", set_by_role: "author" }]);
  await app.close();
});

test("an unknown user answers UNKNOWN_USER and a bad header 400 on each writing route, before any role is read, and nothing is written", { skip: saut }, async () => {
  const app = serveur();
  const avant = { seuils: await compter("threshold_history") };
  for (const route of ROUTES) {
    const id = await route.preparer();
    const avantPrepare = await compter("sheets");
    const etatAvant = id === "0" ? null : (await depot?.lire(id))?.state;
    const inconnu = await appeler(app, route.methode, route.url(id), "ghost-user-7", route.corps);
    assert.deepEqual([inconnu.statut, inconnu.corps], [403, { error: "UNKNOWN_USER" }], route.nom);
    const mauvais = await appeler(app, route.methode, route.url(id), "Not A User", route.corps);
    assert.deepEqual([mauvais.statut, mauvais.corps], [400, { error: "INVALID_REQUEST" }], route.nom);
    assert.equal(await compter("sheets"), avantPrepare, `${route.nom} : aucune fiche écrite par ces refus`);
    if (id !== "0") assert.equal((await depot?.lire(id))?.state, etatAvant, `${route.nom} : la fiche n'a pas changé d'état après ces refus`);
  }
  assert.equal(await compter("threshold_history"), avant.seuils);
  await app.close();
});

test("the administrator is the stored admin: admin-a only, unique in the table, and no other role makes one", { skip: saut }, async () => {
  assert.ok(depot !== null, "the storage access was not created");
  assert.ok(client !== null, "the database client was not created");
  assert.equal(await depot.estAdministrateur("admin-a"), true);
  for (const [id] of UTILISATEURS.filter(([u]) => u !== "admin-a")) {
    assert.equal(await depot.estAdministrateur(id), false, id);
  }
  assert.equal(await depot.estAdministrateur("ghost-user-7"), false);
  // A second holder of admin is refused by the table itself (unique partial index): the stored role stays the one of admin-a.
  await assert.rejects(client.query("INSERT INTO mothra.user_roles (user_id, role) VALUES ('lead-a', 'admin')"), { code: "23505" });
  assert.equal(await depot.estAdministrateur("lead-a"), false);
  const admins = await client.query("SELECT user_id FROM mothra.user_roles WHERE role = 'admin'");
  assert.deepEqual(admins.rows, [{ user_id: "admin-a" }]);
});

// Task 9.1, R3 (D-W2-2 turned round by the author's decision R-20261124-36, F2 (2)): the setting is wired to the guard. Through the real storage,
// with the setting naming admin-a, only admin-a, the caller equal to the setting who holds the stored admin, reaches a manage_accounts route; the
// setting absent, or naming a user without the admin role, nobody does. Before this task the test of the same subject asserted ROLE_REQUIRED for
// admin-a whatever the setting; that assertion is kept as the case "setting absent".
async function appelerLesComptesSurLaBase(administrateur: string | null): Promise<{ reponses: Array<[string, number, unknown]>; atteint: string[] }> {
  assert.ok(depot !== null, "the storage access was not created");
  const matrice: MatriceDroits = { "GET /comptes": "manage_accounts" };
  const app = Fastify({ logger: false, exposeHeadRoutes: false });
  const atteint: string[] = [];
  exigerDroitDeclare(app, matrice);
  garderRoutes(app, matrice, depot, administrateur);
  app.get("/comptes", async () => (atteint.push("comptes"), { ok: true }));
  await app.ready();
  const reponses: Array<[string, number, unknown]> = [];
  for (const [id] of UTILISATEURS) {
    const r = await app.inject({ method: "GET", url: "/comptes", headers: { "x-mothra-user": id } });
    reponses.push([id, r.statusCode, r.json()]);
  }
  await app.close();
  return { reponses, atteint };
}

test("a manage_accounts route answers its content to admin-a alone when the setting names admin-a, the stored admin, and ROLE_REQUIRED to every other user", { skip: saut }, async () => {
  const { reponses, atteint } = await appelerLesComptesSurLaBase("admin-a");
  for (const [id, statut, corps] of reponses) {
    if (id === "admin-a") assert.deepEqual([statut, corps], [200, { ok: true }], id);
    else assert.deepEqual([statut, corps], [403, { error: "ROLE_REQUIRED" }], id);
  }
  assert.deepEqual(atteint, ["comptes"]);
});

test("a manage_accounts route answers ROLE_REQUIRED to every user, admin-a included, when the setting is absent or names a user without the stored admin", { skip: saut }, async () => {
  for (const reglage of [null, "lead-a", "guest-a"]) {
    const { reponses, atteint } = await appelerLesComptesSurLaBase(reglage);
    for (const [id, statut, corps] of reponses) {
      assert.deepEqual([statut, corps], [403, { error: "ROLE_REQUIRED" }], `réglage ${String(reglage)}, appelant ${id}`);
    }
    assert.deepEqual(atteint, [], `réglage ${String(reglage)}`);
  }
});
