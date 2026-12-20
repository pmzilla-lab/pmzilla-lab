// Defects of slice G (TG-3 (a), reserve entry 374; change mothra-bigroom-slice-g-fixes; requirements "The annual calendar holds every release of the year,
// whatever the number of newer releases" and "The event-date proposal finds the next release among all releases"): written first by the tester agent, red
// until the two reads are filtered by what they need and no longer bounded to the newest releases. Level B: the bound is a property of the storage query, a
// double would hide it. Throwaway database only, skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a
// session. Synthetic data only (invented names, invented dates, synthetic users, synthetic model of ../modele-synthetique.ts).
// Scenarios: Old year beyond the bound is complete, Old release without its copy refuses its year, Next release older than the bound.
// The bound is read from the code (`LIMITE_RELEASES` of src/db/stockage.ts), never copied: the fixture creates one more release than the bound after the old ones.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { avec, modeleUnNiveau } from "../modele-synthetique.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;

const BASE = "/api/big-room";
const ORG = "/api/organisation";
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-g1"];
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const DOSSIER = mkdtempSync(join(tmpdir(), "mothra-br-lectures-bornees-db-"));

// The bound of the release list, read from the source of the storage.
function limiteDesReleases(): number {
  const source = readFileSync(new URL("../../src/db/stockage.ts", import.meta.url), "utf8");
  const trouvee = /const LIMITE_RELEASES = (\d+);/.exec(source);
  assert.ok(trouvee !== null, "the bound of the release list (LIMITE_RELEASES) is no longer a constant of src/db/stockage.ts: update the reading here, never a copied number");
  return Number(trouvee[1]);
}

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement());
    depot = creerAccesStockage(base.configuration(), async () => [...EQUIPES_VUES_SYNTHETIQUES]);
  }
});
after(async () => {
  await depot?.fermer();
  await base?.supprimer();
});

const FICHIER_FERIES = join(DOSSIER, "feries.json");
writeFileSync(FICHIER_FERIES, JSON.stringify({ calendars: { "cal-a": [] } }));
const FICHIER_MODELE = join(DOSSIER, "modele.json");
writeFileSync(
  FICHIER_MODELE,
  JSON.stringify(
    avec(modeleUnNiveau(), (m) => {
      m.milestones[0].offsetDays = 28;
    }),
  ),
);

function serveur(fichierModele: string | null) {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms, fichierModele, fichierFeries: FICHIER_FERIES },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}
async function appeler(fichierModele: string | null, methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown) {
  const app = serveur(fichierModele);
  try {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
    return { statut: r.statusCode, corps: r.json() as Record<string, any> };
  } finally {
    await app.close();
  }
}

let organisation: { produit: string; flux: string } | null = null;
async function organisationSynthetique(): Promise<{ produit: string; flux: string }> {
  if (organisation !== null) return organisation;
  const id = (c: Record<string, any>) => String(c.id ?? c.product?.id ?? c.valueStream?.id);
  const p = await appeler(null, "POST", `${ORG}/products`, "admin-a", { name: "Produit Synthetique Bornes" });
  assert.ok(p.statut === 200 || p.statut === 201, JSON.stringify(p.corps));
  const produit = id(p.corps);
  const f = await appeler(null, "POST", `${ORG}/products/${produit}/value-streams`, "admin-a", { name: "Flux Synthetique Bornes" });
  assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
  const flux = id(f.corps);
  const a = await appeler(null, "PUT", `${ORG}/teams/${EQUIPES_VUES_SYNTHETIQUES[0]}`, "admin-a", { valueStreamId: flux });
  assert.equal(a.statut, 200, JSON.stringify(a.corps));
  organisation = { produit, flux };
  return organisation;
}

function jourDepuis(base0: string, decalage: number): string {
  return new Date(Date.parse(`${base0}T00:00:00Z`) + decalage * 86_400_000).toISOString().slice(0, 10);
}
// A release of two weeks, a Monday to a Friday, one iteration.
function corpsDeRelease(debut: string, nom: string, o: { produit: string; flux: string }) {
  const fin = jourDepuis(debut, 11);
  return { name: nom, productId: o.produit, valueStreamIds: [o.flux], debut, fin, iterations: [{ debut, fin }] };
}
async function creer(debut: string, nom: string, fichierModele: string | null): Promise<string> {
  const o = await organisationSynthetique();
  const r = await appeler(fichierModele, "POST", `${BASE}/releases`, "lead-a", corpsDeRelease(debut, nom, o));
  assert.ok(r.statut === 200 || r.statut === 201, `creation ${nom}: ${JSON.stringify(r.corps)}`);
  const id = r.corps.id ?? r.corps.release?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the answer holds no release identifier");
  identifiants.set(debut, String(id));
  return String(id);
}
const identifiants = new Map<string, string>();
async function creerAvecCopie(debut: string, nom: string): Promise<string> {
  const id = await creer(debut, nom, FICHIER_MODELE);
  const e = await appeler(FICHIER_MODELE, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: jourDepuis(debut, 14) });
  assert.equal(e.statut, 200, JSON.stringify(e.corps));
  return id;
}

// The fixture, built once: the old releases first, then one more release than the bound, all later in time and in creation, so that every old release is
// beyond the bound of the release list.
const ANNEE_COMPLETE = "2027";
const ANNEE_SANS_COPIE = "2028";
const DEBUT_PROPOSITION = "2029-01-01"; // a Monday
const DEBUT_SUIVANTE = "2029-01-15"; // a Monday: the proposal is the Monday of the week before
const DEBUT_REMPLISSAGE = "2030-01-07"; // a Monday
let fixture: Promise<void> | null = null;
function amorcer(): Promise<void> {
  fixture ??= (async () => {
    await creerAvecCopie("2027-01-04", "Release Synthetique Complete 1");
    await creerAvecCopie("2027-01-18", "Release Synthetique Complete 2");
    await creerAvecCopie("2028-01-03", "Release Synthetique Avec Copie");
    await creer("2028-01-17", "Release Synthetique Sans Copie", null);
    await creerAvecCopie(DEBUT_PROPOSITION, "Release Synthetique Proposition");
    await creerAvecCopie(DEBUT_SUIVANTE, "Release Synthetique Suivante");
    const nombre = limiteDesReleases() + 1;
    for (let rang = 0; rang < nombre; rang += 1) await creer(jourDepuis(DEBUT_REMPLISSAGE, 14 * rang), `Release Synthetique Remplissage ${rang}`, null);
  })();
  return fixture;
}

test("Old year beyond the bound is complete: the annual calendar of a year older than the bound holds every release of that year, in the order of their start", { skip: saut, timeout: 900_000 }, async () => {
  await amorcer();
  const r = await appeler(FICHIER_MODELE, "GET", `${BASE}/annual-calendar?year=${ANNEE_COMPLETE}`, "lead-a");
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  const cycles = r.corps.cycles as Array<{ debut: string; fin: string }>;
  assert.deepEqual(
    cycles.map((c) => c.debut),
    ["2027-01-04", "2027-01-18"],
    "every release of the old year, in the order of their start, and no release of another year",
  );
});

test("Old release without its copy refuses its year: 409 BIG_ROOM_RELEASE_WITHOUT_MODEL and no calendar, though the release is beyond the bound", { skip: saut, timeout: 900_000 }, async () => {
  await amorcer();
  const r = await appeler(FICHIER_MODELE, "GET", `${BASE}/annual-calendar?year=${ANNEE_SANS_COPIE}`, "lead-a");
  assert.equal(r.statut, 409, JSON.stringify(r.corps));
  assert.deepEqual(r.corps, { error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
});

test("Next release older than the bound: the event-date proposal is computed from it (the Monday of the week before its start), nothing is stored", { skip: saut, timeout: 900_000 }, async () => {
  await amorcer();
  const identifiant = identifiants.get(DEBUT_PROPOSITION);
  assert.ok(identifiant !== undefined, "the fixture did not create the release of the proposal");
  const r = await appeler(FICHIER_MODELE, "GET", `${BASE}/releases/${identifiant}/event-date-proposal`, "lead-a");
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  assert.deepEqual(r.corps, { date: jourDepuis(DEBUT_SUIVANTE, -7) });
});
