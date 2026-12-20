// Task 3.2 (design L2, L4, L5): the roles of a user through the storage connection, on the throwaway database only. Skipped, never failed,
// without DBTEST_PORT (same guard as stockage.test.ts). Written for the author's run (tools/dbtest.sh) and for the container run of the
// session. Invented identifiers only.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage, parametresStockage } from "../../src/db/stockage.ts";
import { sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement());
  }
});

after(async () => {
  await base?.supprimer();
});

// Writes a user and its roles under the storage role, the way the dataset loader does.
async function poserUtilisateur(client: pg.Client, id: string, roles: string[]): Promise<void> {
  await client.query("INSERT INTO mothra.users (id) VALUES ($1)", [id]);
  for (const role of roles) {
    await client.query("INSERT INTO mothra.user_roles (user_id, role) VALUES ($1, $2)", [id, role]);
  }
}

test("the roles of a user are read in one query, sorted; an unknown or malformed identifier has none", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const depot = creerAccesStockage(base.configuration());
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    await poserUtilisateur(client, "roles-multi", ["reviewer", "agile_lead", "author"]);
    await poserUtilisateur(client, "roles-aucun", []);
    assert.deepEqual(await depot.rolesDe("roles-multi"), ["agile_lead", "author", "reviewer"]);
    assert.deepEqual(await depot.rolesDe("roles-aucun"), []);
    assert.deepEqual(await depot.rolesDe("roles-inconnu"), []);
    assert.deepEqual(await depot.rolesDe("Roles Multi; DROP TABLE users"), []);
  } finally {
    await client.end();
    await depot.fermer();
  }
});

test("a user is the administrator only when it holds the stored role admin; the other roles never make one", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const depot = creerAccesStockage(base.configuration());
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    // The dataset already holds the one administrator allowed (admin-a, unique partial index of the migration).
    await poserUtilisateur(client, "roles-simple", ["author", "agile_lead", "management", "reviewer"]);
    assert.equal(await depot.estAdministrateur("admin-a"), true);
    assert.equal(await depot.estAdministrateur("roles-simple"), false);
    assert.equal(await depot.estAdministrateur("roles-inconnu"), false);
    assert.equal(await depot.estAdministrateur("Roles Admin; DROP TABLE users"), false);
  } finally {
    await client.end();
    await depot.fermer();
  }
});

test("the synthetic users of the dataset hold the roles of the dataset: seven users, one administrator, one without role", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const depot = creerAccesStockage(base.configuration());
  try {
    const attendus: Array<[string, string[]]> = [
      ["author-synth", ["author", "reviewer"]],
      ["reviewer-synth", ["author", "reviewer"]],
      ["lead-a", ["agile_lead", "author"]],
      ["lead-b", ["agile_lead", "reviewer"]],
      ["lead-c", ["agile_lead", "author"]],
      ["guest-a", []],
      ["admin-a", ["admin"]],
    ];
    for (const [id, roles] of attendus) {
      assert.deepEqual(await depot.rolesDe(id), roles, id);
      assert.equal(await depot.utilisateurExiste(id), true, id);
    }
    assert.equal(await depot.estAdministrateur("admin-a"), true);
    assert.equal(await depot.estAdministrateur("lead-a"), false);
  } finally {
    await depot.fermer();
  }
});

// Placed after the test of the dataset, which reads admin-a with its dataset roles: this one gives admin-a a second role.
test("the administrator may also hold author: the roles are cumulative and it stays the administrator (R-20261115-86 (a))", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const depot = creerAccesStockage(base.configuration());
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    await client.query("INSERT INTO mothra.user_roles (user_id, role) VALUES ('admin-a', 'author')");
    assert.deepEqual(await depot.rolesDe("admin-a"), ["admin", "author"]);
    assert.equal(await depot.estAdministrateur("admin-a"), true);
  } finally {
    await client.end();
    await depot.fermer();
  }
});
