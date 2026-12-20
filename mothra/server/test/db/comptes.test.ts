// Task 9.2 of the local accounts of Mothra (#714, design L8, L2): the account functions of the storage access on the throwaway database only:
// create, set roles (the `admin` row kept), delete with its roles cascading, the deletion of the administrator refused by the trigger, the frozen
// lines and the sheets untouched, the neutral order of the identifiers. Skipped, never failed, without DBTEST_PORT (same guard as roles.test.ts).
// Written for the author's run (tools/dbtest.sh) and for the database phase of the container run. Invented identifiers only.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage, parametresStockage } from "../../src/db/stockage.ts";
import { empreinte } from "../../src/fiches/depot.ts";
import type { ContenuFige } from "../../src/fiches/depot.ts";
import { sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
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

// The storage access and a second connection of the same role, to read the tables the way the migration left them.
async function avecBase<T>(corps: (depot: ReturnType<typeof creerAccesStockage>, client: pg.Client) => Promise<T>): Promise<T> {
  assert.ok(base !== null, "the throwaway database was not created");
  const depot = creerAccesStockage(base.configuration());
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    return await corps(depot, client);
  } finally {
    await client.end();
    await depot.fermer();
  }
}

async function rolesStockes(client: pg.Client, id: string): Promise<string[]> {
  const r = await client.query("SELECT role FROM mothra.user_roles WHERE user_id = $1 ORDER BY role", [id]);
  return (r.rows as Array<{ role: string }>).map((l) => l.role);
}

async function existe(client: pg.Client, id: string): Promise<boolean> {
  return (await client.query("SELECT 1 FROM mothra.users WHERE id = $1", [id])).rows.length > 0;
}

test("an account is created with its grantable roles, sorted, and holds them in the roles table; an existing identifier is refused and changes nothing", { skip: saut }, async () => {
  await avecBase(async (depot, client) => {
    const cree = await depot.creerCompte("comptes-neuf", ["reviewer", "author"]);
    assert.deepEqual(cree, { id: "comptes-neuf", roles: ["author", "reviewer"], admin: false });
    assert.equal(await existe(client, "comptes-neuf"), true);
    assert.deepEqual(await rolesStockes(client, "comptes-neuf"), ["author", "reviewer"]);
    const sans = await depot.creerCompte("comptes-sans-role", []);
    assert.deepEqual(sans, { id: "comptes-sans-role", roles: [], admin: false });
    assert.equal(await existe(client, "comptes-sans-role"), true);
    // An existing identifier (a dataset user, then the one just created): refused, roles unchanged.
    assert.equal(await depot.creerCompte("lead-a", ["reviewer"]), null);
    assert.equal(await depot.creerCompte("comptes-neuf", ["agile_lead"]), null);
    assert.deepEqual(await depot.rolesDe("lead-a"), ["agile_lead", "author"]);
    assert.deepEqual(await depot.rolesDe("comptes-neuf"), ["author", "reviewer"]);
  });
});

test("the roles of an account are replaced as a whole; an unknown account answers null and writes nothing", { skip: saut }, async () => {
  await avecBase(async (depot, client) => {
    await depot.creerCompte("comptes-roles", ["author"]);
    assert.deepEqual(await depot.definirRoles("comptes-roles", ["agile_lead", "reviewer"]), { id: "comptes-roles", roles: ["agile_lead", "reviewer"], admin: false });
    assert.deepEqual(await rolesStockes(client, "comptes-roles"), ["agile_lead", "reviewer"]);
    assert.deepEqual(await depot.definirRoles("comptes-roles", []), { id: "comptes-roles", roles: [], admin: false });
    assert.deepEqual(await rolesStockes(client, "comptes-roles"), []);
    assert.equal(await depot.definirRoles("comptes-inconnu", ["author"]), null);
    assert.equal(await existe(client, "comptes-inconnu"), false, "a role change never creates the account");
  });
});

test("the admin row of the administrator is kept by a role change: the grantable roles are replaced, admin stays", { skip: saut }, async () => {
  await avecBase(async (depot, client) => {
    assert.deepEqual(await depot.definirRoles("admin-a", ["author"]), { id: "admin-a", roles: ["admin", "author"], admin: true });
    assert.deepEqual(await rolesStockes(client, "admin-a"), ["admin", "author"]);
    assert.deepEqual(await depot.definirRoles("admin-a", []), { id: "admin-a", roles: ["admin"], admin: true });
    assert.deepEqual(await rolesStockes(client, "admin-a"), ["admin"]);
    assert.equal(await depot.estAdministrateur("admin-a"), true);
  });
});

test("the deletion of an account deletes its roles in the same statement (cascade); an unknown account answers unknown", { skip: saut }, async () => {
  await avecBase(async (depot, client) => {
    await depot.creerCompte("comptes-supprime", ["agile_lead", "author", "reviewer"]);
    assert.equal(await depot.supprimerCompte("comptes-supprime"), "deleted");
    assert.equal(await existe(client, "comptes-supprime"), false);
    assert.deepEqual(await rolesStockes(client, "comptes-supprime"), []);
    assert.equal(await depot.supprimerCompte("comptes-supprime"), "unknown");
    assert.equal(await depot.supprimerCompte("comptes-jamais-cree"), "unknown");
    assert.equal(await depot.supprimerCompte("Not A User; DROP TABLE users"), "unknown", "a malformed identifier never reaches the database");
  });
});

test("the deletion of the administrator is refused: the function answers admin_protected, and the trigger refuses a direct statement with ADMIN_PROTECTED", { skip: saut }, async () => {
  await avecBase(async (depot, client) => {
    assert.equal(await depot.supprimerCompte("admin-a"), "admin_protected");
    assert.equal(await existe(client, "admin-a"), true);
    assert.deepEqual(await rolesStockes(client, "admin-a"), ["admin"]);
    await assert.rejects(client.query("DELETE FROM mothra.users WHERE id = 'admin-a'"), (erreur: Error) => /ADMIN_PROTECTED/.test(erreur.message));
    assert.equal(await existe(client, "admin-a"), true);
    assert.deepEqual(await rolesStockes(client, "admin-a"), ["admin"]);
  });
});

test("the deletion of an account leaves the sheets, the frozen versions and the threshold history untouched, the copied identifier staying where it was", { skip: saut }, async () => {
  await avecBase(async (depot, client) => {
    await depot.creerCompte("comptes-auteur", ["author", "reviewer"]);
    const id = await depot.creer({ chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" }, createdBy: "comptes-auteur" });
    await depot.relire(id, "lead-b");
    const contenu: ContenuFige = { ...corpsSynthetique(), effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" }, managementQuestion: "predictability" };
    await depot.publier(id, { content: contenu, fingerprint: empreinte(contenu), publishedBy: "comptes-auteur" });
    await depot.ajouterSeuil({ code: "h5_band", value: 0.2, setOn: "2026-10-30", setBy: "comptes-auteur", setByRole: "author" });
    const avant = {
      fiches: (await client.query("SELECT id, created_by, reviewed_by, state FROM mothra.sheets ORDER BY id")).rows,
      versions: (await client.query("SELECT sheet_id, version, fingerprint, published_by FROM mothra.published_versions ORDER BY id")).rows,
      seuils: (await client.query("SELECT threshold_code, value::float8 AS value, set_by, set_by_role FROM mothra.threshold_history ORDER BY id")).rows,
    };
    assert.ok(avant.fiches.some((l) => (l as { created_by: string }).created_by === "comptes-auteur"));
    assert.equal(await depot.supprimerCompte("comptes-auteur"), "deleted");
    const apres = {
      fiches: (await client.query("SELECT id, created_by, reviewed_by, state FROM mothra.sheets ORDER BY id")).rows,
      versions: (await client.query("SELECT sheet_id, version, fingerprint, published_by FROM mothra.published_versions ORDER BY id")).rows,
      seuils: (await client.query("SELECT threshold_code, value::float8 AS value, set_by, set_by_role FROM mothra.threshold_history ORDER BY id")).rows,
    };
    assert.deepEqual(apres, avant);
  });
});

test("the accounts are listed in the neutral order of the identifier (the code units), with their roles and the admin flag", { skip: saut }, async () => {
  await avecBase(async (depot) => {
    for (const id of ["comptes-z", "comptes_a", "comptes-a"]) await depot.creerCompte(id, ["reviewer"]);
    const comptes = await depot.listerComptes();
    const ids = comptes.map((c) => c.id);
    assert.deepEqual(ids, [...ids].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0)), "the order is the one of the code units, whatever the collation of the database");
    // The hyphen (0x2d) sorts before the underscore (0x5f): a locale collation that ignores punctuation would put "comptes_a" before "comptes-z".
    assert.deepEqual(ids.filter((i) => ["comptes-a", "comptes-z", "comptes_a"].includes(i)), ["comptes-a", "comptes-z", "comptes_a"]);
    const proprietaire = comptes.find((c) => c.id === "admin-a");
    assert.deepEqual(proprietaire, { id: "admin-a", roles: ["admin"], admin: true });
    const lead = comptes.find((c) => c.id === "lead-a");
    assert.deepEqual(lead, { id: "lead-a", roles: ["agile_lead", "author"], admin: false });
  });
});
