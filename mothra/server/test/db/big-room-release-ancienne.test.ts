// Defect 422 of mothra-bigroom-release-calendar (need 1b): the edit of the OLDEST release answered 422 RELEASE_UNKNOWN once the organisation held more
// releases than the read limit of the storage (200), because the route looked the release up in the list limited to the 200 most recent. Written first by the
// tester agent, red until the release is read by its identifier. Level B: a real database only; throwaway database only, skipped, never failed, without
// DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session. Synthetic data only (invented names, invented dates, synthetic users).
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;

const BASE_URL = "/api/big-room/releases";
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-s1", "equipe-s2", "equipe-s3"];
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const NOMBRE_DE_RELEASES = 201;
const IDENTIFIANT_INCONNU = "999999999";

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement());
    depot = creerAccesStockage(base.configuration(), async () => [...EQUIPES_VUES_SYNTHETIQUES]);
    await amorcerProduit();
  }
});

after(async () => {
  await depot?.fermer();
  await base?.supprimer();
});

let produitSynthetique = "";
async function amorcerProduit(): Promise<void> {
  const p = await appeler("POST", "/api/organisation/products", "admin-a", { name: "Produit Synthetique Ancien" });
  assert.ok(p.statut === 200 || p.statut === 201, JSON.stringify(p.corps));
  const id = p.corps.id ?? (p.corps.product as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the seeded product holds no identifier");
  produitSynthetique = String(id);
  const f = await appeler("POST", `/api/organisation/products/${id}/value-streams`, "admin-a", { name: "Flux Synthetique Ancien" });
  assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
  const flux = f.corps.id ?? (f.corps.valueStream as { id?: unknown } | undefined)?.id;
  assert.ok(typeof flux === "string" || typeof flux === "number", "the seeded value stream holds no identifier");
  for (const e of EQUIPES_VUES_SYNTHETIQUES) {
    const a = await appeler("PUT", `/api/organisation/teams/${e}`, "admin-a", { valueStreamId: String(flux) });
    assert.equal(a.statut, 200, JSON.stringify(a.corps));
  }
}

function serveur() {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}

async function appeler(methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown) {
  const app = serveur();
  try {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
    return { statut: r.statusCode, corps: r.json() as Record<string, unknown> };
  } finally {
    await app.close();
  }
}

function jour(decalage: number): string {
  return new Date(Date.UTC(2027, 0, 4) + decalage * 86_400_000).toISOString().slice(0, 10);
}
// Release number `rang`: two weeks, a Monday to a Friday, one iteration, never overlapping another (a step of 14 days); rank 0 is the oldest.
function corpsDeRelease(rang: number, nom: string) {
  const debut = jour(14 * rang);
  const fin = jour(14 * rang + 11);
  return { name: nom, productId: produitSynthetique, debut, fin, iterations: [{ debut, fin }] };
}
function identifiantDe(corps: Record<string, unknown>): string {
  const id = corps.id ?? (corps.release as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the answer holds no release identifier");
  return String(id);
}

test("Defect 422: the oldest of more than 200 releases is still edited (200), and an identifier that exists nowhere still answers 422 RELEASE_UNKNOWN", { skip: saut, timeout: 300_000 }, async () => {
  let plusAncienne = "";
  for (let rang = 0; rang < NOMBRE_DE_RELEASES; rang += 1) {
    const r = await appeler("POST", BASE_URL, "lead-a", corpsDeRelease(rang, `Release Synthetique Ancienne ${rang}`));
    assert.ok(r.statut === 200 || r.statut === 201, `creation ${rang}: ${JSON.stringify(r.corps)}`);
    if (rang === 0) plusAncienne = identifiantDe(r.corps);
  }
  const edition = await appeler("PUT", `${BASE_URL}/${plusAncienne}`, "lead-a", corpsDeRelease(0, "Release Synthetique Ancienne renommee"));
  assert.equal(edition.statut, 200, `the oldest release (${plusAncienne}) is refused: ${JSON.stringify(edition.corps)}`);
  const inconnue = await appeler("PUT", `${BASE_URL}/${IDENTIFIANT_INCONNU}`, "lead-a", corpsDeRelease(0, "Release Synthetique Inconnue"));
  assert.equal(inconnue.statut, 422);
  assert.deepEqual(inconnue.corps, { error: "RELEASE_UNKNOWN" });
});
