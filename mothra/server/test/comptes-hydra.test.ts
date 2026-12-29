// Task 9.3 of the local accounts of Mothra (#714, design L8 and L13; R-20261115-78, K2): in Hydra the only role refused is `management`. A body
// whose roles hold it is refused 422 `ROLE_REFUSED_IN_HYDRA` on `POST /api/accounts` and on `PUT /api/accounts/:id/roles`, after the role guard
// (`ROLE_REQUIRED` first) and before any read or write of the storage, so before `IDENTIFIER_REFUSED`, `ACCOUNT_EXISTS` and `UNKNOWN_ACCOUNT`;
// nothing is written, the identifier is not echoed. `agile_lead`, `author` and `reviewer` are accepted. Invented identifiers, a storage double.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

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

function monter() {
  const depot = new DepotEspion();
  depot.utilisateurs.clear();
  depot.roles.clear();
  const roles: Record<string, string[]> = { "lead-a": ["agile_lead", "author"], "lead-b": ["agile_lead", "reviewer"], "guest-a": [], "admin-a": ["admin"] };
  for (const [id, r] of Object.entries(roles)) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, r);
  }
  const journal = journalCapture();
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: { level: "info", stream: journal.stream },
    administrateur: "admin-a",
    comptes: { depot, motifsIdentifiants: [] },
  });
  return { app, depot, journal };
}

async function appeler(app: ReturnType<typeof monter>["app"], methode: "POST" | "PUT", url: string, utilisateur: string, payload: unknown) {
  const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: payload as object });
  return { statut: r.statusCode, corps: r.json() as Record<string, unknown>, brut: r.body };
}

test("creation with management among the roles is refused 422 ROLE_REFUSED_IN_HYDRA: no account created, no storage call, no identifier echoed", async () => {
  const { app, depot, journal } = monter();
  for (const roles of [["management"], ["agile_lead", "management"], ["author", "reviewer", "management"]]) {
    const r = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-c", roles });
    assert.deepEqual([r.statut, r.corps], [422, { error: "ROLE_REFUSED_IN_HYDRA" }], roles.join());
    assert.ok(!r.brut.includes("lead-c"), "l'identifiant n'est pas répété");
  }
  assert.ok(!depot.utilisateurs.has("lead-c"), "aucun compte créé");
  assert.equal(depot.comptesTouches, 0, "aucun appel au stockage");
  const texte = journal.texte();
  assert.ok(texte.includes('"code":"ROLE_REFUSED_IN_HYDRA"'));
  assert.ok(!texte.includes("lead-c"), "l'identifiant n'est pas dans le journal");
  await app.close();
});

test("adding management to an existing account is refused 422 and its roles are unchanged, no storage call", async () => {
  const { app, depot } = monter();
  const r = await appeler(app, "PUT", "/api/accounts/lead-a/roles", "admin-a", { roles: ["agile_lead", "author", "management"] });
  assert.deepEqual([r.statut, r.corps], [422, { error: "ROLE_REFUSED_IN_HYDRA" }]);
  assert.ok(!r.brut.includes("lead-a"));
  assert.deepEqual(await depot.rolesDe("lead-a"), ["agile_lead", "author"]);
  assert.equal(depot.comptesTouches, 0);
  await app.close();
});

test("the refusal comes before IDENTIFIER_REFUSED, ACCOUNT_EXISTS and UNKNOWN_ACCOUNT, with no read of the storage", async () => {
  const { app, depot } = monter();
  const cle = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-12", roles: ["management"] });
  assert.deepEqual([cle.statut, cle.corps], [422, { error: "ROLE_REFUSED_IN_HYDRA" }], "avant IDENTIFIER_REFUSED");
  const existe = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-a", roles: ["management"] });
  assert.deepEqual([existe.statut, existe.corps], [422, { error: "ROLE_REFUSED_IN_HYDRA" }], "avant ACCOUNT_EXISTS");
  const inconnu = await appeler(app, "PUT", "/api/accounts/ghost-user-7/roles", "admin-a", { roles: ["management"] });
  assert.deepEqual([inconnu.statut, inconnu.corps], [422, { error: "ROLE_REFUSED_IN_HYDRA" }], "avant UNKNOWN_ACCOUNT");
  assert.equal(depot.comptesTouches, 0);
  await app.close();
});

test("a non-administrator asking for management gets ROLE_REQUIRED first, never the refusal of the role", async () => {
  const { app, depot } = monter();
  for (const utilisateur of ["lead-a", "guest-a"]) {
    const creation = await appeler(app, "POST", "/api/accounts", utilisateur, { id: "lead-c", roles: ["management"] });
    assert.deepEqual([creation.statut, creation.corps], [403, { error: "ROLE_REQUIRED" }], `création par ${utilisateur}`);
    const changement = await appeler(app, "PUT", "/api/accounts/lead-a/roles", utilisateur, { roles: ["management"] });
    assert.deepEqual([changement.statut, changement.corps], [403, { error: "ROLE_REQUIRED" }], `changement par ${utilisateur}`);
  }
  const inconnu = await appeler(app, "POST", "/api/accounts", "ghost-user-7", { id: "lead-c", roles: ["management"] });
  assert.deepEqual([inconnu.statut, inconnu.corps], [403, { error: "UNKNOWN_USER" }]);
  assert.equal(depot.comptesTouches, 0);
  await app.close();
});

test("the request schema comes before the refusal: management beside an undeclared field or admin is a 400", async () => {
  const { app } = monter();
  const extra = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-c", roles: ["management"], admin: true });
  assert.deepEqual([extra.statut, extra.corps], [400, { error: "INVALID_REQUEST" }]);
  const admin = await appeler(app, "PUT", "/api/accounts/lead-a/roles", "admin-a", { roles: ["management", "admin"] });
  assert.deepEqual([admin.statut, admin.corps], [400, { error: "INVALID_REQUEST" }]);
  await app.close();
});

test("agile_lead, author and reviewer are accepted on both routes: admin-a creates lead-c with the three, then sets two of them", async () => {
  const { app, depot } = monter();
  const cree = await appeler(app, "POST", "/api/accounts", "admin-a", { id: "lead-c", roles: ["agile_lead", "author", "reviewer"] });
  assert.deepEqual([cree.statut, cree.corps], [200, { id: "lead-c", roles: ["agile_lead", "author", "reviewer"], admin: false }]);
  const change = await appeler(app, "PUT", "/api/accounts/lead-c/roles", "admin-a", { roles: ["agile_lead", "reviewer"] });
  assert.deepEqual([change.statut, change.corps], [200, { id: "lead-c", roles: ["agile_lead", "reviewer"], admin: false }]);
  assert.deepEqual(await depot.rolesDe("lead-c"), ["agile_lead", "reviewer"]);
  await app.close();
});
