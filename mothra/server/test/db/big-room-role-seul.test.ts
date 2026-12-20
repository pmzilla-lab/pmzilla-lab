// Amendment of the spec of need 1a (Q9; requirement "The rows of the calendar keep the account role of the writer only", scenario "Role only in the calendar
// rows"; design BR2): `created_by` and `recorded_by` hold the account role `agile_lead` and nothing else, never the identifier of an account (the rule of the
// threshold history, R-20261116-52). Written first by the tester agent. Level B (a CHECK exists only in a real database); throwaway database only, skipped
// without DBTEST_PORT, written for the run of `gestes.sh dbtest`, never run by a session. Synthetic user lead-a (agile_lead), invented dates.
// Assumption of the tester, to confirm and never to weaken: the two columns keep their names; their CHECK is `IN ('agile_lead')`.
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
const BASE_URL = "/api/big-room/releases";
// The teams seen in the import, synthetic opaque identifiers (as big-room-organisation.test.ts): the storage reads no view, the setup hands it this seed.
const EQUIPES_VUES_SYNTHETIQUES = ["equipe-s1", "equipe-s2", "equipe-s3"];
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const CALENDRIER = { debut: "2027-09-06", fin: "2027-09-17", iterations: [{ debut: "2027-09-06", fin: "2027-09-17" }] };
const AUTRES_DATES = { debut: "2027-09-06", fin: "2027-09-24", iterations: [{ debut: "2027-09-06", fin: "2027-09-17" }, { debut: "2027-09-20", fin: "2027-09-24" }] };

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
  const r = await ((m: "POST", u: string, c: unknown, w: string) => appeler(m, u, c, w))("POST", "/api/organisation/products", { name: "Produit Synthetique Alpha" }, "admin-a");
  assert.ok(r.statut === 200 || r.statut === 201, JSON.stringify(r.corps));
  const id = r.corps.id ?? (r.corps.product as { id?: unknown } | undefined)?.id;
  assert.ok(typeof id === "string" || typeof id === "number", "the seeded product holds no identifier");
  produitSynthetique = String(id);
  const f = await ((m: "POST" | "PUT", u: string, c: unknown, w: string) => appeler(m, u, c, w))("POST", `/api/organisation/products/${id}/value-streams`, { name: "Flux Synthetique Alpha" }, "admin-a");
  assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
  const flux = f.corps.id ?? (f.corps.valueStream as { id?: unknown } | undefined)?.id;
  assert.ok(typeof flux === "string" || typeof flux === "number", "the seeded value stream holds no identifier");
  for (const e of EQUIPES_VUES_SYNTHETIQUES) {
    const a = await ((m: "POST" | "PUT", u: string, c: unknown, w: string) => appeler(m, u, c, w))("PUT", `/api/organisation/teams/${e}`, { valueStreamId: String(flux) }, "admin-a");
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

async function appeler(methode: "POST" | "PUT", url: string, corps: unknown, utilisateur = "lead-a") {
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
  const app = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
  try {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: (utilisateur === "lead-a" ? avecIdentite(corps) : corps) as object });
    return { statut: r.statusCode, corps: r.json() as Record<string, unknown> };
  } finally {
    await app.close();
  }
}

async function contrainte(table: string, colonne: string): Promise<string> {
  const r = await sql().query(
    "SELECT pg_get_constraintdef(c.oid) AS def FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid JOIN pg_namespace n ON n.oid = t.relnamespace " +
      "WHERE n.nspname = 'mothra' AND t.relname = $1 AND c.contype = 'c' AND pg_get_constraintdef(c.oid) LIKE '%' || $2 || '%'",
    [table, colonne],
  );
  assert.equal(r.rows.length, 1, `one CHECK on ${table}.${colonne}`);
  return String((r.rows[0] as { def: string }).def);
}

test("the CHECK of created_by and of recorded_by admits the role agile_lead and nothing else", { skip: saut }, async () => {
  for (const [table, colonne] of [["big_room_releases", "created_by"], ["big_room_release_dates", "recorded_by"]] as const) {
    const def = await contrainte(table, colonne);
    assert.match(def, /agile_lead/, `${table}.${colonne} admits agile_lead`);
    assert.doesNotMatch(def, /\^\[a-z0-9\]/, `${table}.${colonne} no longer admits an identifier pattern`);
  }
});

test("an account identifier is refused by the database in created_by and in recorded_by (check violation), a role is accepted", { skip: saut }, async () => {
  await sql().query("BEGIN");
  try {
    await sql().query("SAVEPOINT a");
    await assert.rejects(sql().query("INSERT INTO mothra.big_room_releases (size_s, size_m, size_l, load_threshold, created_by) VALUES (5, 20, 45, 80, 'lead-a')"), (e: { code?: string }) => e.code === "23514");
    await sql().query("ROLLBACK TO SAVEPOINT a");
    const r = await sql().query("INSERT INTO mothra.big_room_releases (size_s, size_m, size_l, load_threshold, created_by) VALUES (5, 20, 45, 80, 'agile_lead') RETURNING id");
    const id = (r.rows[0] as { id: string }).id;
    await sql().query("SAVEPOINT b");
    await assert.rejects(
      sql().query("INSERT INTO mothra.big_room_release_dates (release_id, starts_on, ends_on, recorded_by) VALUES ($1, '2027-09-06', '2027-09-17', 'lead-a')", [id]),
      (e: { code?: string }) => e.code === "23514",
    );
    await sql().query("ROLLBACK TO SAVEPOINT b");
    await sql().query("INSERT INTO mothra.big_room_release_dates (release_id, starts_on, ends_on, recorded_by) VALUES ($1, '2027-09-06', '2027-09-17', 'agile_lead')", [id]);
  } finally {
    await sql().query("ROLLBACK");
  }
});

test("creating a release then saving new dates stores the role agile_lead in every creation row and dates row, and no identifier of the account anywhere", { skip: saut }, async () => {
  const cree = await appeler("POST", BASE_URL, CALENDRIER);
  assert.equal(cree.statut, 200);
  const id = String(cree.corps.id);
  const modifie = await appeler("PUT", `${BASE_URL}/${id}`, AUTRES_DATES);
  assert.equal(modifie.statut, 200);
  const creations = (await sql().query("SELECT created_by FROM mothra.big_room_releases WHERE id = $1", [id])).rows as Array<{ created_by: string }>;
  const dates = (await sql().query("SELECT recorded_by FROM mothra.big_room_release_dates WHERE release_id = $1", [id])).rows as Array<{ recorded_by: string }>;
  assert.deepEqual(creations.map((l) => l.created_by), ["agile_lead"]);
  assert.ok(dates.length >= 2, "one dates row per save");
  assert.ok(dates.every((l) => l.recorded_by === "agile_lead"), "every dates row holds the role");
  // No column of any row of the module holds the identifier of the account.
  const tables = (await sql().query("SELECT table_name FROM information_schema.tables WHERE table_schema = 'mothra' AND table_name LIKE 'big\\_room\\_%'")).rows as Array<{ table_name: string }>;
  assert.ok(tables.length >= 3);
  for (const { table_name } of tables) {
    const lignes = (await sql().query(`SELECT to_jsonb(x)::text AS j FROM mothra."${table_name}" x`)).rows as Array<{ j: string }>;
    for (const l of lignes) assert.ok(!l.j.includes("lead-a"), `${table_name} holds the account identifier`);
  }
});
