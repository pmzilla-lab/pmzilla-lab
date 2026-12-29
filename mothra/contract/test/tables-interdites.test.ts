// Audit #629, A-95 (R-20261109-20): the list of forbidden tables of the loader equals the tables of the flow and quality schemas created by the
// migrations, in both directions. Source: db/migrations; same expression as tests/flow_views/test_contrat_vues.py (RE_TABLE).
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";

import { RefusContrat, TABLES_INTERDITES, validerContrat } from "../src/chargeur.ts";
import { SchemaVues } from "../src/vues.ts";

const MIGRATIONS = new URL("../../../db/migrations/", import.meta.url);

// R-20261109-21 Q1 (a): the schemas of the list are the ones the contract allows (GENRE_DE_ROLE, vues.ts:7), read from its schema, not copied.
// If the contract ever allows another schema, the tables of that schema enter the comparison below and the test fails until the list holds them.
const MOTIF_SCHEMAS = (SchemaVues as unknown as { properties: { views: { items: { properties: { schema: { pattern: string } } } } } }).properties.views.items.properties
  .schema.pattern;
const SCHEMAS = (/^\^\(([a-z_|]+)\)\$$/.exec(MOTIF_SCHEMAS)?.[1] ?? "").split("|").filter((s) => s !== "");
const RE_TABLE = /CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\.(\w+)/gi;
// R-20261116-09 (closed list aligned with a removal, change mothra-cycle-preparation-removal): a table a later migration drops (flow.ref_cycles, 0054) no longer exists.
const RE_TABLE_RETIREE = /DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?(\w+)\.(\w+)/gi;

function tablesDesMigrations(): Array<{ schema: string; nom: string }> {
  const trouvees: Array<{ schema: string; nom: string }> = [];
  for (const fichier of readdirSync(MIGRATIONS).filter((f) => f.endsWith(".sql")).sort()) {
    const sql = readFileSync(new URL(fichier, MIGRATIONS), "utf8").replace(/--[^\n]*/g, "");
    for (const m of sql.matchAll(RE_TABLE)) {
      const schema = m[1].toLowerCase();
      if (SCHEMAS.includes(schema)) trouvees.push({ schema, nom: m[2].toLowerCase() });
    }
    for (const m of sql.matchAll(RE_TABLE_RETIREE)) {
      const schema = m[1].toLowerCase();
      const nom = m[2].toLowerCase();
      const place = trouvees.findIndex((t) => t.schema === schema && t.nom === nom);
      if (place >= 0) trouvees.splice(place, 1);
    }
  }
  return trouvees;
}

test("the schemas compared are those a view can be read from, flow, flow_app and quality (read from its schema, so a widening shows here)", () => {
  assert.deepEqual([...SCHEMAS].sort(), ["flow", "flow_app", "quality"], `motif du contrat : ${MOTIF_SCHEMAS} ; la liste du chargeur doit couvrir les tables de tout schéma permis`);
});

test("the migrations are read: at least 40 tables, from both schemas (an empty path must not give a green test)", () => {
  const tables = tablesDesMigrations();
  assert.ok(tables.length >= 40, `tables extraites : ${tables.length}`);
  assert.ok(tables.some((t) => t.schema === "flow"));
  assert.ok(tables.some((t) => t.schema === "quality"));
});

// masking-optional D1: flow_app holds unmasked views only, never a table.
test("no migration creates a table in flow_app", () => {
  assert.deepEqual(tablesDesMigrations().filter((t) => t.schema === "flow_app"), []);
});

test("the forbidden tables of the loader are the tables of the migrations, in both directions", () => {
  const attendues = [...new Set(tablesDesMigrations().map((t) => t.nom))].sort();
  const listees = [...TABLES_INTERDITES].sort();
  const manquantes = attendues.filter((n) => !TABLES_INTERDITES.has(n));
  const enTrop = listees.filter((n) => !attendues.includes(n));
  assert.deepEqual({ manquantes, enTrop }, { manquantes: [], enTrop: [] }, "liste du chargeur et migrations d'accord");
});

test("a contract whose view bears the name of a table is refused", () => {
  // Witness: the same shape of contract with a name that is no table is accepted, so the refusals below come from the name of the table.
  assert.doesNotThrow(() =>
    validerContrat({ views: [{ name: "v_temoin", schema: "flow", roleKind: "flow", countColumns: ["tickets"], plainColumns: ["team"] }] }),
  );
  // A table name is refused as well when the contract declares it read from flow_app.
  const enApplication = tablesDesMigrations().filter((t) => t.schema === "flow").map((t) => ({ nom: t.nom, schema: "flow_app", roleKind: "flow" }));
  for (const { schema, nom, roleKind } of [...tablesDesMigrations().map((t) => ({ ...t, roleKind: t.schema })), ...enApplication]) {
    const contrat = { views: [{ name: nom, schema, roleKind, countColumns: ["tickets"], plainColumns: ["team"] }] };
    try {
      validerContrat(contrat);
      assert.fail(`accepté : ${schema}.${nom}`);
    } catch (erreur) {
      assert.ok(erreur instanceof RefusContrat, `${schema}.${nom}`);
      assert.equal(erreur.code, "CONTRACT_INVALID", `${schema}.${nom}`);
    }
  }
});
