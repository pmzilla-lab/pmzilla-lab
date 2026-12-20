// Task 9.1 of the local accounts of Mothra (#714, design L8, L5, L4; decisions R-20261124-36 F2): the four account routes classified
// `manage_accounts`, `GET /api/me` classified `read_self`, with request and response schemas from the contract. The administrator is the caller
// equal to MOTHRA_ADMIN_USER who holds the stored `admin`; `admin` in a body is refused 400; `IDENTIFIER_REFUSED` (422) on the shape of an e-mail
// address or of a ticket key, or on a judged name given to the routes (the judged names come with task 9.4); `ADMIN_PROTECTED` on the deletion of
// the administrator; the neutral order of the identifier; the `admin` row kept by `PUT`. Invented identifiers, a storage double, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { MATRICE_DROITS, construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

// A storage double that counts what a refusal must never do: read or write an account.
class DepotEspion extends DepotMemoire {
  comptesTouches = 0;
  override async listerComptes() {
    this.comptesTouches++;
    return super.listerComptes();
  }
  override async creerCompte(id: string, roles: readonly string[]) {
    this.comptesTouches++;
    return super.creerCompte(id, roles);
  }
  override async definirRoles(id: string, roles: readonly string[]) {
    this.comptesTouches++;
    return super.definirRoles(id, roles);
  }
  override async supprimerCompte(id: string) {
    this.comptesTouches++;
    return super.supprimerCompte(id);
  }
}

// The synthetic users of the slice: lead-a (agile_lead, author), lead-b (agile_lead, reviewer), guest-a (no role), admin-a (admin).
function depotDeComptes(): DepotEspion {
  const depot = new DepotEspion();
  depot.utilisateurs.clear();
  depot.roles.clear();
  const roles: Record<string, string[]> = { "lead-a": ["agile_lead", "author"], "lead-b": ["agile_lead", "reviewer"], "guest-a": [], "admin-a": ["admin"] };
  for (const [id, r] of Object.entries(roles)) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, r);
  }
  return depot;
}

interface Montage {
  administrateur?: string | null;
  avecFiches?: boolean;
  motifs?: readonly RegExp[];
  depot?: DepotEspion;
}

function monter({ administrateur = "admin-a", avecFiches = false, motifs = [], depot = depotDeComptes() }: Montage = {}) {
  const journal = journalCapture();
  const { app, routes } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: { level: "info", stream: journal.stream },
    administrateur,
    comptes: { depot, motifsIdentifiants: motifs },
    ...(avecFiches
      ? { fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], reduite: false, aujourdhui: () => "2026-11-12" } }
      : {}),
  });
  return { app, routes, depot, journal };
}

type Methode = "GET" | "POST" | "PUT" | "DELETE";

async function appeler(app: ReturnType<typeof monter>["app"], methode: Methode, url: string, utilisateur: string | null, payload?: unknown) {
  const r = await app.inject({ method: methode, url, headers: utilisateur === null ? {} : { "x-mothra-user": utilisateur }, payload: payload as object | undefined });
  return { statut: r.statusCode, corps: r.json() as Record<string, unknown>, brut: r.body };
}

const ROUTES_DES_COMPTES = ["GET /api/accounts", "POST /api/accounts", "PUT /api/accounts/:id/roles", "DELETE /api/accounts/:id"] as const;

test("the four account routes are classified manage_accounts and GET /api/me read_self in the rights matrix", () => {
  for (const route of ROUTES_DES_COMPTES) {
    assert.equal(MATRICE_DROITS[route], "manage_accounts", route);
  }
  assert.equal(MATRICE_DROITS["GET /api/me"], "read_self");
});

test("the server built with the account option registers the five routes, each with an entry in the matrix", () => {
  const { routes } = monter();
  const cles = routes.map((r) => `${r.method} ${r.url}`);
  for (const route of [...ROUTES_DES_COMPTES, "GET /api/me"]) {
    assert.ok(cles.includes(route), `route non enregistrée : ${route}`);
  }
  for (const cle of cles) {
    assert.ok(Object.hasOwn(MATRICE_DROITS, cle), `route sans entrée : ${cle}`);
  }
});

test("a storage access without the roles or the account functions is refused at registration", () => {
  for (const manquante of ["rolesDe", "estAdministrateur", "listerComptes", "creerCompte", "definirRoles", "supprimerCompte"]) {
    const depot = depotDeComptes() as unknown as Record<string, unknown>;
    depot[manquante] = undefined;
    assert.throws(
      () => construireServeur({ contrat, acces: new AccesFictif([]), reglageSeuil: null, administrateur: "admin-a", comptes: { depot: depot as unknown as DepotEspion, motifsIdentifiants: [] } }),
      new RegExp(manquante),
      manquante,
    );
  }
});

// R2 (review of slice 0): the guard is set as soon as an action route is registered, independently of the `fiches` option.
test("R2: a server built without the sheet routes but with the account routes answers ROLE_REQUIRED to a caller without the role, nothing read", async () => {
  const { app, depot } = monter({ avecFiches: false });
  for (const [methode, url, payload] of [
    ["GET", "/api/accounts", undefined],
    ["POST", "/api/accounts", { id: "lead-c", roles: ["reviewer"] }],
    ["PUT", "/api/accounts/lead-a/roles", { roles: [] }],
    ["DELETE", "/api/accounts/lead-a", undefined],
  ] as const) {
    for (const utilisateur of ["guest-a", "lead-a", "lead-b"]) {
      const r = await appeler(app, methode, url, utilisateur, payload);
      assert.deepEqual([r.statut, r.corps], [403, { error: "ROLE_REQUIRED" }], `${methode} ${url} par ${utilisateur}`);
    }
  }
  assert.equal(depot.comptesTouches, 0, "aucun compte lu ni écrit sur un refus");
  assert.ok(!depot.utilisateurs.has("lead-c"));
  await app.close();
});

test("with the sheet routes too, the same guard answers the same on the account routes", async () => {
  const { app, depot } = monter({ avecFiches: true });
  const r = await appeler(app, "GET", "/api/accounts", "guest-a");
  assert.deepEqual([r.statut, r.corps], [403, { error: "ROLE_REQUIRED" }]);
  assert.equal(depot.comptesTouches, 0);
  const ok = await appeler(app, "GET", "/api/accounts", "admin-a");
  assert.equal(ok.statut, 200);
  await app.close();
});

test("setting absent: no caller is administrator, admin-a included, and every account route answers ROLE_REQUIRED", async () => {
  const { app, depot } = monter({ administrateur: null });
  for (const [methode, url, payload] of [
    ["GET", "/api/accounts", undefined],
    ["POST", "/api/accounts", { id: "lead-c", roles: [] }],
    ["PUT", "/api/accounts/lead-a/roles", { roles: [] }],
    ["DELETE", "/api/accounts/lead-a", undefined],
  ] as const) {
    const r = await appeler(app, methode, url, "admin-a", payload);
    assert.deepEqual([r.statut, r.corps], [403, { error: "ROLE_REQUIRED" }], `${methode} ${url}`);
  }
  assert.equal(depot.comptesTouches, 0);
  const moi = await appeler(app, "GET", "/api/me", "admin-a");
  assert.deepEqual(moi.corps, { id: "admin-a", roles: ["admin"], admin: false }, "the stored admin role is not enough without the setting");
  await app.close();
});

test("the setting designates another user than the stored admin, or a user without admin: nobody is administrator", async () => {
  for (const designe of ["lead-a", "guest-a", "ghost-user-7"]) {
    const { app } = monter({ administrateur: designe });
    const r = await appeler(app, "GET", "/api/accounts", "admin-a");
    assert.deepEqual([r.statut, r.corps], [403, { error: "ROLE_REQUIRED" }], `réglage ${designe}, admin-a`);
    if (designe !== "ghost-user-7") {
      const lui = await appeler(app, "GET", "/api/accounts", designe);
      assert.deepEqual([lui.statut, lui.corps], [403, { error: "ROLE_REQUIRED" }], `réglage ${designe}, lui-même`);
    }
    await app.close();
  }
});

test("GET /api/accounts answers { accounts: [{ id, roles, admin }] } to the administrator, in the neutral order of the identifier", async () => {
  const depot = depotDeComptes();
  for (const id of ["b-lead", "a_lead", "a-lead"]) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, ["reviewer"]);
  }
  const { app } = monter({ depot });
  const r = await appeler(app, "GET", "/api/accounts", "admin-a");
  assert.equal(r.statut, 200);
  assert.deepEqual(r.corps, {
    accounts: [
      { id: "a-lead", roles: ["reviewer"], admin: false },
      { id: "a_lead", roles: ["reviewer"], admin: false },
      { id: "admin-a", roles: ["admin"], admin: true },
      { id: "b-lead", roles: ["reviewer"], admin: false },
      { id: "guest-a", roles: [], admin: false },
      { id: "lead-a", roles: ["agile_lead", "author"], admin: false },
      { id: "lead-b", roles: ["agile_lead", "reviewer"], admin: false },
    ],
  });
  await app.close();
});

test("POST /api/accounts creates an account: admin-a creates lead-c with reviewer, and lead-c holds reviewer only", async () => {
  const { app, depot } = monter();
  const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-c", roles: ["reviewer"] });
  assert.deepEqual([r.statut, r.corps], [200, { id: "lead-c", roles: ["reviewer"], admin: false }]);
  assert.deepEqual(await depot.rolesDe("lead-c"), ["reviewer"]);
  const sans = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-d", roles: [] });
  assert.deepEqual([sans.statut, sans.corps], [200, { id: "lead-d", roles: [], admin: false }], "an account without a role is valid");
  await app.close();
});

test("POST /api/accounts on an existing identifier answers ACCOUNT_EXISTS (409) and changes nothing", async () => {
  const { app, depot } = monter();
  for (const id of ["lead-a", "admin-a"]) {
    const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id, roles: ["reviewer"] });
    assert.deepEqual([r.statut, r.corps], [409, { error: "ACCOUNT_EXISTS" }], id);
  }
  assert.deepEqual(await depot.rolesDe("lead-a"), ["agile_lead", "author"]);
  assert.deepEqual(await depot.rolesDe("admin-a"), ["admin"]);
  await app.close();
});

test("IDENTIFIER_REFUSED (422) on the shape of a ticket key, without reason or echo, and no account is created", async () => {
  const { app, depot, journal } = monter();
  for (const id of ["lead-12", "proj-1234", "team-proj-12", "abc_d-4"]) {
    const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id, roles: ["reviewer"] });
    assert.deepEqual([r.statut, r.corps], [422, { error: "IDENTIFIER_REFUSED" }], id);
    assert.ok(!r.brut.includes(id), `${id} : l'identifiant n'est pas répété`);
    assert.ok(!depot.utilisateurs.has(id), `${id} : aucun compte créé`);
    assert.ok(!journal.texte().includes(id), `${id} : l'identifiant n'est pas dans le journal`);
  }
  assert.ok(journal.texte().includes('"code":"IDENTIFIER_REFUSED"'));
  await app.close();
});

test("an identifier outside the pattern, or of the shape of an e-mail address, is refused at the request schema (400), never echoed", async () => {
  const { app, depot } = monter();
  for (const id of ["Lead-C", "lead@x", "lead.c", "-lead", "a@b.fr", "a".repeat(65)]) {
    const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id, roles: [] });
    assert.deepEqual([r.statut, r.corps], [400, { error: "INVALID_REQUEST" }], id);
    assert.ok(!r.brut.includes(id));
  }
  assert.equal(depot.comptesTouches, 0);
  await app.close();
});

test("the judged names given to the routes: a name as a whole word is refused (422), the same name glued to a letter is accepted", async () => {
  const { app, depot } = monter({ motifs: motifsDeNoms(["Bluthfield", "XQ"]) });
  for (const id of ["bluthfield-lead", "lead-bluthfield", "bluthfield"]) {
    const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id, roles: [] });
    assert.deepEqual([r.statut, r.corps], [422, { error: "IDENTIFIER_REFUSED" }], id);
    assert.ok(!depot.utilisateurs.has(id));
  }
  for (const id of ["bluthfieldx", "xbluthfield", "bluthfield2", "xq-lead"]) {
    const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id, roles: [] });
    assert.equal(r.statut, 200, id);
  }
  await app.close();
});

test("admin in a body, an unknown role, a duplicate, an undeclared field or a missing field is refused 400, before the guard, and nothing is written", async () => {
  const { app, depot } = monter();
  const mauvais: unknown[] = [
    { id: "lead-c", roles: ["admin"] },
    { id: "lead-c", roles: ["author", "admin"] },
    { id: "lead-c", roles: ["root"] },
    { id: "lead-c", roles: ["author", "author"] },
    { id: "lead-c", roles: ["author"], admin: true },
    { id: "lead-c" },
    { roles: [] },
  ];
  for (const corps of mauvais) {
    for (const utilisateur of ["admin-a", "guest-a", "ghost-user-7"]) {
      const r = await appeler(app, "POST", "/api/accounts", utilisateur, corps);
      assert.deepEqual([r.statut, r.corps], [400, { error: "INVALID_REQUEST" }], `${JSON.stringify(corps)} par ${utilisateur}`);
    }
  }
  for (const corps of [{ roles: ["admin"] }, { roles: ["author", "admin"] }, { roles: ["author"], id: "lead-c" }, {}]) {
    const r = await appeler(app, "PUT", "/api/accounts/lead-a/roles", "admin-a", corps);
    assert.deepEqual([r.statut, r.corps], [400, { error: "INVALID_REQUEST" }], `PUT ${JSON.stringify(corps)}`);
  }
  assert.equal(depot.comptesTouches, 0);
  assert.deepEqual(await depot.rolesDe("lead-a"), ["agile_lead", "author"]);
  await app.close();
});

test("order of the refusals on a creation: 400, UNKNOWN_USER, ROLE_REQUIRED, then IDENTIFIER_REFUSED, then ACCOUNT_EXISTS", async () => {
  const { app } = monter();
  const sans = await appeler(app, "POST", "/api/accounts", null, { id: "lead-12", roles: [] });
  assert.deepEqual([sans.statut, sans.corps], [400, { error: "INVALID_REQUEST" }]);
  const inconnu = await appeler(app, "POST", "/api/accounts", "ghost-user-7", { id: "lead-12", roles: [] });
  assert.deepEqual([inconnu.statut, inconnu.corps], [403, { error: "UNKNOWN_USER" }]);
  const sansRole = await appeler(app, "POST", "/api/accounts", "lead-a", { id: "lead-12", roles: [] });
  assert.deepEqual([sansRole.statut, sansRole.corps], [403, { error: "ROLE_REQUIRED" }]);
  const refuse = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-12", roles: [] });
  assert.deepEqual([refuse.statut, refuse.corps], [422, { error: "IDENTIFIER_REFUSED" }]);
  const existe = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-a", roles: [] });
  assert.deepEqual([existe.statut, existe.corps], [409, { error: "ACCOUNT_EXISTS" }]);
  await app.close();
});

test("PUT /api/accounts/:id/roles replaces the grantable roles, and keeps the admin row of the administrator", async () => {
  const { app, depot } = monter();
  const r = await appeler(app, "PUT", "/api/accounts/lead-a/roles", "admin-a", { roles: ["reviewer"] });
  assert.deepEqual([r.statut, r.corps], [200, { id: "lead-a", roles: ["reviewer"], admin: false }]);
  assert.deepEqual(await depot.rolesDe("lead-a"), ["reviewer"]);
  const vide = await appeler(app, "PUT", "/api/accounts/lead-a/roles", "admin-a", { roles: [] });
  assert.deepEqual([vide.statut, vide.corps], [200, { id: "lead-a", roles: [], admin: false }]);
  // The administrator gives themselves the author role: admin is kept, and admin still grants manage_accounts only.
  const moi = await appeler(app, "PUT", "/api/accounts/admin-a/roles", "admin-a", { roles: ["author"] });
  assert.deepEqual([moi.statut, moi.corps], [200, { id: "admin-a", roles: ["admin", "author"], admin: true }]);
  const retire = await appeler(app, "PUT", "/api/accounts/admin-a/roles", "admin-a", { roles: [] });
  assert.deepEqual([retire.statut, retire.corps], [200, { id: "admin-a", roles: ["admin"], admin: true }], "the admin row is never removed through a route");
  await app.close();
});

test("PUT on an unknown account answers UNKNOWN_ACCOUNT (404); a malformed identifier in the path is an invalid request (400)", async () => {
  const { app } = monter();
  const inconnu = await appeler(app, "PUT", "/api/accounts/ghost-user-7/roles", "admin-a", { roles: ["author"] });
  assert.deepEqual([inconnu.statut, inconnu.corps], [404, { error: "UNKNOWN_ACCOUNT" }]);
  const mauvais = await appeler(app, "PUT", "/api/accounts/Not-An-Id/roles", "admin-a", { roles: ["author"] });
  assert.deepEqual([mauvais.statut, mauvais.corps], [400, { error: "INVALID_REQUEST" }]);
  await app.close();
});

test("DELETE /api/accounts/:id deletes an account and its roles; the administrator cannot be deleted (ADMIN_PROTECTED); an unknown account answers 404", async () => {
  const { app, depot } = monter();
  const r = await appeler(app, "DELETE", "/api/accounts/lead-b", "admin-a");
  assert.deepEqual([r.statut, r.corps], [200, { deleted: true }]);
  assert.ok(!depot.utilisateurs.has("lead-b"));
  assert.deepEqual(await depot.rolesDe("lead-b"), []);
  const moi = await appeler(app, "DELETE", "/api/accounts/admin-a", "admin-a");
  assert.deepEqual([moi.statut, moi.corps], [409, { error: "ADMIN_PROTECTED" }]);
  assert.ok(depot.utilisateurs.has("admin-a"));
  assert.deepEqual(await depot.rolesDe("admin-a"), ["admin"]);
  const inconnu = await appeler(app, "DELETE", "/api/accounts/ghost-user-7", "admin-a");
  assert.deepEqual([inconnu.statut, inconnu.corps], [404, { error: "UNKNOWN_ACCOUNT" }]);
  await app.close();
});

test("a refusal of the guard on the other routes: no account touched, nothing about the user in the answer or the log", async () => {
  const { app, depot, journal } = monter();
  for (const [methode, url, payload] of [
    ["PUT", "/api/accounts/lead-a/roles", { roles: [] }],
    ["DELETE", "/api/accounts/lead-a", undefined],
  ] as const) {
    const r = await appeler(app, methode, url, "lead-b", payload);
    assert.deepEqual([r.statut, r.corps], [403, { error: "ROLE_REQUIRED" }]);
    assert.ok(!/lead-a|lead-b|agile_lead|reviewer/.test(r.brut));
  }
  assert.equal(depot.comptesTouches, 0);
  const texte = journal.texte();
  assert.ok(texte.includes('"code":"ROLE_REQUIRED"'));
  assert.ok(!/lead-a|lead-b|agile_lead|reviewer/.test(texte), "no identifier and no role in the log");
  await app.close();
});

test("a storage failure on an account route answers 503 DATABASE_UNAVAILABLE without detail", async () => {
  const { app, depot, journal } = monter();
  const { BaseIndisponible } = await import("../src/db/acces.ts");
  depot.echec = new BaseIndisponible();
  const r = await appeler(app, "GET", "/api/accounts", "admin-a");
  assert.deepEqual([r.statut, r.corps], [503, { error: "DATABASE_UNAVAILABLE" }]);
  assert.ok(!journal.texte().includes("admin-a"));
  await app.close();
});

test("GET /api/me answers { id, roles, admin } for the caller of the header, whatever the roles", async () => {
  const { app } = monter();
  assert.deepEqual((await appeler(app, "GET", "/api/me", "lead-a")).corps, { id: "lead-a", roles: ["agile_lead", "author"], admin: false });
  assert.deepEqual((await appeler(app, "GET", "/api/me", "guest-a")).corps, { id: "guest-a", roles: [], admin: false }, "a suspended account reads its own roles");
  assert.deepEqual((await appeler(app, "GET", "/api/me", "admin-a")).corps, { id: "admin-a", roles: ["admin"], admin: true });
  await app.close();
});

test("GET /api/me without a valid header answers 400, for an unknown identifier 403 UNKNOWN_USER, and creates no user", async () => {
  const { app, depot } = monter();
  const sans = await appeler(app, "GET", "/api/me", null);
  assert.deepEqual([sans.statut, sans.corps], [400, { error: "INVALID_REQUEST" }]);
  const mauvais = await appeler(app, "GET", "/api/me", "Not A User");
  assert.deepEqual([mauvais.statut, mauvais.corps], [400, { error: "INVALID_REQUEST" }]);
  const inconnu = await appeler(app, "GET", "/api/me", "ghost-user-7");
  assert.deepEqual([inconnu.statut, inconnu.corps], [403, { error: "UNKNOWN_USER" }]);
  assert.ok(!depot.utilisateurs.has("ghost-user-7"));
  assert.ok(!inconnu.brut.includes("ghost-user-7"));
  await app.close();
});
