// Task 3.29 of mothra-bigroom-release-calendar, rows B1 and B2 of the table "Tests" of the design (tasks 3.14, 3.17, 3.18; requirements "A release covers one
// product...", "A release has a display name", "A release created before need 1b is shown as to be completed", "The free names are stored in the database only";
// BR45, BR46, BR50; "To confirm after ADR 0007 is amended", tested as written): written first by the tester agent, without reading the code. Level B: only a real
// database holds rights, constraints, insert-only rows and a fault raised by the database. Throwaway database only, skipped, never failed, without DBTEST_PORT
// (guard of stockage.test.ts); written for the run of `gestes.sh dbtest`, never run by a session. Synthetic accounts of the dataset: admin-a is the designated
// administrator (MOTHRA_ADMIN_USER of the throwaway server, role admin), lead-a holds agile_lead; synthetic names only.
// Scenarios: Value stream changed later, Name changed, Release of need 1a listed, Write without the missing fields, Release completed, Refused write,
// and the rights of the storage role. Assumptions of the tester not settled by the spec, pinned here so that a single place is corrected if the code names things
// otherwise (to confirm, never to weaken the checks): the tables of the organisation are `mothra` tables whose name holds "product" or "value_stream", the
// attachment of a team a `mothra` table whose name holds "team" and that is not a big_room_ table; the release tables are `mothra.big_room_*`, the release
// itself the table `big_room_releases` with an `id` column; the storage role `pmzilla_mothra` is the one of the module; the routes and bodies are those of
// organisation-aide.ts and big-room-release-nom.test.ts; the synthetic dataset holds at least two teams in the scope of lead-a, listed by GET /api/organisation.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { verifierServeurJetable } from "../garde-base-jetable.ts";
import { motifsNoms } from "../organisation-aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
let admin: pg.Client | null = null;

const ROLE_STOCKAGE = "pmzilla_mothra";
const ORG = "/api/organisation";
const RELEASES = "/api/big-room/releases";
// The teams seen in the import (decision of the coordinator on 14/12, "equipes vues"): the storage reads no view and names no flow object (invariant 1), so the setup of this test
// hands it a synthetic seed standing for the views read at the start, opaque identifiers only, and no other source. The server of the real start gives the same function.
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-s1", "equipe-s2", "equipe-s3"];
const NOM_SYNTHETIQUE = "Release Synthetique Zeta";
const CAL = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };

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

function serveur(journal: unknown = false) {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal,
    administrateur: "admin-a",
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-12-14" },
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}

async function appeler(methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown, journal: unknown = false) {
  const app = serveur(journal);
  try {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
    return { statut: r.statusCode, corps: r.json() as Record<string, unknown> };
  } finally {
    await app.close();
  }
}

async function tables(motif: string): Promise<string[]> {
  const r = await sql().query("SELECT table_name FROM information_schema.tables WHERE table_schema = 'mothra' AND table_type = 'BASE TABLE' AND table_name LIKE $1 ORDER BY 1", [motif]);
  return r.rows.map((l: { table_name: string }) => l.table_name);
}
async function tablesDeLOrganisation(): Promise<string[]> {
  const toutes = [...(await tables("%product%")), ...(await tables("%value\\_stream%")), ...(await tables("%team%"))];
  return [...new Set(toutes)].filter((t) => !t.startsWith("big_room_") || /product|value_stream/.test(t));
}
async function lignesEnJson(): Promise<string[]> {
  const sortie: string[] = [];
  for (const t of new Set([...(await tables("big\\_room\\_%")), ...(await tablesDeLOrganisation())])) {
    for (const l of (await sql().query(`SELECT to_jsonb(x)::text AS j FROM mothra."${t}" x`)).rows) sortie.push(`${t} ${l.j as string}`);
  }
  return sortie;
}
const identifiant = (corps: Record<string, unknown>): string => {
  const id = corps.id ?? (corps.release as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the answer holds no identifier: " + JSON.stringify(corps));
  return String(id);
};
const ok = (statut: number) => statut === 200 || statut === 201;

// A product, one value stream and the teams seen in the import, attached to it, by the routes of the administrator.
async function monterOrganisation(nomProduit: string, nomFlux: string, rattacher: number): Promise<{ produit: string; flux: string; equipes: string[] }> {
  const p = await appeler("POST", ORG + "/products", "admin-a", { name: nomProduit });
  assert.ok(ok(p.statut), JSON.stringify(p.corps));
  const produit = identifiant(p.corps);
  const f = await appeler("POST", `${ORG}/products/${produit}/value-streams`, "admin-a", { name: nomFlux });
  assert.ok(ok(f.statut), JSON.stringify(f.corps));
  const flux = identifiant(f.corps);
  const vues = await appeler("GET", ORG, "admin-a");
  const equipes = (vues.corps.teams as Array<{ id: string }>).map((t) => t.id);
  assert.ok(equipes.length >= 2, "the synthetic dataset holds fewer than two teams seen in the import");
  for (const e of equipes.slice(0, rattacher)) {
    const r = await appeler("PUT", `${ORG}/teams/${e}`, "admin-a", { valueStreamId: flux });
    assert.equal(r.statut, 200, JSON.stringify(r.corps));
  }
  return { produit, flux, equipes };
}

type LibererRelease = { id: string; name?: unknown; productId?: unknown; teams?: unknown; valueStreamIds?: unknown };
async function lireRelease(id: string): Promise<LibererRelease> {
  const lu = await appeler("GET", RELEASES, "lead-a");
  assert.equal(lu.statut, 200, JSON.stringify(lu.corps));
  const trouvee = (lu.corps.releases as LibererRelease[]).find((r) => String(r.id) === id);
  assert.ok(trouvee !== undefined, "release " + id + " not listed");
  return trouvee;
}

test("the tables of the organisation exist in the mothra schema, hold no key column, and the storage role deletes and truncates nothing", { skip: saut }, async () => {
  const org = await tablesDeLOrganisation();
  assert.ok(org.some((t) => /product/.test(t)), "no mothra table for the products");
  assert.ok(org.some((t) => /value_stream/.test(t)), "no mothra table for the value streams");
  assert.ok(org.some((t) => /team/.test(t)), "no mothra table for the attachment of a team");
  const noms = [...new Set([...org, ...(await tables("big\\_room\\_%"))])];
  const colonnes = await sql().query("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = ANY($1)", [noms]);
  for (const c of colonnes.rows as Array<{ table_name: string; column_name: string }>) {
    assert.doesNotMatch(c.column_name, /key|jira|epic|title|titre|ticket/i, `colonne de clé : ${c.table_name}.${c.column_name}`);
  }
  for (const t of noms) {
    const d = (await sql().query("SELECT has_table_privilege($1, $2, 'DELETE') AS d, has_table_privilege($1, $2, 'TRUNCATE') AS t", [ROLE_STOCKAGE, `mothra.${t}`])).rows[0];
    assert.equal(d.d, false, `DELETE sur ${t}`);
    assert.equal(d.t, false, `TRUNCATE sur ${t}`);
  }
});

test("what a release keeps at creation (its display name, its dates, its value streams and its teams) is insert-only: the storage role may INSERT, never UPDATE", { skip: saut }, async () => {
  const gardees = (await tables("big\\_room\\_%")).filter((t) => /name|value_stream|team|product/.test(t) && !/^big_room_(setting|iteration)/.test(t));
  assert.ok(gardees.length >= 1, "no big_room_* table keeps the name, the value streams or the teams of a release");
  for (const t of gardees) {
    const d = (await sql().query("SELECT has_table_privilege($1, $2, 'INSERT') AS i, has_table_privilege($1, $2, 'UPDATE') AS u", [ROLE_STOCKAGE, `mothra.${t}`])).rows[0];
    assert.equal(d.i, true, `INSERT sur ${t}`);
    assert.equal(d.u, false, `UPDATE sur ${t}`);
  }
});

test("a team is attached to one value stream at most: attaching it twice leaves one row for that team", { skip: saut }, async () => {
  const o = await monterOrganisation("P-un", "VS-un", 1);
  const f2 = await appeler("POST", `${ORG}/products/${o.produit}/value-streams`, "admin-a", { name: "VS-deux" });
  assert.ok(ok(f2.statut));
  const equipe = o.equipes[0];
  assert.equal((await appeler("PUT", `${ORG}/teams/${equipe}`, "admin-a", { valueStreamId: identifiant(f2.corps) })).statut, 200);
  const lignes = (await lignesEnJson()).filter((l) => l.startsWith("") && /team/.test(l.split(" ")[0] ?? "") && !l.startsWith("big_room_") && l.includes(`"${equipe}"`));
  // mothra-bigroom-team-labels (R-1114): mothra.team_numbers holds the lasting number of the team, not an attachment; it is counted apart, one row too.
  const numeros = lignes.filter((l) => l.startsWith("team_numbers "));
  const attachements = lignes.filter((l) => !l.startsWith("team_numbers "));
  assert.equal(attachements.length, 1, "the team holds more than one attachment row: " + attachements.join(" | "));
  assert.equal(numeros.length, 1, "the team does not hold exactly one number: " + numeros.join(" | "));
});

test("Scenario \"Value stream changed later\": a team attached to a covered value stream after the creation of the release leaves the teams of the release unchanged", { skip: saut }, async () => {
  const o = await monterOrganisation("P-deux", "VS-trois", 1);
  const cree = await appeler("POST", RELEASES, "lead-a", { ...CAL, name: NOM_SYNTHETIQUE, productId: o.produit, valueStreamIds: [o.flux] });
  assert.ok(ok(cree.statut), JSON.stringify(cree.corps));
  const id = identifiant(cree.corps);
  const avant = (await lireRelease(id)).teams;
  assert.deepEqual(avant, [o.equipes[0]], "the release holds the team attached at its creation, within the scope");
  assert.equal((await appeler("PUT", `${ORG}/teams/${o.equipes[1]}`, "admin-a", { valueStreamId: o.flux })).statut, 200);
  assert.deepEqual((await lireRelease(id)).teams, avant, "the teams of the release changed with the value stream");
});

test("a release created without a product value stream choice covers every active value stream of the product, kept with the release", { skip: saut }, async () => {
  const o = await monterOrganisation("P-trois", "VS-quatre", 2);
  const cree = await appeler("POST", RELEASES, "lead-a", { ...CAL, name: "Release Defaut", productId: o.produit });
  assert.ok(ok(cree.statut), JSON.stringify(cree.corps));
  const lue = await lireRelease(identifiant(cree.corps));
  assert.deepEqual(lue.valueStreamIds, [o.flux]);
});

test("Scenario \"Name changed\": the release is served with the new name and the change adds a dated row, removing nothing", { skip: saut }, async () => {
  const o = await monterOrganisation("P-quatre", "VS-cinq", 1);
  const cree = await appeler("POST", RELEASES, "lead-a", { ...CAL, name: "Nom un", productId: o.produit });
  const id = identifiant(cree.corps);
  const avant = await lignesEnJson();
  const r = await appeler("PUT", `${RELEASES}/${id}`, "lead-a", { ...CAL, name: "Nom deux", productId: o.produit });
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  assert.equal((await lireRelease(id)).name, "Nom deux");
  const apres = await lignesEnJson();
  assert.ok(apres.length > avant.length, "the change stored nothing new");
  for (const ligne of avant) assert.ok(apres.includes(ligne), "a row was rewritten or removed: " + ligne);
  assert.ok(apres.some((l) => l.includes("Nom un")), "the earlier name is gone");
  const nouvelles = apres.filter((l) => !avant.includes(l) && l.includes("Nom deux"));
  assert.ok(nouvelles.some((l) => /20\d\d-\d\d-\d\d/.test(l)), "the change is stored without a date: " + nouvelles.join(" | "));
});

// A release of need 1a: a row of the release table written as the owner of the database, with no display name and no product.
async function releaseDuBesoin1a(): Promise<string> {
  const t = "big_room_releases";
  const cols = (await sql().query("SELECT column_name, data_type, is_nullable, column_default, is_identity, is_generated FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = $1 ORDER BY ordinal_position", [t])).rows as Array<{ column_name: string; data_type: string; is_nullable: string; column_default: string | null; is_identity: string; is_generated: string }>;
  assert.ok(cols.some((c) => c.column_name === "id"), "no table mothra.big_room_releases with an id column");
  const valeur: Record<string, unknown> = {};
  for (const c of cols) {
    if (c.is_identity === "YES" || c.is_generated === "ALWAYS") continue; // GENERATED ALWAYS columns are never inserted (error 428C9)
    if (c.is_nullable === "YES" || c.column_default !== null) continue;
    valeur[c.column_name] = /date|timestamp/.test(c.data_type) ? "2027-01-04" : /int|numeric|real|double/.test(c.data_type) ? 1 : c.data_type === "boolean" ? false : (c.column_name === "created_by" || c.column_name === "recorded_by") ? "agile_lead" : "synthetique"; // CHECK (... IN ('agile_lead')) of migration 0051
  }
  const noms = Object.keys(valeur);
  const r = noms.length === 0
    ? await sql().query(`INSERT INTO mothra."${t}" DEFAULT VALUES RETURNING id`)
    : await sql().query(`INSERT INTO mothra."${t}" (${noms.map((n) => `"${n}"`).join(", ")}) VALUES (${noms.map((_, k) => `$${k + 1}`).join(", ")}) RETURNING id`, noms.map((n) => valeur[n]));
  const id = String(r.rows[0].id);
  // A release of need 1a always holds its dates (the product records them at creation, SQL_RELEASES joins on them): without that row it is never listed.
  const dates = await sql().query("INSERT INTO mothra.big_room_release_dates (release_id, starts_on, ends_on, recorded_by) VALUES ($1, $2, $3, 'agile_lead') RETURNING id", [id, CAL.debut, CAL.fin]);
  for (const [k, it] of CAL.iterations.entries()) {
    await sql().query("INSERT INTO mothra.big_room_iteration_dates (release_dates_id, iteration_no, starts_on, ends_on) VALUES ($1, $2, $3, $4)", [dates.rows[0].id, k + 1, it.debut, it.fin]);
  }
  return id;
}

test("Scenarios \"Release of need 1a listed\", \"Write without the missing fields\" and \"Release completed\": a release with no name and no product is listed with none, refuses a write without both, and takes its teams from P1 once completed", { skip: saut }, async () => {
  const id = await releaseDuBesoin1a();
  const lue = await lireRelease(id);
  assert.ok(lue.name === null || lue.name === undefined, "a name was deduced for the release to be completed");
  assert.ok(lue.productId === null || lue.productId === undefined, "a product was deduced for the release to be completed");
  const avant = await lignesEnJson();
  const sans = await appeler("PUT", `${RELEASES}/${id}`, "lead-a", CAL);
  assert.equal(sans.statut, 400);
  assert.deepEqual(sans.corps, { error: "INVALID_REQUEST" });
  assert.deepEqual(await lignesEnJson(), avant, "a refused write stored something");
  const o = await monterOrganisation("P1", "VS1", 1);
  const complete = await appeler("PUT", `${RELEASES}/${id}`, "lead-a", { ...CAL, name: "Release Completee", productId: o.produit });
  assert.equal(complete.statut, 200, JSON.stringify(complete.corps));
  const apres = await lireRelease(id);
  assert.equal(apres.name, "Release Completee");
  assert.equal(apres.productId === undefined ? undefined : String(apres.productId), o.produit);
  assert.deepEqual(apres.teams, [o.equipes[0]], "the teams are deduced from the product within the scope and kept");
});

test("Scenario \"Refused write\": a write of a named release that fails in the database logs the code of the fault only, never the name", { skip: saut }, async () => {
  const o = await monterOrganisation("P-cinq", "VS-six", 1);
  const tableDuNom = (await sql().query(
    "SELECT table_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name LIKE 'big\\_room\\_%' AND column_name ~ '(^|_)name$' ORDER BY table_name LIMIT 1",
  )).rows[0]?.table_name as string | undefined;
  assert.ok(tableDuNom !== undefined, "no big_room_* table holds a column of the display name (name)");
  await sql().query(`REVOKE INSERT ON mothra."${tableDuNom}" FROM ${ROLE_STOCKAGE}`);
  try {
    const journal = journalCapture();
    const r = await appeler("POST", RELEASES, "lead-a", { ...CAL, name: NOM_SYNTHETIQUE, productId: o.produit }, { level: "info", stream: journal.stream });
    assert.ok(r.statut >= 500, `the write was not refused by the database: ${r.statut}`);
    assert.ok(!JSON.stringify(r.corps).includes(NOM_SYNTHETIQUE), "the name is in the answer");
    const texte = journal.texte();
    assert.ok(!texte.includes(NOM_SYNTHETIQUE), "the name is in the log");
    assert.match(texte, /42501/, "the log holds no code of the fault");
  } finally {
    await sql().query(`GRANT INSERT ON mothra."${tableDuNom}" TO ${ROLE_STOCKAGE}`);
  }
});
