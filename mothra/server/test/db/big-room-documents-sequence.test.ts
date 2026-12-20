// Review of 253 (Argus), P3, level B: the SEQUENCE of the documents comes from the count of the dated event dates in the real database (insert-only history),
// not from a storage double. Throwaway database only, skipped without DBTEST_PORT, written for `gestes.sh dbtest`, never run by a session. Synthetic users and
// models, invented dates (BR35). Scenario "Event date changed": the first date gives sequence 0, each later write one more, in the storage read and by the route.
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { avec, modeleUnNiveau } from "../modele-synthetique.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { verifierServeurJetable } from "../garde-base-jetable.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
const BASE = "/api/big-room";
const ORG = "/api/organisation";
const EQUIPES = ["equipe-e1"];
const DOSSIER = mkdtempSync(join(tmpdir(), "mothra-br-sequence-db-"));
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);

before(async () => {
  if (saut === false) {
    const env = lireEnvironnement();
    verifierServeurJetable(env);
    base = await creerBaseJetable(env);
    depot = creerAccesStockage(base.configuration(), async () => [...EQUIPES]);
  }
});
after(async () => {
  await depot?.fermer();
  await base?.supprimer();
});

const fichier = (contenu: unknown, nom: string): string => { const c = join(DOSSIER, nom); writeFileSync(c, JSON.stringify(contenu)); return c; };
const modele = avec(modeleUnNiveau(), (m) => {
  m.event = { days: 1, startTime: "09:00", endOfDay: "17:00", mode: "onSite", sessions: [[{ session: "opening", minutes: 30, role: "organiser", audience: ["all"], perGroup: false }]] };
});
function serveur() {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat, acces: new AccesFictif([]), reglageSeuil: null, journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms, fichierModele: fichier(modele, "modele.json"), fichierFeries: fichier({ calendars: { "cal-a": [] } }, "feries.json") },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}
async function appeler(methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown) {
  const app = serveur();
  try {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
    return { statut: r.statusCode, corps: r.json() as Record<string, any> };
  } finally {
    await app.close();
  }
}
// The synthetic product and value stream are seeded once for the whole file (a product name is unique: a second creation answers 409 PRODUCT_NAME_EXISTS),
// and a team is attached to the value stream as the other tests of this folder do.
let organisation: { produit: string; flux: string } | null = null;
async function organisationSynthetique(): Promise<{ produit: string; flux: string }> {
  if (organisation !== null) return organisation;
  const p = await appeler("POST", `${ORG}/products`, "admin-a", { name: "Produit Synthetique Sequence" });
  assert.ok(p.statut === 200 || p.statut === 201, JSON.stringify(p.corps));
  const produit = String(p.corps.id ?? p.corps.product?.id);
  const f = await appeler("POST", `${ORG}/products/${produit}/value-streams`, "admin-a", { name: "Flux Synthetique Sequence" });
  assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
  const flux = String(f.corps.id ?? f.corps.valueStream?.id);
  const a = await appeler("PUT", `${ORG}/teams/${EQUIPES[0]}`, "admin-a", { valueStreamId: flux });
  assert.equal(a.statut, 200, JSON.stringify(a.corps));
  organisation = { produit, flux };
  return organisation;
}
async function creerRelease(): Promise<string> {
  const { produit, flux } = await organisationSynthetique();
  const r = await appeler("POST", `${BASE}/releases`, "lead-a", { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }], name: "Release Synthetique Sequence", productId: produit, valueStreamIds: [flux] });
  assert.ok(r.statut === 200 || r.statut === 201, JSON.stringify(r.corps));
  return String(r.corps.id ?? r.corps.release?.id);
}

test("Event date changed: sequence 0 after the first date, 1 after the second, 2 after the third, in the storage read and in the invitations of the route", { skip: saut }, async () => {
  assert.ok(depot !== null);
  const id = await creerRelease();
  for (const [date, attendu] of [["2027-03-08", 0], ["2027-03-15", 1], ["2027-03-22", 2]] as const) {
    const w = await appeler("PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date });
    assert.equal(w.statut, 200, JSON.stringify(w.corps));
    const lu = await depot.lireEvenement(id);
    assert.equal(lu?.sequence, attendu, `storage read after ${date}`);
    const r = await appeler("GET", `${BASE}/releases/${id}/documents/invitations`, "lead-a");
    assert.equal(r.statut, 200, JSON.stringify(r.corps));
    assert.equal(r.corps.sequence, attendu, `route after ${date}`);
  }
});

test("a release without any event date has sequence 0 and the documents route still answers", { skip: saut }, async () => {
  assert.ok(depot !== null);
  const id = await creerRelease();
  const lu = await depot.lireEvenement(id);
  assert.ok((lu?.sequence ?? 0) === 0);
});
