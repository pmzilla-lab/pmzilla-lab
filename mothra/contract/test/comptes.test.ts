// Task 9.1 of the local accounts of Mothra (#714, design L8): the schemas of the account bodies and answers, and the shape judge of an identifier
// (an e-mail address or a ticket key), in the contract so that the server and, later, the front read the same definitions. Invented identifiers only.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { TSchema } from "typebox";
import Value from "typebox/value";

import {
  MOTIF_IDENTIFIANT_COMPTE,
  SchemaChangementRoles,
  SchemaCompte,
  SchemaCompteSupprime,
  SchemaCreationCompte,
  SchemaListeComptes,
  identifiantRefuseParLaForme,
} from "../src/comptes.ts";

const valide = (schema: TSchema, valeur: unknown): boolean => Value.Check(schema, valeur);

test("a creation body holds an identifier of the pattern of mothra.users and grantable roles, nothing else", () => {
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: ["reviewer"] }), true);
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: [] }), true, "a user without a role is a valid, suspended account");
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: ["agile_lead", "management", "author", "reviewer"] }), true, "management passes the model (L8)");
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: ["admin"] }), false, "admin is never granted through a route");
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: ["root"] }), false);
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: ["author", "author"] }), false, "no duplicate role");
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c", roles: ["author"], admin: true }), false, "no undeclared field");
  assert.equal(valide(SchemaCreationCompte, { id: "lead-c" }), false);
  assert.equal(valide(SchemaCreationCompte, { roles: [] }), false);
  for (const id of ["Lead-C", "-lead", "_lead", "lead.c", "lead c", "", "a".repeat(65)]) {
    assert.equal(valide(SchemaCreationCompte, { id, roles: [] }), false, `identifier ${JSON.stringify(id)}`);
  }
  assert.equal(valide(SchemaCreationCompte, { id: "a".repeat(64), roles: [] }), true);
});

test("a role change holds the grantable roles only", () => {
  assert.equal(valide(SchemaChangementRoles, { roles: ["agile_lead", "author"] }), true);
  assert.equal(valide(SchemaChangementRoles, { roles: [] }), true);
  assert.equal(valide(SchemaChangementRoles, { roles: ["admin"] }), false);
  assert.equal(valide(SchemaChangementRoles, { roles: ["author", "author"] }), false);
  assert.equal(valide(SchemaChangementRoles, { roles: ["author"], id: "lead-c" }), false);
  assert.equal(valide(SchemaChangementRoles, {}), false);
});

test("an account is { id, roles, admin } and nothing else; the roles may hold admin", () => {
  assert.equal(valide(SchemaCompte, { id: "admin-a", roles: ["admin", "author"], admin: true }), true);
  assert.equal(valide(SchemaCompte, { id: "lead-a", roles: [], admin: false }), true);
  assert.equal(valide(SchemaCompte, { id: "lead-a", roles: [], admin: false, createdAt: "2026-11-24" }), false, "no field beyond id, roles and admin");
  assert.equal(valide(SchemaCompte, { id: "lead-a", roles: ["boss"], admin: false }), false);
  assert.equal(valide(SchemaListeComptes, { accounts: [{ id: "lead-a", roles: ["author"], admin: false }] }), true);
  assert.equal(valide(SchemaListeComptes, { accounts: [] }), true);
  assert.equal(valide(SchemaCompteSupprime, { deleted: true }), true);
  assert.equal(valide(SchemaCompteSupprime, { deleted: false }), false);
});

test("the identifier pattern is the one of mothra.users", () => {
  const motif = new RegExp(`^${MOTIF_IDENTIFIANT_COMPTE}$`);
  assert.equal(motif.test("lead-a"), true);
  assert.equal(motif.test("0-zero"), true);
  assert.equal(motif.test("Lead-A"), false);
  assert.equal(motif.test("-lead"), false);
  assert.equal(motif.test("a".repeat(65)), false);
});

test("the shape judge refuses the shape of a ticket key or of an e-mail address, as the bootstrap tool does", () => {
  for (const identifiant of ["lead-12", "proj-1234", "abc_d-4", "x1-22", "team-proj-12", "proj-1a", "a@b.fr", "lead@x"]) {
    assert.equal(identifiantRefuseParLaForme(identifiant), true, identifiant);
  }
  for (const identifiant of ["lead-a1", "a-b", "admin-a", "12-34", "lead_1", "a", "xq-lead"]) {
    assert.equal(identifiantRefuseParLaForme(identifiant), false, identifiant);
  }
});
