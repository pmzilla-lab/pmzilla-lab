// Task 5.3 (design L1, L3, L4, L7; decision R-20261116-52): the role guard on the writing routes. Each writing route answers ROLE_REQUIRED (403)
// to a user without the role and its own answer to a user with it; order of the answers 400, UNKNOWN_USER, ROLE_REQUIRED, then the checks of the
// route; on a refusal nothing is stored and no sheet is read; neither the identifier nor the roles reach the answer or the log; the guard is closed
// on a route without an entry or with several methods; a storage without the roles function is refused at registration; the storage refuses an
// entry of the threshold history without a role. Invented identifiers, a storage double, no database.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";
import Fastify from "fastify";

import { chargerConfiguration } from "../src/config/index.ts";
import { creerAccesStockage } from "../src/db/stockage.ts";
import { BaseIndisponible } from "../src/db/acces.ts";
import { garderRoutes, construireServeur } from "../src/routes/serveur.ts";
import type { MatriceDroits } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, envMinimal, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const DEMANDE = { chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01" };
const COMPLETE = { ...DEMANDE, managementQuestion: "predictability" as const, effect: { text: "Effect.", lang: "en" as const }, cause: { text: "Cause.", lang: "en" as const } };
const SEUIL = { code: "h5_band", value: 0.2, setOn: "2026-10-30" };

// A storage double that counts what a refusal must never do: read a sheet, read the thresholds.
class DepotEspion extends DepotMemoire {
  lectures = 0;
  seuilsLus = 0;
  override async lire(id: string) {
    this.lectures++;
    return super.lire(id);
  }
  override async seuils() {
    this.seuilsLus++;
    return super.seuils();
  }
}

// The synthetic users of task 5.3: lead-a and lead-b hold agile_lead (the second is a reviewer, the first an author), guest-a no role, admin-a admin only.
function depotDeRoles(): DepotEspion {
  const depot = new DepotEspion();
  const roles: Record<string, string[]> = {
    "author-a": ["author"],
    "reviewer-a": ["reviewer"],
    "lead-a": ["agile_lead", "author"],
    "lead-b": ["agile_lead", "reviewer"],
    "guest-a": [],
    "admin-a": ["admin"],
    // A second holder of the stored admin, only a double can hold (the table has a unique partial index): the guard must not rest on that.
    "admin-b": ["admin"],
  };
  for (const [id, r] of Object.entries(roles)) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, r);
  }
  return depot;
}

function monter(depot: DepotEspion = depotDeRoles()) {
  const journal = journalCapture();
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: { level: "info", stream: journal.stream },
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-11-12" },
  });
  return { app, depot, journal };
}

async function appeler(app: ReturnType<typeof monter>["app"], method: "GET" | "POST" | "PATCH", url: string, utilisateur: string | null, payload?: unknown) {
  const r = await app.inject({ method, url, headers: utilisateur === null ? {} : { "x-mothra-user": utilisateur }, payload: payload as object | undefined });
  return { statut: r.statusCode, corps: r.json() as Record<string, unknown>, brut: r.body };
}

// The sheets the routes act on: "1" a complete draft of author-a, "2" a sheet of author-a already reviewed.
async function preparer(depot: DepotMemoire): Promise<void> {
  await depot.creer({ ...COMPLETE, createdBy: "author-a" });
  await depot.creer({ ...COMPLETE, createdBy: "author-a" });
  await depot.relire("2", "reviewer-a");
}

interface Route {
  nom: string;
  methode: "POST" | "PATCH";
  url: string;
  corps?: unknown;
  // [user, status, code of the answer] : those with the role, then their own check.
  permis: Array<[string, number, string?]>;
}

const ROUTES: Route[] = [
  { nom: "create_sheet", methode: "POST", url: "/api/sheets", corps: DEMANDE, permis: [["author-a", 200], ["lead-a", 200]] },
  { nom: "complete_draft", methode: "PATCH", url: "/api/sheets/1", corps: { managementQuestion: "scope_growth" }, permis: [["author-a", 200], ["lead-a", 403, "NOT_AUTHOR"]] },
  { nom: "review_sheet", methode: "POST", url: "/api/sheets/1/review", corps: readContent(), permis: [["reviewer-a", 200], ["lead-b", 200]] },
  { nom: "publish_sheet", methode: "POST", url: "/api/sheets/2/publish", permis: [["author-a", 200], ["lead-a", 403, "NOT_AUTHOR"]] },
  { nom: "set_threshold", methode: "POST", url: "/api/thresholds", corps: SEUIL, permis: [["author-a", 200], ["lead-a", 200]] },
];
const UTILISATEURS = ["author-a", "reviewer-a", "lead-a", "lead-b", "guest-a", "admin-a"];

test("each writing route answers its own answer to the users with its role and ROLE_REQUIRED to every other known user, nothing stored nor read", async () => {
  for (const route of ROUTES) {
    for (const utilisateur of UTILISATEURS) {
      const { app, depot } = monter();
      await preparer(depot);
      const avant = { appels: [...depot.appels], fiches: depot.fiches.size, historique: depot.historique.length };
      depot.lectures = 0;
      depot.seuilsLus = 0;
      const attendu = route.permis.find(([u]) => u === utilisateur);
      const r = await appeler(app, route.methode, route.url, utilisateur, route.corps);
      const quoi = `${route.nom} par ${utilisateur}`;
      if (attendu === undefined) {
        assert.equal(r.statut, 403, quoi);
        assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" }, quoi);
        assert.deepEqual([...depot.appels], avant.appels, `${quoi} : rien d'écrit`);
        assert.equal(depot.fiches.size, avant.fiches, quoi);
        assert.equal(depot.historique.length, avant.historique, quoi);
        assert.equal(depot.lectures, 0, `${quoi} : aucune fiche lue`);
        assert.equal(depot.seuilsLus, 0, `${quoi} : aucun seuil lu`);
        assert.ok(!r.brut.includes(utilisateur) && !/author|reviewer|agile_lead|admin/.test(r.brut), `${quoi} : ni identifiant ni rôle dans la réponse`);
      } else {
        assert.equal(r.statut, attendu[1], quoi);
        if (attendu[2] !== undefined) assert.deepEqual(r.corps, { error: attendu[2] }, quoi);
      }
      await app.close();
    }
  }
});

test("SELF_REVIEW_REFUSED and NOT_AUTHOR are still answered to a user holding the role", async () => {
  const { app, depot } = monter();
  depot.utilisateurs.add("agile-lead-9");
  depot.roles.set("agile-lead-9", ["author", "reviewer"]);
  await depot.creer({ ...COMPLETE, createdBy: "agile-lead-9" });
  const propre = await appeler(app, "POST", "/api/sheets/1/review", "agile-lead-9");
  assert.equal(propre.statut, 403);
  assert.deepEqual(propre.corps, { error: "SELF_REVIEW_REFUSED" });
  await app.close();
});

test("A-64: lead-b cannot set a threshold, lead-a can and the entry carries the role author, admin-a holding admin only cannot", async () => {
  const { app, depot } = monter();
  for (const interdit of ["lead-b", "admin-a"]) {
    const r = await appeler(app, "POST", "/api/thresholds", interdit, SEUIL);
    assert.equal(r.statut, 403, interdit);
    assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" }, interdit);
  }
  assert.equal(depot.historique.length, 0);
  const ok = await appeler(app, "POST", "/api/thresholds", "lead-a", SEUIL);
  assert.equal(ok.statut, 200);
  assert.equal(depot.historique.length, 1);
  assert.deepEqual(depot.historique[0], { code: "h5_band", value: 0.2, setOn: "2026-10-30", setBy: "lead-a", setByRole: "author" });
  const lu = await appeler(app, "GET", "/api/thresholds", null);
  assert.deepEqual(lu.corps, { thresholds: [{ code: "h5_band", value: 0.2, setOn: "2026-10-30" }] }, "GET /api/thresholds unchanged: no setBy, no role");
  await app.close();
});

test("order of the answers: 400 first (header or request schema), then UNKNOWN_USER, then ROLE_REQUIRED, then the checks of the route", async () => {
  const { app, depot } = monter();
  await preparer(depot);
  // A body that breaks the request schema: 400 for a known user, a user without the role and an unknown one alike, never a 403 before it.
  for (const utilisateur of ["author-a", "guest-a", "ghost-user-7"]) {
    const creation = await appeler(app, "POST", "/api/sheets", utilisateur, { ...DEMANDE, verdict: "confirmed" });
    assert.equal(creation.statut, 400, `creation par ${utilisateur}`);
    assert.deepEqual(creation.corps, { error: "INVALID_REQUEST" });
    const modification = await appeler(app, "PATCH", "/api/sheets/1", utilisateur, { verdict: "confirmed" });
    assert.equal(modification.statut, 400, `modification par ${utilisateur}`);
    const seuil = await appeler(app, "POST", "/api/thresholds", utilisateur, { ...SEUIL, value: "0.2" });
    assert.equal(seuil.statut, 400, `seuil par ${utilisateur}`);
  }
  // No header, or a header that is not an identifier: 400 whatever the route.
  for (const route of ROUTES) {
    const sans = await appeler(app, route.methode, route.url, null, route.corps);
    assert.equal(sans.statut, 400, `${route.nom} sans en-tête`);
    const mauvais = await appeler(app, route.methode, route.url, "Not A User", route.corps);
    assert.equal(mauvais.statut, 400, `${route.nom} en-tête mal formé`);
  }
  // A valid request: unknown user before the missing role.
  const inconnu = await appeler(app, "POST", "/api/sheets", "ghost-user-7", DEMANDE);
  assert.deepEqual([inconnu.statut, inconnu.corps], [403, { error: "UNKNOWN_USER" }]);
  const sansRole = await appeler(app, "POST", "/api/sheets", "guest-a", DEMANDE);
  assert.deepEqual([sansRole.statut, sansRole.corps], [403, { error: "ROLE_REQUIRED" }]);
  // The check of the route comes after the guard: the role is held, the sheet is unknown.
  const absente = await appeler(app, "PATCH", "/api/sheets/99", "author-a", { managementQuestion: "scope_growth" });
  assert.deepEqual([absente.statut, absente.corps], [404, { error: "UNKNOWN_SHEET" }]);
  await app.close();
});

test("the log of a refusal holds its code only: neither the identifier nor the role", async () => {
  const { app, journal } = monter();
  await appeler(app, "POST", "/api/sheets", "guest-a", DEMANDE);
  await appeler(app, "POST", "/api/sheets", "ghost-user-7", DEMANDE);
  // Users who hold roles: a log of the roles read would no longer be empty.
  await appeler(app, "POST", "/api/thresholds", "lead-b", SEUIL);
  await appeler(app, "POST", "/api/sheets", "admin-a", DEMANDE);
  const texte = journal.texte();
  assert.ok(texte.includes('"code":"ROLE_REQUIRED"') && texte.includes('"code":"UNKNOWN_USER"'), "the refusals are logged with their code");
  assert.ok(!texte.includes("guest-a") && !texte.includes("ghost-user-7") && !texte.includes("lead-b") && !texte.includes("admin-a"), "no identifier in the log");
  assert.ok(!/author|reviewer|agile_lead|management|admin/.test(texte), "no role in the log");
  await app.close();
});

test("a storage failure during the guard answers 503 DATABASE_UNAVAILABLE and stores nothing", async () => {
  const depot = depotDeRoles();
  depot.echec = new BaseIndisponible();
  const { app, journal } = monter(depot);
  const r = await appeler(app, "POST", "/api/sheets", "author-a", DEMANDE);
  assert.deepEqual([r.statut, r.corps], [503, { error: "DATABASE_UNAVAILABLE" }]);
  assert.ok(!journal.texte().includes("author-a"));
  await app.close();
});

// The guard on a bare instance: a route of the matrix reserved to an action, then to a role, a route outside the matrix, a route with two methods.
async function instanceNue(matrice: MatriceDroits, enregistrer: (app: ReturnType<typeof Fastify>, atteint: string[]) => void, administrateur: string | null = null) {
  const depot = depotDeRoles();
  const journal = journalCapture();
  const app = Fastify({ logger: { level: "info", stream: journal.stream }, exposeHeadRoutes: false });
  const atteint: string[] = [];
  garderRoutes(app, matrice, depot, administrateur);
  enregistrer(app, atteint);
  await app.ready();
  return { app, atteint, journal };
}

test("a header present but not an identifier answers 400 on the guard, never UNKNOWN_USER (the pattern is applied, not only the type)", async () => {
  const matrice: MatriceDroits = { "GET /essai": "review_sheet", "GET /reserve": { role: "agile_lead" } };
  const { app, atteint } = await instanceNue(matrice, (a, h) => {
    a.get("/essai", async () => (h.push("essai"), { ok: true }));
    a.get("/reserve", async () => (h.push("reserve"), { ok: true }));
  });
  for (const mauvais of ["Reviewer-A", "reviewer a", "-reviewer-a", "", "a".repeat(65), "reviewer-a;"]) {
    for (const url of ["/essai", "/reserve"]) {
      const r = await app.inject({ method: "GET", url, headers: { "x-mothra-user": mauvais } });
      assert.equal(r.statusCode, 400, `${url} avec « ${mauvais} »`);
      assert.deepEqual(r.json(), { error: "INVALID_REQUEST" });
    }
  }
  assert.deepEqual(atteint, []);
  await app.close();
});

test("the guard checks an action code of the matrix through the roles of the contract: reviewer-a reviews, author-a does not", async () => {
  const matrice: MatriceDroits = { "GET /essai": "review_sheet" };
  const { app, atteint } = await instanceNue(matrice, (a, h) => a.get("/essai", async () => (h.push("essai"), { ok: true })));
  assert.equal((await app.inject({ method: "GET", url: "/essai", headers: { "x-mothra-user": "reviewer-a" } })).statusCode, 200);
  const refus = await app.inject({ method: "GET", url: "/essai", headers: { "x-mothra-user": "author-a" } });
  assert.deepEqual([refus.statusCode, refus.json()], [403, { error: "ROLE_REQUIRED" }]);
  assert.deepEqual(atteint, ["essai"], "the handler ran once, for the reviewer");
  await app.close();
});

// Task 9.1, R3 (application of D-W2-2; the author's decision R-20261124-36, F2 (2), turns round the assertion that froze `estAdministrateur` false):
// the setting MOTHRA_ADMIN_USER is wired into the guard, `estAdministrateur` is true only for the caller equal to the setting who holds the
// stored `admin`. Before this task the test of the same name asserted that admin-a gets ROLE_REQUIRED whatever the setting; that assertion is kept
// below as the case "setting absent" and turned for the designated administrator.
async function appelerLesComptes(administrateur: string | null, utilisateur: string) {
  const matrice: MatriceDroits = { "GET /comptes": "manage_accounts" };
  const { app, atteint } = await instanceNue(matrice, (a, h) => a.get("/comptes", async () => (h.push("comptes"), { ok: true })), administrateur);
  const r = await app.inject({ method: "GET", url: "/comptes", headers: { "x-mothra-user": utilisateur } });
  await app.close();
  return { statut: r.statusCode, corps: r.json() as Record<string, unknown>, atteint };
}

test("manage_accounts is granted to the caller equal to MOTHRA_ADMIN_USER who holds the stored admin: admin-a reaches the handler (D-W2-2 turned, R-20261124-36 F2 (2))", async () => {
  const r = await appelerLesComptes("admin-a", "admin-a");
  assert.deepEqual([r.statut, r.corps], [200, { ok: true }]);
  assert.deepEqual(r.atteint, ["comptes"]);
});

test("manage_accounts stays refused for a caller other than MOTHRA_ADMIN_USER, even one holding the stored admin, and for the caller equal to the setting without the admin role", async () => {
  // admin-b holds the stored admin in the double (the table allows one holder; the guard does not rely on it), the setting names admin-a.
  for (const utilisateur of ["admin-b", "lead-a", "guest-a"]) {
    const r = await appelerLesComptes("admin-a", utilisateur);
    assert.deepEqual([r.statut, r.corps, r.atteint], [403, { error: "ROLE_REQUIRED" }, []], `réglage admin-a, appelant ${utilisateur}`);
  }
  // The setting names lead-a, who holds agile_lead and author but not admin: equal to the setting is not enough, and admin-a is not the setting.
  for (const utilisateur of ["lead-a", "admin-a"]) {
    const r = await appelerLesComptes("lead-a", utilisateur);
    assert.deepEqual([r.statut, r.corps, r.atteint], [403, { error: "ROLE_REQUIRED" }, []], `réglage lead-a, appelant ${utilisateur}`);
  }
});

test("manage_accounts with the setting absent: admin-a, holding the stored admin, gets ROLE_REQUIRED and the handler never runs (the closed state, as before the wiring)", async () => {
  const r = await appelerLesComptes(null, "admin-a");
  assert.deepEqual([r.statut, r.corps, r.atteint], [403, { error: "ROLE_REQUIRED" }, []]);
});

test("the guard is closed: a route absent from the matrix, or registered with several methods, is refused and its handler never runs", async () => {
  const matrice: MatriceDroits = { "GET,POST /multi": "open", "GET /ouverte": "open" };
  const { app, atteint } = await instanceNue(matrice, (a, h) => {
    a.get("/ouverte", async () => (h.push("ouverte"), { ok: true }));
    a.get("/absente", async () => (h.push("absente"), { ok: true }));
    a.route({ method: ["GET", "POST"], url: "/multi", handler: async () => (h.push("multi"), { ok: true }) });
  });
  const ouverte = await app.inject({ method: "GET", url: "/ouverte" });
  assert.equal(ouverte.statusCode, 200);
  for (const [methode, url] of [["GET", "/absente"], ["GET", "/multi"], ["POST", "/multi"]] as const) {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": "author-a" } });
    assert.equal(r.statusCode, 403, `${methode} ${url}`);
    assert.deepEqual(r.json(), { error: "ROLE_REQUIRED" });
  }
  assert.deepEqual(atteint, ["ouverte"]);
  // A URL no route serves stays a 404 of the framework, not a guard answer.
  assert.equal((await app.inject({ method: "GET", url: "/nulle-part" })).statusCode, 404);
  await app.close();
});

test("the pattern of an identifier is written once, exported by the sheet routes and used by the server", () => {
  const lire = (nom: string) => readFileSync(new URL(`../src/routes/${nom}`, import.meta.url), "utf8");
  const forme = "a-z0-9_-]{0,63}";
  assert.equal(lire("fiches.ts").split(forme).length - 1, 1, "fiches.ts holds the pattern once");
  assert.equal(lire("serveur.ts").split(forme).length - 1, 0, "serveur.ts holds no copy of the pattern");
  assert.match(lire("fiches.ts"), /export const MOTIF_UTILISATEUR/);
  assert.match(lire("serveur.ts"), /MOTIF_UTILISATEUR/);
});

test("a storage access without the roles function is refused at the registration of the sheet routes", () => {
  const sansRoles = new DepotMemoire() as unknown as Record<string, unknown>;
  sansRoles["rolesDe"] = undefined;
  assert.throws(
    () =>
      construireServeur({
        contrat,
        acces: new AccesFictif([]),
        lireSeuil: async () => 5,
        fiches: { depot: sansRoles as unknown as DepotMemoire, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-11-12" },
      }),
    /rolesDe/,
  );
});

test("the storage refuses an entry of the threshold history without a role, with a code, before any connection (R-20261116-52)", async () => {
  const acces = creerAccesStockage(chargerConfiguration(envMinimal({ DBTEST_PORT: "1" })));
  try {
    const sansRole = { code: "h5_band", value: 0.2, setOn: "2026-10-30", setBy: "author-1" } as unknown as Parameters<typeof acces.ajouterSeuil>[0];
    await assert.rejects(acces.ajouterSeuil(sansRole), (erreur: Error & { code?: string }) => erreur.code === "ROLE_REQUIRED" && erreur.name !== "BaseIndisponible");
    // With the role, the write goes to the database: unreachable here, so the usual failure without detail.
    await assert.rejects(acces.ajouterSeuil({ ...sansRole, setByRole: "author" }), (erreur: Error) => erreur.name === "BaseIndisponible");
  } finally {
    await acces.fermer();
  }
});
