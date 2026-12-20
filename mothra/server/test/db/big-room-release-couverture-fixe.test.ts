// Change mothra-bigroom-release-product-fixed (reserve#358), requirement "The coverage of a release is fixed once set": the persistence of the five scenarios,
// written first by the tester agent, without reading the code. Level B: only a real database holds what a release keeps (insert-only rows) and proves that a
// refused edit stores nothing. Throwaway database only, skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a
// session. Synthetic data only (invented names, invented dates, synthetic users: admin-a administrator, lead-a agile_lead).
// Scenarios: Edit without the coverage, Edit repeating the coverage, Other product refused, Other value streams refused, Release to be completed unchanged.
// Assumptions of the tester, as big-room-organisation.test.ts (to confirm, never to weaken): the routes and bodies of that test; the teams seen in the import
// are the synthetic seed below and are attached to value streams VS1 and VS2 of P1 by the routes of the administrator; the rows of the module are the
// `mothra` tables `big_room_*` and those of the organisation; a release answer carries `id`, `productId`, `valueStreamIds`, `teams`, `debut`, `fin`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { verifierServeurJetable } from "../garde-base-jetable.ts";
import { motifsNoms } from "../organisation-aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
let admin: pg.Client | null = null;

const ORG = "/api/organisation";
const RELEASES = "/api/big-room/releases";
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-s1", "equipe-s2", "equipe-s3"];
const CAL = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
const NOUVEAU = { debut: "2027-02-01", fin: "2027-02-26", iterations: [{ debut: "2027-02-01", fin: "2027-02-12" }, { debut: "2027-02-15", fin: "2027-02-26" }] };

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
function serveur() {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: false,
    administrateur: "admin-a",
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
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
const ok = (statut: number) => statut === 200 || statut === 201;
const identifiant = (corps: Record<string, unknown>): string => {
  const id = corps.id ?? (corps.release as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the answer holds no identifier: " + JSON.stringify(corps));
  return String(id);
};
async function tables(motif: string): Promise<string[]> {
  const r = await sql().query("SELECT table_name FROM information_schema.tables WHERE table_schema = 'mothra' AND table_type = 'BASE TABLE' AND table_name LIKE $1 ORDER BY 1", [motif]);
  return r.rows.map((l: { table_name: string }) => l.table_name);
}
async function lignesEnJson(): Promise<string[]> {
  const sortie: string[] = [];
  for (const t of await tables("big\\_room\\_%")) {
    for (const l of (await sql().query(`SELECT to_jsonb(x)::text AS j FROM mothra."${t}" x`)).rows) sortie.push(`${t} ${l.j as string}`);
  }
  return sortie;
}

type Servie = { id: string; name?: unknown; productId?: unknown; valueStreamIds?: unknown; teams?: unknown; debut?: unknown; fin?: unknown };
async function lire(id: string): Promise<Servie> {
  const lu = await appeler("GET", RELEASES, "lead-a");
  assert.equal(lu.statut, 200, JSON.stringify(lu.corps));
  const trouvee = (lu.corps.releases as Servie[]).find((r) => String(r.id) === id);
  assert.ok(trouvee !== undefined, "release " + id + " not listed");
  return trouvee;
}
const trie = (x: unknown): string[] => [...(x as string[])].sort();

// Product P1 with two value streams VS1 and VS2, the synthetic teams attached to them; product P2 with VS3. Returns the identifiers.
let compteur = 0;
async function monterCouverture() {
  compteur += 1;
  const creer = async (url: string, nom: string) => {
    const r = await appeler("POST", url, "admin-a", { name: nom });
    assert.ok(ok(r.statut), JSON.stringify(r.corps));
    return identifiant(r.corps);
  };
  const p1 = await creer(ORG + "/products", `P1 synthetique ${compteur}`);
  const vs1 = await creer(`${ORG}/products/${p1}/value-streams`, `VS1 synthetique ${compteur}`);
  const vs2 = await creer(`${ORG}/products/${p1}/value-streams`, `VS2 synthetique ${compteur}`);
  const p2 = await creer(ORG + "/products", `P2 synthetique ${compteur}`);
  const vs3 = await creer(`${ORG}/products/${p2}/value-streams`, `VS3 synthetique ${compteur}`);
  const vues = await appeler("GET", ORG, "admin-a");
  const equipes = (vues.corps.teams as Array<{ id: string }>).map((t) => t.id);
  assert.ok(equipes.length >= 2, "the synthetic dataset holds fewer than two teams seen in the import");
  assert.equal((await appeler("PUT", `${ORG}/teams/${equipes[0]}`, "admin-a", { valueStreamId: vs1 })).statut, 200);
  assert.equal((await appeler("PUT", `${ORG}/teams/${equipes[1]}`, "admin-a", { valueStreamId: vs2 })).statut, 200);
  const cree = await appeler("POST", RELEASES, "lead-a", { ...CAL, name: `Release couverte ${compteur}`, productId: p1, valueStreamIds: [vs1, vs2] });
  assert.ok(ok(cree.statut), JSON.stringify(cree.corps));
  const release = identifiant(cree.corps);
  const initiale = await lire(release);
  assert.deepEqual(trie(initiale.valueStreamIds), [vs1, vs2].sort(), "the release does not cover the two value streams");
  return { p1, p2, vs1, vs2, vs3, release, equipes: trie(initiale.teams), nom: `Release couverte ${compteur}` };
}

test("Scenario \"Edit without the coverage\": the dates change (200), the product, the two value streams and the teams are kept, a dated row is added and none removed", { skip: saut }, async () => {
  const c = await monterCouverture();
  const avant = await lignesEnJson();
  const r = await appeler("PUT", `${RELEASES}/${c.release}`, "lead-a", { ...NOUVEAU, name: c.nom });
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  const lue = await lire(c.release);
  assert.equal(lue.debut, NOUVEAU.debut);
  assert.equal(lue.fin, NOUVEAU.fin);
  assert.equal(String(lue.productId), c.p1);
  assert.deepEqual(trie(lue.valueStreamIds), [c.vs1, c.vs2].sort());
  assert.deepEqual(trie(lue.teams), c.equipes);
  const apres = await lignesEnJson();
  assert.ok(apres.length > avant.length, "the edit stored nothing new");
  for (const ligne of avant) assert.ok(apres.includes(ligne), "a row was rewritten or removed: " + ligne);
});

test("Scenario \"Edit repeating the coverage\": productId P1 and valueStreamIds VS2 then VS1 are 200, the coverage and the teams unchanged", { skip: saut }, async () => {
  const c = await monterCouverture();
  const r = await appeler("PUT", `${RELEASES}/${c.release}`, "lead-a", { ...NOUVEAU, name: c.nom, productId: c.p1, valueStreamIds: [c.vs2, c.vs1] });
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  const lue = await lire(c.release);
  assert.equal(String(lue.productId), c.p1);
  assert.deepEqual(trie(lue.valueStreamIds), [c.vs1, c.vs2].sort());
  assert.deepEqual(trie(lue.teams), c.equipes);
  assert.equal(lue.debut, NOUVEAU.debut);
});

test("a team attached to a covered value stream after the creation, then an edit without the coverage: the teams of the release stay those kept at creation", { skip: saut }, async () => {
  const c = await monterCouverture();
  const vues = await appeler("GET", ORG, "admin-a");
  const autre = (vues.corps.teams as Array<{ id: string }>).map((t) => t.id).find((id) => !c.equipes.includes(id));
  if (autre !== undefined) assert.equal((await appeler("PUT", `${ORG}/teams/${autre}`, "admin-a", { valueStreamId: c.vs1 })).statut, 200);
  const r = await appeler("PUT", `${RELEASES}/${c.release}`, "lead-a", { ...NOUVEAU, name: c.nom });
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  assert.deepEqual(trie((await lire(c.release)).teams), c.equipes);
});

test("Scenarios \"Other product refused\" and \"Other value streams refused\": 422 RELEASE_COVERAGE_FIXED, no row stored, the release read again unchanged", { skip: saut }, async () => {
  const c = await monterCouverture();
  const avant = await lignesEnJson();
  const lueAvant = await lire(c.release);
  const refus: Array<Record<string, unknown>> = [
    { productId: c.p2 },
    { productId: c.p2, valueStreamIds: [c.vs3] },
    { productId: c.p1, valueStreamIds: [c.vs1] },
    { productId: c.p1, valueStreamIds: [c.vs1, c.vs2, c.vs3] },
  ];
  for (const extra of refus) {
    const r = await appeler("PUT", `${RELEASES}/${c.release}`, "lead-a", { ...NOUVEAU, name: c.nom, ...extra });
    assert.equal(r.statut, 422, JSON.stringify(extra) + " " + JSON.stringify(r.corps));
    assert.deepEqual(r.corps, { error: "RELEASE_COVERAGE_FIXED" });
    assert.deepEqual(await lignesEnJson(), avant, "a refused edit stored something");
    assert.deepEqual(await lire(c.release), lueAvant);
  }
});

// A release of need 1a: as in big-room-organisation.test.ts, a row of the release table written as the owner, with its dates and no name and no product.
async function releaseDuBesoin1a(): Promise<string> {
  const t = "big_room_releases";
  const cols = (await sql().query("SELECT column_name, data_type, is_nullable, column_default, is_identity, is_generated FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = $1 ORDER BY ordinal_position", [t])).rows as Array<{ column_name: string; data_type: string; is_nullable: string; column_default: string | null; is_identity: string; is_generated: string }>;
  assert.ok(cols.some((x) => x.column_name === "id"), "no table mothra.big_room_releases with an id column");
  const valeur: Record<string, unknown> = {};
  for (const x of cols) {
    if (x.is_identity === "YES" || x.is_generated === "ALWAYS") continue;
    if (x.is_nullable === "YES" || x.column_default !== null) continue;
    valeur[x.column_name] = /date|timestamp/.test(x.data_type) ? "2027-01-04" : /int|numeric|real|double/.test(x.data_type) ? 1 : x.data_type === "boolean" ? false : (x.column_name === "created_by" || x.column_name === "recorded_by") ? "agile_lead" : "synthetique";
  }
  const noms = Object.keys(valeur);
  const r = noms.length === 0
    ? await sql().query(`INSERT INTO mothra."${t}" DEFAULT VALUES RETURNING id`)
    : await sql().query(`INSERT INTO mothra."${t}" (${noms.map((n) => `"${n}"`).join(", ")}) VALUES (${noms.map((_, k) => `$${k + 1}`).join(", ")}) RETURNING id`, noms.map((n) => valeur[n]));
  const id = String(r.rows[0].id);
  const dates = await sql().query("INSERT INTO mothra.big_room_release_dates (release_id, starts_on, ends_on, recorded_by) VALUES ($1, $2, $3, 'agile_lead') RETURNING id", [id, CAL.debut, CAL.fin]);
  for (const [k, it] of CAL.iterations.entries()) {
    await sql().query("INSERT INTO mothra.big_room_iteration_dates (release_dates_id, iteration_no, starts_on, ends_on) VALUES ($1, $2, $3, $4)", [dates.rows[0].id, k + 1, it.debut, it.fin]);
  }
  return id;
}

test("Scenario \"Release to be completed unchanged\": a release without a product edited with no productId is 400 INVALID_REQUEST, nothing stored; with a productId it is completed (200)", { skip: saut }, async () => {
  const c = await monterCouverture();
  const id = await releaseDuBesoin1a();
  const avant = await lignesEnJson();
  const sans = await appeler("PUT", `${RELEASES}/${id}`, "lead-a", { ...NOUVEAU, name: "Release a completer" });
  assert.equal(sans.statut, 400, JSON.stringify(sans.corps));
  assert.deepEqual(sans.corps, { error: "INVALID_REQUEST" });
  assert.deepEqual(await lignesEnJson(), avant, "a refused write stored something");
  const complete = await appeler("PUT", `${RELEASES}/${id}`, "lead-a", { ...NOUVEAU, name: "Release a completer", productId: c.p1 });
  assert.equal(complete.statut, 200, JSON.stringify(complete.corps));
  assert.equal(String((await lire(id)).productId), c.p1);
});
