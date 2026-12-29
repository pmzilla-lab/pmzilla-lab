// mothra-local-accounts, final review P1 (revues/fin.md, R-20261220-01): scenario "Page of another site", proved strictly. A write that comes
// from another origin (Origin or Sec-Fetch-Site) with a forged declarative identifier is refused by the first hook of the server (A-60) with
// 404 { "error": "NOT_FOUND" }, before any read of a role: no call to the role reads of the storage, no account touched, nothing written.
// New file: the loose test of audit629-l3.test.ts (any 4xx) is kept as it is.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

// A storage double that counts every read of a role or of a user and every touch of an account.
class DepotEspion extends DepotMemoire {
  lectures = 0;
  comptesTouches = 0;
  override async rolesDe(id: string) {
    this.lectures++;
    return super.rolesDe(id);
  }
  override async estAdministrateur(id: string) {
    this.lectures++;
    return super.estAdministrateur(id);
  }
  override async utilisateurExiste(id: string) {
    this.lectures++;
    return super.utilisateurExiste(id);
  }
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
  depot.utilisateurs.add("admin-a");
  depot.roles.set("admin-a", ["admin"]);
  depot.utilisateurs.add("lead-a");
  depot.roles.set("lead-a", ["agile_lead", "author"]);
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: false,
    administrateur: "admin-a",
    comptes: { depot, motifsIdentifiants: [] },
  });
  return { app, depot };
}

const HOTE = "127.0.0.1:3000";
const FORGE = { "x-mothra-user": "admin-a", host: HOTE };

// Each variant of "another site" a browser can send, on its own or together.
const AUTRES_SITES: ReadonlyArray<readonly [string, Record<string, string>]> = [
  ["Origin of another host", { origin: "http://evil.example:3000" }],
  ["Origin of the same host on another port", { origin: "http://127.0.0.1:4000" }],
  ["Sec-Fetch-Site cross-site", { "sec-fetch-site": "cross-site" }],
  ["Sec-Fetch-Site same-site", { "sec-fetch-site": "same-site" }],
  ["Origin and Sec-Fetch-Site of another site", { origin: "http://evil.example:3000", "sec-fetch-site": "cross-site" }],
];

const ECRITURES = [
  ["POST", "/api/accounts", { id: "intrus-a", roles: ["admin"] }],
  ["PUT", "/api/accounts/lead-a/roles", { roles: ["reviewer"] }],
  ["DELETE", "/api/accounts/lead-a", undefined],
] as const;

for (const [nom, entetes] of AUTRES_SITES) {
  for (const [methode, url, payload] of ECRITURES) {
    test(`page of another site: ${methode} ${url} with ${nom} answers 404 NOT_FOUND before any role read, and writes nothing`, async () => {
      const { app, depot } = monter();
      const avant = JSON.stringify([...depot.utilisateurs].sort()) + JSON.stringify([...depot.roles.entries()].sort());
      const r = await app.inject({ method: methode, url, headers: { ...FORGE, ...entetes }, payload: payload as object | undefined });
      assert.equal(r.statusCode, 404);
      assert.equal(r.body, JSON.stringify({ error: "NOT_FOUND" }));
      assert.equal(depot.lectures, 0, "un rôle a été lu avant le refus");
      assert.equal(depot.comptesTouches, 0, "un compte a été touché");
      assert.equal(JSON.stringify([...depot.utilisateurs].sort()) + JSON.stringify([...depot.roles.entries()].sort()), avant);
      await app.close();
    });
  }
}

test("page of another site: a same-origin write with the same forged identifier still reaches the guard of the roles (the refusal above is the origin hook, not a blanket 404)", async () => {
  const { app, depot } = monter();
  const r = await app.inject({
    method: "POST",
    url: "/api/accounts",
    headers: { ...FORGE, origin: `http://${HOTE}`, "sec-fetch-site": "same-origin" },
    payload: { id: "nouveau-a", roles: ["reviewer"] },
  });
  assert.notEqual(r.statusCode, 404);
  assert.ok(depot.lectures > 0, "la garde des rôles doit lire un rôle pour une écriture de même origine");
  await app.close();
});
