// Task 4.1, requirement "Declarations are insert-only and carry no identity", scenario "Declarations are insert-only" (design D2; row B of "Tests"): the real rights and columns of
// `mothra.reach_declarations` on the throwaway database. Skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session. Level B (a right
// exists only in a real database). Written first by the tester agent: red by construction, the table does not exist yet. Synthetic identifiers only. Assumption, to confirm and never to
// weaken: the identifier column is `release_id`; the storage role is `pmzilla_mothra` (migration 0053 and its test); the test reads the catalogue and tries the writes as that role on the throwaway database.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { sautBaseJetable } from "../aide.ts";
import { verifierServeurJetable } from "../garde-base-jetable.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let admin: pg.Client | null = null;
const TABLE = "mothra.reach_declarations";

before(async () => {
  if (saut === false) {
    const env = lireEnvironnement();
    base = await creerBaseJetable(env);
    const { hote, port, motDePasseSuper } = verifierServeurJetable(env);
    admin = new pg.Client({ host: hote, port, user: "postgres", password: motDePasseSuper, database: base.nom });
    await admin.connect();
  }
});
after(async () => {
  await admin?.end().catch(() => undefined);
  await base?.supprimer();
});

const requete = async (sql: string, valeurs: unknown[] = []) => (await admin!.query(sql, valeurs)).rows;

test("the table exists in the schema mothra and holds the release identifier, the three counts and the date only: no team, account, epic or key column", { skip: saut }, async () => {
  const colonnes = (await requete("SELECT column_name FROM information_schema.columns WHERE table_schema = 'mothra' AND table_name = 'reach_declarations' ORDER BY ordinal_position")).map((r) => r.column_name as string);
  assert.equal(colonnes.length, 5, "columns: " + colonnes.join(", "));
  for (const c of colonnes) assert.doesNotMatch(c, /team|equipe|account|user|author|created_by|recorded_by|epic|key|jira|name|title/i, c);
});

test("the storage role holds SELECT and INSERT and no UPDATE, DELETE, TRUNCATE, REFERENCES or TRIGGER; PUBLIC holds nothing", { skip: saut }, async () => {
  const droit = async (role: string, privilege: string) => (await requete("SELECT has_table_privilege($1, $2, $3) AS ok", [role, TABLE, privilege]))[0]!.ok as boolean;
  assert.equal(await droit("pmzilla_mothra", "SELECT"), true);
  assert.equal(await droit("pmzilla_mothra", "INSERT"), true);
  for (const p of ["UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"]) assert.equal(await droit("pmzilla_mothra", p), false, p);
  const publics = await requete("SELECT privilege_type FROM information_schema.role_table_grants WHERE table_schema = 'mothra' AND table_name = 'reach_declarations' AND grantee = 'PUBLIC'");
  assert.deepEqual(publics, []);
});

test("Declarations are insert-only: as the storage role, an UPDATE and a DELETE are refused by the database (even matching no row); the view roles reach nothing", { skip: saut }, async () => {
  for (const sql of [
    "UPDATE mothra.reach_declarations SET solution = solution WHERE false",
    "DELETE FROM mothra.reach_declarations WHERE false",
    "TRUNCATE mothra.reach_declarations",
  ]) {
    await admin!.query("BEGIN");
    try {
      await admin!.query("SET LOCAL ROLE pmzilla_mothra");
      await assert.rejects(() => admin!.query(sql), (e: { code?: string }) => e.code === "42501", sql);
    } finally {
      await admin!.query("ROLLBACK");
    }
  }
  const lecture = await requete("SELECT has_table_privilege('pmzilla_mothra_views', $1, 'SELECT') AS ok", [TABLE]);
  assert.equal(lecture[0]!.ok, false, "the view role has no business with the declarations");
});

test("the database refuses a negative count and a total of 0 (CHECK), whatever the caller", { skip: saut }, async () => {
  // Each row breaks one CHECK only: a negative count keeps a positive total, so no other constraint can refuse it in its place.
  const INSERT = "INSERT INTO mothra.reach_declarations (release_id, solution, need, outcome) VALUES ($1, $2, $3, $4)";
  const horsDomaine: [string, number[]][] = [
    ["reach_declarations_solution_check", [-1, 3, 4]],
    ["reach_declarations_need_check", [3, -1, 4]],
    ["reach_declarations_outcome_check", [3, 4, -1]],
    ["reach_declarations_not_empty", [0, 0, 0]],
  ];
  for (const [contrainte, valeurs] of horsDomaine) {
    await admin!.query("BEGIN");
    try {
      const release = (await requete("INSERT INTO mothra.big_room_releases (size_s, size_m, size_l, load_threshold, created_by) VALUES (5, 20, 45, 80, 'agile_lead') RETURNING id"))[0]!.id as string;
      // Control: a row inside the domain is accepted for this release, so a refusal below comes from the counts alone.
      await admin!.query(INSERT, [release, 0, 0, 1]);
      await assert.rejects(
        () => admin!.query(INSERT, [release, ...valeurs]),
        (e: { code?: string; constraint?: string }) => e.code === "23514" && e.constraint === contrainte,
        contrainte + " " + JSON.stringify(valeurs),
      );
    } finally {
      await admin!.query("ROLLBACK");
    }
  }
});
