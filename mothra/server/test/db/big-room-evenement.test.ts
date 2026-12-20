// Task 4.1 of mothra-bigroom-event-plan (tasks 4.4 and 4.6; requirements "The event date is proposed and set by the organiser, with warnings and no refusal",
// "A release keeps the big room model copied at its creation", "The big room model holds no person, address or free text"; BR21, BR25, BR27): written first by
// the tester agent, without reading the code. Level B: only a real database holds rights, constraints and insert-only histories. Throwaway database only,
// skipped, never failed, without DBTEST_PORT (guard of stockage.test.ts); written for the run of `gestes.sh dbtest`, never run by a session. Synthetic users
// of the dataset (lead-a holds agile_lead), invented dates, synthetic models of contract/test/modele-synthetique.ts.
// Scenarios: Date in a leave period, Without the role (nothing stored), Model changed after creation, Release created without a model, dated insert-only
// event date, the rights and the columns of the new tables (migration 0053).
// Assumptions of the tester not settled by the spec, pinned here so that a single place is corrected (to confirm, never to weaken): the routes and options of
// big-room-evenement-routes.test.ts; the answers are { dateEvenement, avertissements } for the PUT and { dateEvenement, avertissements, jalons, synchros }
// for the plan (contract names of composerCalendrierAnnuel); the tables of the migration are `mothra` tables whose name holds "event" (the dated event dates)
// and "model" (the model copied into a release), found by name pattern as in big-room-calendrier.test.ts; the copy of the model is one row per release, its
// column set holds no person, address or key.
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";
import pg from "pg";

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
let admin: pg.Client | null = null;

const ROLE_STOCKAGE = "pmzilla_mothra";
const BASE = "/api/big-room";
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-e1"];
const ORG = "/api/organisation";
let organisationAmorcee: { produit: string; flux: string } | null = null;
const DOSSIER = mkdtempSync(join(tmpdir(), "mothra-br-evenement-db-"));
let compteur = 0;

before(async () => {
  if (saut === false) {
    const env = lireEnvironnement();
    base = await creerBaseJetable(env);
    depot = creerAccesStockage(base.configuration(), async () => [...EQUIPES_VUES_SYNTHETIQUES]);
    const { hote, port, motDePasseSuper } = verifierServeurJetable(env);
    admin = new pg.Client({ host: hote, port, user: "postgres", password: motDePasseSuper, database: base.nom });
    await admin.connect();
  }
});
after(async () => {
  await admin?.end().catch(() => undefined);
  await depot?.fermer();
  await base?.supprimer();
});

function sql(): pg.Client {
  assert.ok(admin !== null, "the administration client of the throwaway database was not created");
  return admin;
}
function ecrire(contenu: unknown): string {
  compteur += 1;
  const chemin = join(DOSSIER, `f-${compteur}.json`);
  writeFileSync(chemin, JSON.stringify(contenu));
  return chemin;
}
const FERIES = () => ecrire({ calendars: { "cal-a": [] } });

function modele(offsetAnnonce: number, conges: Array<{ from: string; to: string }> = []) {
  return avec(modeleUnNiveau(), (m) => {
    m.milestones[0].offsetDays = offsetAnnonce;
    m.leavePeriods = conges;
  });
}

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
    bigRoom: { depot, motifsNoms, fichierModele, fichierFeries: FERIES() },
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

const CALENDRIER = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
// Contract of need 1b: a valid name (40 characters at most), a product and a list of value streams; the synthetic product and value stream are seeded once, by the routes of the administrator.
async function organisationSynthetique(fichierModele: string | null): Promise<{ produit: string; flux: string }> {
  if (organisationAmorcee !== null) return organisationAmorcee;
  const id = (c: Record<string, any>) => String(c.id ?? c.product?.id ?? c.valueStream?.id);
  const p = await appeler(fichierModele, "POST", `${ORG}/products`, "admin-a", { name: "Produit Synthetique Evenement" });
  assert.ok(p.statut === 200 || p.statut === 201, JSON.stringify(p.corps));
  const produit = id(p.corps);
  const f = await appeler(fichierModele, "POST", `${ORG}/products/${produit}/value-streams`, "admin-a", { name: "Flux Synthetique Evenement" });
  assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
  const flux = id(f.corps);
  const a = await appeler(fichierModele, "PUT", `${ORG}/teams/${EQUIPES_VUES_SYNTHETIQUES[0]}`, "admin-a", { valueStreamId: flux });
  assert.equal(a.statut, 200, JSON.stringify(a.corps));
  organisationAmorcee = { produit, flux };
  return organisationAmorcee;
}
async function creerRelease(fichierModele: string | null, calendrier: typeof CALENDRIER = CALENDRIER): Promise<string> {
  const o = await organisationSynthetique(fichierModele);
  const r = await appeler(fichierModele, "POST", `${BASE}/releases`, "lead-a", { ...calendrier, name: "Release Synthetique Evenement", productId: o.produit, valueStreamIds: [o.flux] });
  assert.ok(r.statut === 200 || r.statut === 201, JSON.stringify(r.corps));
  const id = r.corps.id ?? r.corps.release?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the answer holds no release identifier");
  return String(id);
}

async function tables(motif: string): Promise<string[]> {
  const r = await sql().query("SELECT table_name FROM information_schema.tables WHERE table_schema = 'mothra' AND table_type = 'BASE TABLE' AND table_name LIKE $1 ORDER BY 1", [motif]);
  return r.rows.map((l: { table_name: string }) => l.table_name);
}
async function lignes(motif: string): Promise<number> {
  let total = 0;
  for (const t of await tables(motif)) total += Number((await sql().query(`SELECT count(*) AS n FROM mothra."${t}"`)).rows[0].n);
  return total;
}

test("migration 0053: the event dates and the copied models are `mothra` tables, insert-only for the storage role, with no person, address or key column", { skip: saut }, async () => {
  const evenements = await tables("%event%");
  const modeles = await tables("%model%");
  assert.ok(evenements.length >= 1, "a mothra table of the dated event dates (name holding event) is expected");
  assert.ok(modeles.length >= 1, "a mothra table of the model copied into a release (name holding model) is expected");
  for (const t of [...evenements, ...modeles]) {
    const droits = (await sql().query("SELECT has_table_privilege($1, $2, 'SELECT') AS s, has_table_privilege($1, $2, 'INSERT') AS i, has_table_privilege($1, $2, 'UPDATE') AS u, has_table_privilege($1, $2, 'DELETE') AS d, has_table_privilege($1, $2, 'TRUNCATE') AS t", [ROLE_STOCKAGE, `mothra.${t}`])).rows[0];
    assert.deepEqual(droits, { s: true, i: true, u: false, d: false, t: false }, `rights of the storage role on ${t}: SELECT and INSERT only`);
    const colonnes = await sql().query("SELECT column_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = $1", [t]);
    for (const c of colonnes.rows as Array<{ column_name: string }>) {
      assert.doesNotMatch(c.column_name, /key|jira|epic|title|titre|ticket|team|equipe|name|nom|mail|address|adresse|person|phone|user|account|login|author/i, `column ${t}.${c.column_name}`);
    }
  }
});

// Scenario "Date in a leave period": stored all the same, dated, insert-only.
test("Date in a leave period: the date is stored, the answer carries event_in_leave_period, and each write is a new dated row (the latest holds)", { skip: saut }, async () => {
  const fichier = ecrire(modele(28, [{ from: "2027-03-01", to: "2027-03-12" }]));
  const id = await creerRelease(fichier);
  const avant = await lignes("%event%");
  const un = await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-08" });
  assert.equal(un.statut, 200, JSON.stringify(un.corps));
  assert.equal(un.corps.dateEvenement, "2027-03-08");
  assert.ok((un.corps.avertissements as string[]).includes("event_in_leave_period"));
  const deux = await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-15" });
  assert.equal(deux.statut, 200);
  assert.deepEqual(deux.corps.avertissements, []);
  assert.equal((await lignes("%event%")) - avant, 2, "two writes, two rows: nothing is rewritten");
  const lu = await appeler(fichier, "GET", `${BASE}/releases/${id}/event-plan`, "lead-a");
  assert.equal(lu.statut, 200);
  assert.equal(lu.corps.dateEvenement, "2027-03-15", "the latest recorded date holds");
});

test("a date on a holiday of the organiser's calendar is stored with event_on_holiday, never refused", { skip: saut }, async () => {
  const fichier = ecrire(modele(28));
  const id = await creerRelease(fichier);
  assert.ok(depot !== null);
  const feries = ecrire({ calendars: { "cal-a": ["2027-03-08"] } });
  const app = construireServeur({
    contrat, acces: new AccesFictif([]), reglageSeuil: null, journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    bigRoom: { depot, fichierModele: fichier, fichierFeries: feries },
  } as unknown as Parameters<typeof construireServeur>[0]).app;
  try {
    const r = await app.inject({ method: "PUT", url: `${BASE}/releases/${id}/event-date`, headers: { "x-mothra-user": "lead-a" }, payload: { date: "2027-03-08" } });
    assert.equal(r.statusCode, 200);
    assert.deepEqual(r.json().avertissements, ["event_on_holiday"]);
  } finally {
    await app.close();
  }
});

test("Without the role: 403 ROLE_REQUIRED and nothing is stored, whatever the release", { skip: saut }, async () => {
  const fichier = ecrire(modele(28));
  const id = await creerRelease(fichier);
  const avant = [await lignes("%event%"), await lignes("%model%")];
  // The accounts of the dataset without the role agile_lead (the dataset holds no manager account): authors, reviewer, administrator, guest.
  for (const utilisateur of ["author-synth", "reviewer-synth", "admin-a", "guest-a"]) {
    const r = await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, utilisateur, { date: "2027-03-08" });
    assert.equal(r.statut, 403, utilisateur);
    assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" });
  }
  assert.deepEqual([await lignes("%event%"), await lignes("%model%")], avant);
});

test("an unknown release answers 422 RELEASE_UNKNOWN on the write and on the read, and nothing is stored", { skip: saut }, async () => {
  const fichier = ecrire(modele(28));
  const avant = [await lignes("%event%"), await lignes("%model%")];
  for (const [methode, url, corps] of [["PUT", `${BASE}/releases/999999/event-date`, { date: "2027-03-08" }], ["GET", `${BASE}/releases/999999/event-plan`, undefined]] as const) {
    const r = await appeler(fichier, methode, url, "lead-a", corps);
    assert.equal(r.statut, 422, `${methode} ${url}`);
    assert.deepEqual(r.corps, { error: "RELEASE_UNKNOWN" });
  }
  assert.deepEqual([await lignes("%event%"), await lignes("%model%")], avant);
});

// Requirement "A release keeps the big room model copied at its creation", scenario "Model changed after creation".
test("Model changed after creation: the milestones of the release keep the offset copied at its creation", { skip: saut }, async () => {
  const avantModele = await lignes("%model%");
  const ancien = ecrire(modele(28));
  const id = await creerRelease(ancien);
  assert.equal((await lignes("%model%")) - avantModele, 1, "the model in force is copied into the release at its creation");
  const ecrit = await appeler(ancien, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-08" });
  assert.equal(ecrit.statut, 200, JSON.stringify(ecrit.corps));
  assert.equal((await lignes("%model%")) - avantModele, 1, "the event-date write copies nothing again");
  const nouveau = ecrire(modele(7));
  const lu = await appeler(nouveau, "GET", `${BASE}/releases/${id}/event-plan`, "lead-a");
  assert.equal(lu.statut, 200, JSON.stringify(lu.corps));
  assert.equal(lu.corps.jalons[0].date, "2027-02-08", "D-28 of the copied model, not D-7 of the file in force now");
  assert.equal((await lignes("%model%")) - avantModele, 1, "the copy is never rewritten");
  // A release created now takes the new model.
  const id2 = await creerRelease(nouveau);
  await appeler(nouveau, "PUT", `${BASE}/releases/${id2}/event-date`, "lead-a", { date: "2027-03-08" });
  const lu2 = await appeler(nouveau, "GET", `${BASE}/releases/${id2}/event-plan`, "lead-a");
  assert.equal(lu2.corps.jalons[0].date, "2027-03-01", "a release created after the change takes the new offset");
});

// Scenario "Release created without a model".
test("Release created without a model: the creation stays possible, the reads answer 409 BIG_ROOM_RELEASE_WITHOUT_MODEL, the first event-date write copies the model once", { skip: saut }, async () => {
  const avantModele = await lignes("%model%");
  const id = await creerRelease(null);
  assert.equal((await lignes("%model%")) - avantModele, 0, "no model in force: nothing copied");
  const fichier = ecrire(modele(28));
  const lecture = await appeler(fichier, "GET", `${BASE}/releases/${id}/event-plan`, "lead-a");
  assert.equal(lecture.statut, 409);
  assert.deepEqual(lecture.corps, { error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
  const ecriture = await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-08" });
  assert.equal(ecriture.statut, 200, JSON.stringify(ecriture.corps));
  assert.equal((await lignes("%model%")) - avantModele, 1, "copied once, at the first event-date write");
  const autre = ecrire(modele(7));
  const encore = await appeler(autre, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-15" });
  assert.equal(encore.statut, 200);
  assert.equal((await lignes("%model%")) - avantModele, 1, "not rewritten later");
  const lu = await appeler(autre, "GET", `${BASE}/releases/${id}/event-plan`, "lead-a");
  assert.equal(lu.statut, 200);
  assert.equal(lu.corps.jalons[0].date, "2027-02-15", "D-28 of the first model copied (event 15 March), not D-7");
});

test("while the model file is invalid, the write of an event date answers 500 BIG_ROOM_MODEL_INVALID and the 409 is not given (the 500 is for the file only)", { skip: saut }, async () => {
  const id = await creerRelease(null);
  const r = await appeler(null, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-08" });
  assert.equal(r.statut, 500);
  assert.deepEqual(r.corps, { error: "BIG_ROOM_MODEL_INVALID" });
});

// The annual calendar and the masking rule: no flow datum, so nothing to mask; the answers hold no team, epic, key, count or person.
test("the annual calendar lists the releases of the year with their event dates and milestones, in a closed answer with no team, epic, key, count or person", { skip: saut }, async () => {
  // A year of its own: the releases of 2027 made by the other tests without a copied model (spec: one of them refuses the whole year with 409) are out of this year.
  const fichier = ecrire(modele(28));
  const id = await creerRelease(fichier, { debut: "2029-01-01", fin: "2029-01-26", iterations: [{ debut: "2029-01-01", fin: "2029-01-12" }, { debut: "2029-01-15", fin: "2029-01-26" }] });
  await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2029-03-08" });
  const r = await appeler(fichier, "GET", `${BASE}/annual-calendar?year=2029`, "lead-a");
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  const cycles = r.corps.cycles as Array<Record<string, any>>;
  assert.ok(Array.isArray(cycles) && cycles.some((c) => String(c.id) === id && c.dateEvenement === "2029-03-08"), "the release and its event date are in the year");
  const cles = (o: unknown): string[] => (o !== null && typeof o === "object" ? Object.entries(o as object).flatMap(([k, v]) => [k, ...cles(v)]) : []);
  for (const k of cles(r.corps)) assert.doesNotMatch(k, /team|equipe|epic|ticket|jira|person|user|account|count|total|share|ratio|load|capacity/i, `key ${k}`);
  assert.ok(!/lead-a|@/.test(JSON.stringify(r.corps)), "no account identifier, no address in the answer");
});

test("what the new tables hold: no account identifier, no address, no sentinel, nothing of a person", { skip: saut }, async () => {
  const fichier = ecrire(modele(28));
  const id = await creerRelease(fichier);
  await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: "2027-03-08" });
  const toutes = [...(await tables("%event%")), ...(await tables("%model%"))];
  assert.ok(toutes.length >= 2);
  for (const t of toutes) {
    for (const l of (await sql().query(`SELECT to_jsonb(x)::text AS j FROM mothra."${t}" x`)).rows as Array<{ j: string }>) {
      assert.ok(!/lead-a|lead-b|@|Zorglub/.test(l.j), `${t} holds an identifier or an address: ${l.j.slice(0, 80)}`);
    }
  }
});
