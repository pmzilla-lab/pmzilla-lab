// Task 9.1: the "no real data" walk of the API (tasks 6.7, 18.2 and 42.2) extended to the account routes and `GET /api/me`. Every route under
// `/api/accounts` and `/api/me` is walked as the administrator, on a storage double that returns, beside the declared fields, sentinels in fields
// the answers do not declare (a ticket key, a title): no answer holds a sentinel, a ticket-key shape or a count under the threshold. A route added
// under these prefixes and missing from the walk makes the coverage case fail. Invented identifiers only, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SENTINELLE, contrat, AccesFictif } from "./aide.ts";
import { controler } from "./controle.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import type { CompteStocke } from "../src/fiches/depot.ts";
import { construireServeur } from "../src/routes/serveur.ts";

const CLE = "ZZSENT-4242";
const TITRE = "Titre-sentinelle-ne-doit-jamais-sortir";

// A double whose accounts carry fields no answer declares: they must never be serialized.
class DepotAvecChampsEnPlus extends DepotMemoire {
  private ajout<T extends CompteStocke | null>(compte: T): T {
    return compte === null ? compte : ({ ...compte, ticket_key: CLE, title: TITRE, email: SENTINELLE } as T);
  }
  override async listerComptes() {
    return (await super.listerComptes()).map((c) => this.ajout(c));
  }
  override async creerCompte(id: string, roles: readonly string[]) {
    return this.ajout(await super.creerCompte(id, roles));
  }
  override async definirRoles(id: string, roles: readonly string[]) {
    return this.ajout(await super.definirRoles(id, roles));
  }
}

const PREFIXES = ["/api/accounts", "/api/me"];

test("every route under /api/accounts and /api/me, walked as the administrator, holds no sentinel, no key shape and no count under the threshold", async () => {
  const depot = new DepotAvecChampsEnPlus();
  depot.utilisateurs.clear();
  depot.roles.clear();
  for (const [id, roles] of Object.entries({ "admin-a": ["admin"], "lead-a": ["agile_lead", "author"], "lead-b": ["reviewer"] })) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, roles);
  }
  const { app, routes } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: false,
    administrateur: "admin-a",
    comptes: { depot, motifsIdentifiants: [] },
  });
  const requetes: Record<string, { method: "GET" | "POST" | "PUT" | "DELETE"; url: string; payload?: object }> = {
    "GET /api/accounts": { method: "GET", url: "/api/accounts" },
    "POST /api/accounts": { method: "POST", url: "/api/accounts", payload: { id: "lead-c", roles: ["reviewer"] } },
    "PUT /api/accounts/:id/roles": { method: "PUT", url: "/api/accounts/lead-a/roles", payload: { roles: ["author"] } },
    "DELETE /api/accounts/:id": { method: "DELETE", url: "/api/accounts/lead-b" },
    "GET /api/me": { method: "GET", url: "/api/me" },
  };
  const concernees = routes.filter((r) => PREFIXES.some((p) => r.url === p || r.url.startsWith(`${p}/`)));
  const visitees: string[] = [];
  for (const route of concernees) {
    const cle = `${route.method} ${route.url}`;
    const requete = requetes[cle];
    assert.ok(requete !== undefined, `route sans cas dans la marche : ${cle}`);
    const reponse = await app.inject({ method: requete.method, url: requete.url, headers: { "x-mothra-user": "admin-a" }, payload: requete.payload });
    assert.equal(reponse.statusCode, 200, cle);
    assert.deepEqual(controler(cle, reponse.json(), [], [SENTINELLE, TITRE]), [], cle);
    assert.ok(!reponse.body.includes("ticket_key") && !reponse.body.includes("email") && !reponse.body.includes("title"), `${cle} : champ non déclaré servi`);
    visitees.push(cle);
  }
  assert.deepEqual(visitees.sort(), Object.keys(requetes).sort(), "chaque route des comptes est marchée");
  await app.close();
});
