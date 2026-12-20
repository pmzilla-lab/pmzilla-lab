// Task 3.1 of mothra-bigroom-release-calendar (tasks 3.2, 3.5, 3.6; requirements "A release of the big room planning has its own calendar of
// iterations", "The size scale and the load threshold are organisation settings written by the administrator only", "A release keeps the settings copied at
// its creation"; BR2, BR4, BR48): written first by the tester agent, without reading the code. Level B: only a real database holds rights, constraints and
// insert-only histories. Throwaway database only, skipped, never failed, without DBTEST_PORT (guard of stockage.test.ts); written for the run of
// `gestes.sh dbtest`, never run by a session. Synthetic users of the dataset (lead-a holds agile_lead), invented dates, invented figures.
// Scenarios: Count deduced, Cycle referential untouched, No setting stored, Later change, and the rights of the storage role.
// Assumptions of the tester not settled by the spec, pinned here so that a single place is corrected if the code names things otherwise (to confirm,
// never to weaken the checks): the tables of the module are `mothra.big_room_*`, the table of the settings of the organisation is a `mothra` table whose
// name holds "setting", its numeric columns are the sizes and the load threshold, the columns that copy them into a release hold "size", "scale" or
// "threshold" in their name; the server option is `bigRoom: { depot }`, the depot being the storage access of the module (`creerAccesStockage`).
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";
import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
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
const BASE_URL = "/api/big-room/releases";
const SENTINELLE = 4242;
// The teams seen in the import, synthetic opaque identifiers (as big-room-organisation.test.ts): the storage reads no view, the setup hands it this seed.
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-s1", "equipe-s2", "equipe-s3"];
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);

before(async () => {
  if (saut === false) {
    const env = lireEnvironnement();
    base = await creerBaseJetable(env);
    depot = creerAccesStockage(base.configuration(), async () => [...EQUIPES_VUES_SYNTHETIQUES]);
    const { hote, port, motDePasseSuper } = verifierServeurJetable(env);
    admin = new pg.Client({ host: hote, port, user: "postgres", password: motDePasseSuper, database: base.nom });
    await admin.connect();
    await amorcerProduit();
  }
});

after(async () => {
  await admin?.end().catch(() => undefined);
  await depot?.fermer();
  await base?.supprimer();
});

// 1b makes the display name and the product mandatory: a synthetic product, created by the route of the administrator, and a distinct synthetic name per write.
let produitSynthetique = "";
let compteurNoms = 0;
async function amorcerProduit(): Promise<void> {
  const r = await (async (m: "POST", u: string, c: unknown, w: string) => appeler(m, u, w, c, false))("POST", "/api/organisation/products", { name: "Produit Synthetique Alpha" }, "admin-a");
  assert.ok(r.statut === 200 || r.statut === 201, JSON.stringify(r.corps));
  const id = r.corps.id ?? (r.corps.product as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the seeded product holds no identifier");
  produitSynthetique = String(id);
  const f = await (async (m: "POST" | "PUT", u: string, c: unknown, w: string) => appeler(m, u, w, c, false))("POST", `/api/organisation/products/${id}/value-streams`, { name: "Flux Synthetique Alpha" }, "admin-a");
  assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
  const flux = f.corps.id ?? (f.corps.valueStream as { id?: unknown } | undefined)?.id;
  assert.ok(typeof flux === "string" || typeof flux === "number", "the seeded value stream holds no identifier");
  for (const e of EQUIPES_VUES_SYNTHETIQUES) {
    const a = await (async (m: "POST" | "PUT", u: string, c: unknown, w: string) => appeler(m, u, w, c, false))("PUT", `/api/organisation/teams/${e}`, { valueStreamId: String(flux) }, "admin-a");
    assert.equal(a.statut, 200, JSON.stringify(a.corps));
  }
}
function avecIdentite(corps: unknown): unknown {
  if (corps === undefined || corps === null || typeof corps !== "object" || "productId" in corps) return corps;
  compteurNoms += 1;
  return { name: `Release Synthetique ${compteurNoms}`, productId: produitSynthetique, ...(corps as object) };
}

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
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}

async function appeler(methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown, identite = true) {
  const app = serveur();
  try {
    const envoye = identite && methode !== "GET" && utilisateur !== "admin-a" ? avecIdentite(corps) : corps;
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: envoye as object | undefined });
    return { statut: r.statusCode, corps: r.json() as Record<string, unknown> };
  } finally {
    await app.close();
  }
}

// The tables of the module and the flow referential (flow.ref_%), found by name pattern.
async function tables(schema: string, motif: string): Promise<string[]> {
  const r = await sql().query("SELECT table_name FROM information_schema.tables WHERE table_schema = $1 AND table_type = 'BASE TABLE' AND table_name LIKE $2 ORDER BY 1", [schema, motif]);
  return r.rows.map((l: { table_name: string }) => l.table_name);
}
async function lignesDuModule(): Promise<number> {
  let total = 0;
  for (const t of await tables("mothra", "big\\_room\\_%")) {
    total += Number((await sql().query(`SELECT count(*) AS n FROM mothra."${t}"`)).rows[0].n);
  }
  return total;
}
async function empreinteCycles(): Promise<string> {
  // Migration 0054 removed flow.ref_cycles: the referential of flow that a release must not touch is now the flow.ref_ tables.
  const noms = await tables("flow", "ref\\_%");
  assert.ok(noms.length >= 1, "no table of the flow referential found: the check would prove nothing");
  const morceaux: string[] = [];
  for (const t of noms) {
    morceaux.push((await sql().query(`SELECT count(*) AS n, coalesce(md5(string_agg(x::text, '|' ORDER BY x::text)), '') AS h FROM flow."${t}" x`)).rows.map((l) => `${t}:${l.n}:${l.h}`).join());
  }
  return morceaux.join(";");
}
async function lignesEnJson(): Promise<string[]> {
  const sortie: string[] = [];
  for (const t of await tables("mothra", "big\\_room\\_%")) {
    for (const l of (await sql().query(`SELECT to_jsonb(x)::text AS j FROM mothra."${t}" x`)).rows) sortie.push(`${t} ${l.j as string}`);
  }
  return sortie;
}

// Six iterations of two weeks, a Monday to a Friday, over twelve weeks (2027-01-04 to 2027-03-26).
const SIX = {
  debut: "2027-01-04",
  fin: "2027-03-26",
  iterations: [
    { debut: "2027-01-04", fin: "2027-01-15" },
    { debut: "2027-01-18", fin: "2027-01-29" },
    { debut: "2027-02-01", fin: "2027-02-12" },
    { debut: "2027-02-15", fin: "2027-02-26" },
    { debut: "2027-03-01", fin: "2027-03-12" },
    { debut: "2027-03-15", fin: "2027-03-26" },
  ],
};
const TROIS = { debut: "2027-06-07", fin: "2027-07-16", iterations: [{ debut: "2027-06-07", fin: "2027-06-18" }, { debut: "2027-06-21", fin: "2027-07-02" }, { debut: "2027-07-05", fin: "2027-07-16" }] };

function iterationsDe(corps: Record<string, unknown>): unknown[] {
  const direct = corps.iterations;
  const imbrique = (corps.release as { iterations?: unknown } | undefined)?.iterations;
  const trouve = Array.isArray(direct) ? direct : imbrique;
  assert.ok(Array.isArray(trouve), "the answer holds no list of iterations");
  return trouve;
}
function identifiantDe(corps: Record<string, unknown>): string {
  const id = corps.id ?? (corps.release as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the answer holds no release identifier");
  return String(id);
}

test("the module's tables exist in the mothra schema, hold no key column, and the storage role deletes nothing and never rewrites a date history", { skip: saut }, async () => {
  const noms = await tables("mothra", "big\\_room\\_%");
  assert.ok(noms.length >= 2, `tables big_room_* attendues (releases, itérations), trouvées : ${noms.join(",")}`);
  const historiques = noms.filter((n) => /date|histor/.test(n));
  assert.ok(historiques.length >= 1, "no insert-only history of the dates (a big_room_* table named with date or histor)");
  const colonnes = await sql().query("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = ANY($1)", [noms]);
  for (const c of colonnes.rows as Array<{ table_name: string; column_name: string }>) {
    assert.doesNotMatch(c.column_name, /key|jira|epic|title|titre|ticket/i, `colonne de clé : ${c.table_name}.${c.column_name}`);
  }
  for (const t of noms) {
    const droits = (await sql().query("SELECT has_table_privilege($1, $2, 'DELETE') AS d, has_table_privilege($1, $2, 'TRUNCATE') AS t", [ROLE_STOCKAGE, `mothra.${t}`])).rows[0];
    assert.equal(droits.d, false, `DELETE sur ${t}`);
    assert.equal(droits.t, false, `TRUNCATE sur ${t}`);
  }
  for (const t of historiques) {
    assert.equal((await sql().query("SELECT has_table_privilege($1, $2, 'UPDATE') AS u", [ROLE_STOCKAGE, `mothra.${t}`])).rows[0].u, false, `UPDATE sur ${t}`);
    assert.equal((await sql().query("SELECT has_table_privilege($1, $2, 'INSERT') AS i", [ROLE_STOCKAGE, `mothra.${t}`])).rows[0].i, true, `INSERT sur ${t}`);
  }
});

test("the table of the settings of the organisation is read-only for the storage role, holds no history and is empty at creation", { skip: saut }, async () => {
  const reglages = (await tables("mothra", "%setting%")).filter((n) => !/histor/.test(n));
  assert.ok(reglages.length >= 1, "no mothra table of the settings of the organisation (name holding \"setting\")");
  assert.deepEqual(await tables("mothra", "%setting%histor%"), [], "a settings history table");
  assert.deepEqual(await tables("mothra", "%histor%setting%"), [], "a settings history table");
  for (const t of reglages) {
    const d = (await sql().query(
      "SELECT has_table_privilege($1, $2, 'SELECT') AS s, has_table_privilege($1, $2, 'INSERT') AS i, has_table_privilege($1, $2, 'UPDATE') AS u, has_table_privilege($1, $2, 'DELETE') AS d, has_table_privilege($1, $2, 'TRUNCATE') AS t",
      [ROLE_STOCKAGE, `mothra.${t}`],
    )).rows[0];
    assert.deepEqual(d, { s: true, i: false, u: false, d: false, t: false }, `droits du rôle de stockage sur ${t}`);
    assert.equal(Number((await sql().query(`SELECT count(*) AS n FROM mothra."${t}"`)).rows[0].n), 0, `${t} n'est pas vide à la création`);
  }
});

test("Scenario \"Count deduced\": a release saved with six iterations answers six and the request carried no count", { skip: saut }, async () => {
  const avant = await lignesDuModule();
  const r = await appeler("POST", BASE_URL, "lead-a", SIX);
  assert.ok(r.statut === 200 || r.statut === 201, `statut ${r.statut} : ${JSON.stringify(r.corps)}`);
  assert.equal(iterationsDe(r.corps).length, 6);
  assert.ok(!("count" in SIX) && !("iterationCount" in SIX), "the request holds a count");
  assert.ok((await lignesDuModule()) > avant, "nothing stored");
  const lu = await appeler("GET", BASE_URL, "lead-a");
  assert.equal(lu.statut, 200);
  assert.ok(JSON.stringify(lu.corps).includes(identifiantDe(r.corps)), "the release is not listed");
});

test("a refused calendar stores nothing, on creation and on edition; an unknown release is RELEASE_UNKNOWN", { skip: saut }, async () => {
  const cree = await appeler("POST", BASE_URL, "lead-a", TROIS);
  const id = identifiantDe(cree.corps);
  const trou = { ...TROIS, iterations: [{ debut: "2027-06-07", fin: "2027-06-17" }, TROIS.iterations[1], TROIS.iterations[2]] };
  const chevauche = { ...TROIS, iterations: [TROIS.iterations[0], { debut: "2027-06-18", fin: "2027-07-02" }, TROIS.iterations[2]] };
  const dehors = { ...TROIS, iterations: [TROIS.iterations[0], TROIS.iterations[1], { debut: "2027-07-05", fin: "2027-07-23" }] };
  const avant = await lignesDuModule();
  for (const [corps, code] of [[trou, "CALENDAR_GAP"], [chevauche, "CALENDAR_OVERLAP"], [dehors, "ITERATION_OUTSIDE_RELEASE"]] as const) {
    for (const [methode, url] of [["POST", BASE_URL], ["PUT", `${BASE_URL}/${id}`]] as const) {
      const r = await appeler(methode, url, "lead-a", corps);
      assert.equal(r.statut, 422, `${code} ${methode}`);
      assert.deepEqual(r.corps, { error: code }, `${code} ${methode}`);
    }
  }
  const inconnu = await appeler("PUT", `${BASE_URL}/9999999`, "lead-a", TROIS);
  assert.equal(inconnu.statut, 422);
  assert.deepEqual(inconnu.corps, { error: "RELEASE_UNKNOWN" });
  assert.equal(await lignesDuModule(), avant, "a refused write stored something");
});

test("an edition inserts a new dated row and removes nothing: the history of the dates only grows", { skip: saut }, async () => {
  const cree = await appeler("POST", BASE_URL, "lead-a", TROIS);
  const id = identifiantDe(cree.corps);
  const avant = await lignesDuModule();
  const edite = { ...TROIS, iterations: [TROIS.iterations[0], { debut: "2027-06-21", fin: "2027-07-01" }, { debut: "2027-07-02", fin: "2027-07-16" }] };
  const r = await appeler("PUT", `${BASE_URL}/${id}`, "lead-a", edite);
  assert.equal(r.statut, 200, JSON.stringify(r.corps));
  assert.ok((await lignesDuModule()) > avant, "the edition rewrote or stored nothing new");
  const lu = await appeler("GET", BASE_URL, "lead-a");
  assert.ok(JSON.stringify(lu.corps).includes("2027-07-01"), "the edited date is not read back");
});

test("Scenario \"Cycle referential untouched\": saving a release changes nothing in the cycle referential, whatever dates it holds", { skip: saut }, async () => {
  const avant = await empreinteCycles();
  const a = await appeler("POST", BASE_URL, "lead-a", SIX);
  assert.ok(a.statut === 200 || a.statut === 201);
  const b = await appeler("PUT", `${BASE_URL}/${identifiantDe(a.corps)}`, "lead-a", { ...SIX, iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, ...SIX.iterations.slice(1)] });
  assert.equal(b.statut, 200);
  assert.equal(await empreinteCycles(), avant);
});

test("Scenario \"No setting stored\": a release created with no stored setting copies the neutral defaults into its own columns", { skip: saut }, async () => {
  const reglages = (await tables("mothra", "%setting%")).filter((n) => !/histor/.test(n));
  for (const t of reglages) assert.equal(Number((await sql().query(`SELECT count(*) AS n FROM mothra."${t}"`)).rows[0].n), 0, "settings stored: this test needs none");
  const avant = new Set(await lignesEnJson());
  const r = await appeler("POST", BASE_URL, "lead-a", TROIS);
  assert.ok(r.statut === 200 || r.statut === 201);
  const colonnes = (await sql().query(
    "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name LIKE 'big\\_room\\_%' AND column_name ~* '(size|scale|threshold)'",
  )).rows as Array<{ table_name: string; column_name: string }>;
  assert.ok(colonnes.length >= 1, "no column of a big_room_* table copies the size scale or the threshold (name holding size, scale or threshold)");
  const nouvelles = (await lignesEnJson()).filter((l) => !avant.has(l));
  for (const { table_name, column_name } of colonnes) {
    const lignes = nouvelles.filter((l) => l.startsWith(`${table_name} `)).map((l) => JSON.parse(l.slice(table_name.length + 1)) as Record<string, unknown>);
    assert.ok(lignes.length >= 1, `no new row in ${table_name}`);
    for (const l of lignes) assert.notEqual(l[column_name], null, `${table_name}.${column_name} holds no default`);
  }
});

test("Scenario \"Later change\": a stored value changed after a release was created leaves that release as copied, and a new release takes the new value", { skip: saut }, async () => {
  const reglage = (await tables("mothra", "%setting%")).filter((n) => !/histor/.test(n))[0];
  assert.ok(reglage !== undefined, "no mothra table of the settings of the organisation");
  const anterieure = await appeler("POST", BASE_URL, "lead-a", TROIS);
  assert.ok(anterieure.statut === 200 || anterieure.statut === 201, JSON.stringify(anterieure.corps));
  const avantTout = await lignesEnJson();
  // The writer of the settings is the later administration change: the test stores a synthetic row directly, as BR48 says, as the owner of the database.
  const numeriques = (await sql().query(
    "SELECT column_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = $1 AND data_type IN ('integer','smallint','bigint','numeric','real','double precision')",
    [reglage],
  )).rows.map((l: { column_name: string }) => l.column_name);
  assert.ok(numeriques.length >= 1, "the settings table holds no numeric column (sizes, threshold)");
  const valeurs = Object.fromEntries(numeriques.map((c: string) => [c, SENTINELLE]));
  await sql().query(`INSERT INTO mothra."${reglage}" SELECT * FROM jsonb_populate_record(NULL::mothra."${reglage}", $1::jsonb)`, [JSON.stringify(valeurs)]);
  const avant = new Set(await lignesEnJson());
  const nouvelle = await appeler("POST", BASE_URL, "lead-a", { ...TROIS, debut: "2027-09-06", fin: "2027-10-15", iterations: [{ debut: "2027-09-06", fin: "2027-09-17" }, { debut: "2027-09-20", fin: "2027-10-01" }, { debut: "2027-10-04", fin: "2027-10-15" }] });
  assert.ok(nouvelle.statut === 200 || nouvelle.statut === 201, JSON.stringify(nouvelle.corps));
  const apres = await lignesEnJson();
  assert.ok(apres.filter((l) => !avant.has(l)).some((l) => l.includes(String(SENTINELLE))), "the new release did not take the new stored value");
  for (const ligne of avantTout) assert.ok(apres.includes(ligne), "a row of an earlier release was rewritten or removed");
  assert.ok(!avantTout.some((l) => l.includes(String(SENTINELLE))), "an earlier release holds the later value");
});

test("the storage role cannot write the settings through the module: no write on the settings table even by the routes", { skip: saut }, async () => {
  const reglage = (await tables("mothra", "%setting%")).filter((n) => !/histor/.test(n))[0];
  assert.ok(reglage !== undefined);
  const avant = Number((await sql().query(`SELECT count(*) AS n FROM mothra."${reglage}"`)).rows[0].n);
  for (const corps of [{ ...TROIS, sizeScale: { M: 99 } }, { ...TROIS, loadThreshold: 99 }, { ...TROIS, settings: { size_m: 99 } }]) {
    const r = await appeler("POST", BASE_URL, "lead-a", corps);
    assert.equal(r.statut, 400, JSON.stringify(corps));
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
  }
  assert.equal(Number((await sql().query(`SELECT count(*) AS n FROM mothra."${reglage}"`)).rows[0].n), avant);
});
