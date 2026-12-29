// Shared fixtures of the tests of need 1b of mothra-bigroom-release-calendar (task 3.29), written first by the tester agent, without reading the code.
// Level U: invented identifiers (P1, P2, VS1, VS2, team-a, team-b), a storage double, no database.
// Assumptions of the tester not settled by the spec (to confirm, never to weaken a test; a single place to correct if the code names things otherwise):
// the server options are `organisation: { depot, motifsNoms, nomsEquipes }` and `bigRoom: { depot, motifsNoms }`; the storage of the organisation page offers
// the seven methods of DepotOrganisationMemoire below; the routes are GET /api/organisation, POST /api/organisation/products,
// PUT /api/organisation/products/:productId, POST /api/organisation/products/:productId/value-streams, PUT /api/organisation/value-streams/:valueStreamId,
// PUT /api/organisation/teams/:teamId (body { valueStreamId }); a name is written in the body field `name`; a creation answers 200 or 201 with { id };
// GET /api/organisation answers { products: [{ id, name, retired, valueStreams: [{ id, name, retired, teams: [teamId] }] }], teams: [{ id, name?, valueStreamId }] },
// the unattached teams first; `nomsEquipes` is { ouvert(): boolean, nom(teamId): string | undefined }, the team-names setting of the instance.
import { motifsDeNoms } from "@mothra/contract";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { TeamNumbersMemory } from "./team-numbers-double.ts";

export const SENSIBLE = "Zorglub Martin";
export const motifsNoms = motifsDeNoms([SENSIBLE]);

export interface FluxStocke { id: string; name: string; retired: boolean; teams: string[] }
export interface ProduitStocke { id: string; name: string; retired: boolean; valueStreams: FluxStocke[] }

// A storage of the organisation page that holds state and records its writes.
export class DepotOrganisationMemoire {
  produits: ProduitStocke[] = [];
  equipesVues = new Set<string>(["team-a", "team-b", "team-c"]);
  ecritures: string[] = [];
  appels: string[] = [];
  // The lasting team numbers (R-1114); shared with the storage of the sheets when a test needs the same ones on both pages.
  numbers = new TeamNumbersMemory();
  private suivant = 1;

  async numerosEquipes(teams: readonly string[]): Promise<Map<string, number>> {
    this.appels.push("numerosEquipes");
    return this.numbers.numerosEquipes(teams);
  }

  async lireOrganisation(): Promise<{ produits: ProduitStocke[]; equipesVues: string[] }> {
    this.appels.push("lireOrganisation");
    return { produits: structuredClone(this.produits), equipesVues: [...this.equipesVues] };
  }
  async creerProduit(name: string): Promise<string> {
    this.ecritures.push("creerProduit");
    const id = "p" + this.suivant++;
    this.produits.push({ id, name, retired: false, valueStreams: [] });
    return id;
  }
  async renommerProduit(id: string, name: string): Promise<void> {
    this.ecritures.push("renommerProduit");
    const p = this.produits.find((x) => x.id === id);
    if (p !== undefined) p.name = name;
  }
  async retirerProduit(id: string): Promise<void> {
    this.ecritures.push("retirerProduit");
    const p = this.produits.find((x) => x.id === id);
    if (p !== undefined) p.retired = true;
  }
  async creerValueStream(produitId: string, name: string): Promise<string> {
    this.ecritures.push("creerValueStream");
    const id = "v" + this.suivant++;
    this.produits.find((x) => x.id === produitId)?.valueStreams.push({ id, name, retired: false, teams: [] });
    return id;
  }
  async renommerValueStream(id: string, name: string): Promise<void> {
    this.ecritures.push("renommerValueStream");
    for (const p of this.produits) for (const f of p.valueStreams) if (f.id === id) f.name = name;
  }
  async retirerValueStream(id: string): Promise<void> {
    this.ecritures.push("retirerValueStream");
    for (const p of this.produits) for (const f of p.valueStreams) if (f.id === id) f.retired = true;
  }
  async rattacherEquipe(equipe: string, valueStreamId: string): Promise<void> {
    this.ecritures.push("rattacherEquipe");
    for (const p of this.produits) for (const f of p.valueStreams) f.teams = f.teams.filter((t) => t !== equipe);
    for (const p of this.produits) for (const f of p.valueStreams) if (f.id === valueStreamId) f.teams.push(equipe);
  }
}

// A storage that records every call and refuses it: a refusal decided before any read or write must reach no storage at all.
export function depotQuiRefuse() {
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

// The synthetic accounts: admin-a (the designated administrator, role admin only), admin-lead (the designated administrator of another instance, who
// also holds agile_lead), lead-a (agile_lead, author), guest-a (no role).
export function comptes(): DepotMemoire {
  const d = new DepotMemoire();
  d.utilisateurs.clear();
  d.roles.clear();
  const roles: Record<string, string[]> = { "admin-a": ["admin"], "admin-lead": ["admin", "agile_lead"], "lead-a": ["agile_lead", "author"], "guest-a": [] };
  for (const [id, r] of Object.entries(roles)) {
    d.utilisateurs.add(id);
    d.roles.set(id, r);
  }
  return d;
}

export interface Montage {
  administrateur?: string;
  organisation?: unknown;
  bigRoom?: unknown;
  nomsEquipes?: { ouvert(): boolean; nom(id: string): string | undefined };
}

export async function monter({ administrateur = "admin-a", organisation, bigRoom, nomsEquipes }: Montage = {}) {
  const journal = journalCapture();
  const depotComptes = comptes();
  const org = organisation ?? { depot: new DepotOrganisationMemoire(), motifsNoms, nomsEquipes: nomsEquipes ?? { ouvert: () => false, nom: () => undefined } };
  const options = {
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: { level: "info", stream: journal.stream },
    administrateur,
    comptes: { depot: depotComptes, motifsIdentifiants: [] },
    fiches: { depot: depotComptes, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-12-14" },
    organisation: org,
    ...(bigRoom === undefined ? {} : { bigRoom }),
  };
  const { app, routes } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  await app.ready();
  return { app, routes, journal };
}

export async function appeler(app: Awaited<ReturnType<typeof monter>>["app"], methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown) {
  const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
  let json: Record<string, unknown> = {};
  try { json = r.json() as Record<string, unknown>; } catch { json = {}; }
  return { statut: r.statusCode, corps: json, brut: r.body };
}

export const ORG = "/api/organisation";
export const ROUTES_ORGANISATION: Array<[string, string, string, unknown]> = [
  ["GET", ORG, "GET " + ORG, undefined],
  ["POST", ORG + "/products", "POST " + ORG + "/products", { name: "P1" }],
  ["PUT", ORG + "/products/p1", "PUT " + ORG + "/products/:productId", { name: "P1 bis" }],
  ["POST", ORG + "/products/p1/value-streams", "POST " + ORG + "/products/:productId/value-streams", { name: "VS1" }],
  ["PUT", ORG + "/value-streams/v1", "PUT " + ORG + "/value-streams/:valueStreamId", { retired: true }],
  ["PUT", ORG + "/teams/team-a", "PUT " + ORG + "/teams/:teamId", { valueStreamId: "v1" }],
];
