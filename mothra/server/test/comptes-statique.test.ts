// Task 9.1 (design L8): static checks of the account routes. No write outside the tables `users` and `user_roles` (the account block of the
// storage access holds the only statements the account routes cause), and the route module holds no SQL, no driver and no environment read: it
// reaches the storage through the interface `DepotComptes` only. Pure functions over file contents first.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const lire = (chemin: string) => readFileSync(new URL(`../src/${chemin}`, import.meta.url), "utf8");

const DEBUT = "// --- comptes : début ---";
const FIN = "// --- comptes : fin ---";

// The text of the account block of a source, or null when its markers are missing or out of order.
export function blocDesComptes(source: string): string | null {
  const debut = source.indexOf(DEBUT);
  const fin = source.indexOf(FIN);
  return debut < 0 || fin < debut ? null : source.slice(debut + DEBUT.length, fin);
}

// The tables written by the statements of a text (INSERT INTO, UPDATE, DELETE FROM), lower case, schema prefix dropped.
export function tablesEcrites(texte: string): string[] {
  const tables = new Set<string>();
  for (const m of texte.matchAll(/\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+(?:mothra\.)?([a-z_]+)/gi)) {
    tables.add(m[1].toLowerCase());
  }
  return [...tables].sort();
}

test("the detector names the tables of INSERT, UPDATE and DELETE statements, with or without schema, in any case", () => {
  assert.deepEqual(tablesEcrites("INSERT INTO users (id) VALUES ($1)"), ["users"]);
  assert.deepEqual(tablesEcrites("delete from mothra.user_roles WHERE user_id = $1; UPDATE sheets SET state = 'x'"), ["sheets", "user_roles"]);
  assert.deepEqual(tablesEcrites("SELECT 1 FROM sheets"), []);
});

test("the account block of the storage access writes the tables users and user_roles only, and holds both", () => {
  const bloc = blocDesComptes(lire("db/stockage.ts"));
  assert.ok(bloc !== null, "les repères du bloc des comptes sont absents de db/stockage.ts");
  const tables = tablesEcrites(bloc);
  assert.deepEqual(tables, ["user_roles", "users"]);
  assert.ok(!/\b(?:DROP|TRUNCATE|ALTER|CREATE|GRANT)\b/i.test(bloc), "aucune instruction de définition dans le bloc des comptes");
});

test("no module of the account routes holds an SQL statement, a driver import or an environment read", () => {
  const routes = lire("routes/comptes.ts");
  assert.ok(!/\b(?:INSERT\s+INTO|DELETE\s+FROM|SELECT\s+\w+\s+FROM)\b/i.test(routes), "SQL dans routes/comptes.ts");
  assert.ok(!/from\s+["']pg["']|from\s+["']\.\.\/db\/stockage/.test(routes), "pilote ou stockage importé par routes/comptes.ts");
  assert.ok(!/process\.env|lireEnvironnement/.test(routes), "environnement lu par routes/comptes.ts");
});

test("the account routes call the storage through the four methods of DepotComptes and the roles of the caller only", () => {
  const routes = lire("routes/comptes.ts");
  const appels = new Set([...routes.matchAll(/\bdepot\.(\w+)\(/g)].map((m) => m[1]));
  assert.deepEqual([...appels].sort(), ["creerCompte", "definirRoles", "listerComptes", "rolesDe", "supprimerCompte"]);
});
