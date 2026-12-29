// Shared fixtures of the tests of the reach routes (mothra-reach-by-release, tasks 4.2 to 4.4), written first by the tester agent, without reading the code.
// Level C: invented identifiers (p1, p2, r-a1, team-a...), storage doubles, no database. Assumptions of the tester not settled by the spec, to confirm and
// never to weaken (a single place to correct if the code names things otherwise):
//   - the server option is `reach: { depot, jeu }`, `jeu` being "synthetic" or "real" like the dataset of the refusal context; the releases are read through
//     the existing `bigRoom.depot` (lireRelease, lireReleases, lireOrganisation), the scope of the caller being the teams seen in the import
//     (`equipesVues`): a release is readable when one of its teams is in it;
//   - the storage of the declarations offers `insererDeclaration(release, counts) -> { declaredAt }` and `lireDernieresDeclarations(releases) -> rows`
//     (the last inserted row of each release, every earlier row staying stored);
//   - POST /api/reach/releases/:release/declarations answers 201 { release, declaredAt }; GET /api/reach/products/:product[?scope=product] answers
//     { product, releases, trend, limits, competingExplanations } (the answer of `reachByRelease` of the contract plus the product identifier), each release
//     entry holding `release`, `releaseDate`, `state` ("declared" | "not_declared") and, when declared, `total`, `counts`, `shares` as masked-or-value cells.
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { corpsSynthetique } from "./depot-memoire.ts";
import { comptes, motifsNoms } from "./organisation-aide.ts";

export interface LigneDeclaration { release: string; solution: number; need: number; outcome: number; declaredAt: string }

export class DepotReachMemoire {
  lignes: LigneDeclaration[] = [];
  appels: string[] = [];
  private jour = 1;
  async insererDeclaration(release: string, counts: { solution: number; need: number; outcome: number }): Promise<{ declaredAt: string }> {
    this.appels.push("insererDeclaration");
    const declaredAt = "2026-12-" + String(this.jour++).padStart(2, "0");
    this.lignes.push({ release, ...counts, declaredAt });
    return { declaredAt };
  }
  async lireDernieresDeclarations(releases: string[]): Promise<LigneDeclaration[]> {
    this.appels.push("lireDernieresDeclarations");
    return releases.flatMap((r) => {
      const propres = this.lignes.filter((l) => l.release === r);
      return propres.length === 0 ? [] : [structuredClone(propres[propres.length - 1]!)];
    });
  }
}

// The releases of the synthetic scenario. The display name is a sentinel that must never come out of the reach answers; team-z is outside the scope.
export const NOM_SENTINELLE = "Release-Sentinelle-Nom";
const iterations = [{ debut: "2027-03-01", fin: "2027-03-12" }];
export const RELEASES = [
  { id: "r-a1", debut: "2027-03-01", fin: "2027-03-12", iterations, name: NOM_SENTINELLE + "-1", productId: "p1", valueStreamIds: ["v1"], teams: ["team-a"] },
  { id: "r-a2", debut: "2027-06-01", fin: "2027-06-11", iterations, name: NOM_SENTINELLE + "-2", productId: "p1", valueStreamIds: ["v1"], teams: ["team-a", "team-z"] },
  { id: "r-out", debut: "2027-09-01", fin: "2027-09-10", iterations, name: NOM_SENTINELLE + "-3", productId: "p1", valueStreamIds: ["v9"], teams: ["team-z"] },
  { id: "r-b1", debut: "2027-04-01", fin: "2027-04-09", iterations, name: NOM_SENTINELLE + "-4", productId: "p2", valueStreamIds: ["v2"], teams: ["team-b"] },
];

export class DepotBigRoomReach {
  appels: string[] = [];
  // The big room routes refuse a storage without the write method: present, and failing if the reach ever called it.
  async creerRelease(): Promise<never> { throw new Error("hors reach"); }
  async lireReleases() { this.appels.push("lireReleases"); return structuredClone(RELEASES); }
  async lireRelease(id: string) { this.appels.push("lireRelease"); return structuredClone(RELEASES.find((r) => r.id === id) ?? null); }
  async lireOrganisation() { this.appels.push("lireOrganisation"); return { produits: [], equipesVues: ["team-a", "team-b"] }; }
}

export const UTILISATEURS_AUTRES_ROLES: Array<[string, string]> = [["manager-a", "management"], ["author-a", "author"], ["reviewer-a", "reviewer"], ["admin-a", "admin"]];

export async function monterReach(jeu: "synthetic" | "real" = "synthetic", depots?: { reach?: unknown; bigRoom?: unknown }, reglageSeuil: number | null = null) {
  const journal = journalCapture();
  const reach = new DepotReachMemoire();
  const bigRoom = new DepotBigRoomReach();
  const depotComptes = comptes();
  for (const [id, role] of UTILISATEURS_AUTRES_ROLES) {
    depotComptes.utilisateurs.add(id);
    depotComptes.roles.set(id, [role]);
  }
  const options = {
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => reglageSeuil ?? 5,
    journal: { level: "info", stream: journal.stream },
    administrateur: "admin-a",
    comptes: { depot: depotComptes, motifsIdentifiants: [] },
    fiches: { depot: depotComptes, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-12-14" },
    bigRoom: { depot: depots?.bigRoom ?? bigRoom, motifsNoms },
    reach: { depot: depots?.reach ?? reach, jeu },
  };
  const { app } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  await app.ready();
  return { app, journal, reach, bigRoom };
}

export async function appelerReach(app: Awaited<ReturnType<typeof monterReach>>["app"], methode: "GET" | "POST", url: string, utilisateur: string, corps?: unknown) {
  const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
  let json: Record<string, any> = {};
  try { json = r.json() as Record<string, any>; } catch { json = {}; }
  return { statut: r.statusCode, corps: json, brut: r.body };
}

export const declarer = (release: string) => "/api/reach/releases/" + release + "/declarations";
export const lireProduit = (produit: string, requete = "") => "/api/reach/products/" + produit + requete;
