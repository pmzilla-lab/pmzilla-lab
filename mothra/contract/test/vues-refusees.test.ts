// Task 15.4a of the refusal of the closed views (design V1, V2, V4; R-20261123-26, R-20261123-29 G1 and G2, R-20261124-20): the pure function that
// decides whether a view is closed, the loader of the list, its schema and its default path. The list used for the cases of the function is
// invented here (no view of the real file is copied); the real file is read only to prove the loader, the schema and the default path.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import Value from "typebox/value";

import {
  CHEMIN_VUES_REFUSEES,
  RefusContrat,
  RefusVueFermee,
  SchemaVuesRefusees,
  chargerListeVuesRefusees,
  lireListeVuesRefusees,
  vueFermee,
} from "../src/index.ts";
import type { ListeVuesRefusees } from "../src/index.ts";
import { genererSchemasDesListes } from "../src/generer.ts";

const FICHIER_REEL = new URL("../../../contrats/vues-refusees.json", import.meta.url);

const LISTE: ListeVuesRefusees = {
  version: 1,
  refused: [
    { view: "v_inventee_a", cause: "d2", decisions: ["R-20260101-1"], signature: ["alpha", "beta"] },
    { view: "v_inventee_b", cause: "t3", decisions: ["R-20260101-2"], signature: ["alpha", "gamma"], signatureExclusions: ["equipe"] },
  ],
  migrationGuard: [{ view: "v_gardee", schema: "flow" }],
};

const vue = (name: string, colonnes: string[]) => ({ name, schema: "flow", roleKind: "flow", countColumns: colonnes.slice(0, 1), plainColumns: colonnes.slice(1) });

function codeDe(texte: string): string | undefined {
  try {
    lireListeVuesRefusees(texte);
    return undefined;
  } catch (erreur) {
    if (erreur instanceof RefusContrat) return erreur.code;
    throw erreur;
  }
}

test("a view is closed by its name on real data, whatever its columns", () => {
  assert.equal(vueFermee(LISTE, vue("v_inventee_a", ["autre"]), "real"), true);
  assert.equal(vueFermee(LISTE, vue("v_inventee_b", ["autre"]), "real"), true);
});

test("a view under another name is closed when its columns hold every column of a signature", () => {
  assert.equal(vueFermee(LISTE, vue("v_autre_nom", ["alpha", "beta", "delta"]), "real"), true);
});

test("a view that holds only part of a signature, or a column of its exclusions, is not closed by its columns", () => {
  assert.equal(vueFermee(LISTE, vue("v_autre_nom", ["alpha", "delta"]), "real"), false);
  assert.equal(vueFermee(LISTE, vue("v_autre_nom", ["alpha", "gamma", "equipe"]), "real"), false);
  assert.equal(vueFermee(LISTE, vue("v_autre_nom", ["alpha", "gamma"]), "real"), true);
});

test("the maskable columns count in the signature of a view", () => {
  assert.equal(vueFermee(LISTE, { ...vue("v_autre_nom", ["alpha", "delta"]), maskableColumns: ["beta"] }, "real"), true);
});

test("a view of the guard of the migrations is closed by its name (G2)", () => {
  assert.equal(vueFermee(LISTE, vue("v_gardee", ["rien"]), "real"), true);
});

test("a served view is open on real data", () => {
  assert.equal(vueFermee(LISTE, vue("v_servie", ["tickets", "team"]), "real"), false);
});

test("on the synthetic dataset no view is closed (G1)", () => {
  for (const nom of ["v_inventee_a", "v_inventee_b", "v_gardee", "v_servie"]) {
    assert.equal(vueFermee(LISTE, vue(nom, ["alpha", "beta"]), "synthetic"), false, nom);
  }
});

test("a dataset value other than synthetic is read as real (G1)", () => {
  for (const jeu of ["real", "Synthetic", "synthetique", "", undefined]) {
    assert.equal(vueFermee(LISTE, vue("v_inventee_a", ["alpha"]), jeu), true, String(jeu));
  }
});

test("without a list every view is closed, the synthetic dataset included (fail closed)", () => {
  for (const jeu of ["real", "synthetic", undefined]) {
    assert.equal(vueFermee(undefined, vue("v_servie", ["tickets"]), jeu), true, String(jeu));
  }
});

test("the refusal error carries the code and the reason of CP5 and names no view", () => {
  const erreur = new RefusVueFermee();
  assert.equal(erreur.code, "MASKING_REFUSED");
  assert.equal(erreur.reason, "masking_not_guaranteed");
  assert.equal(erreur.message, "MASKING_REFUSED: masking_not_guaranteed");
});

test("the loader gives a valid list from its text and a refusal of the contract loader for every other case", () => {
  assert.deepEqual(lireListeVuesRefusees(JSON.stringify(LISTE)), LISTE);
  const mauvaises: Array<[string, unknown]> = [
    ["not JSON", "{ pas du json"],
    ["unknown key at the top", { ...LISTE, extra: 1 }],
    ["unknown key in an entry", { ...LISTE, refused: [{ ...LISTE.refused[0], extra: 1 }] }],
    ["duplicate view in refused", { ...LISTE, refused: [LISTE.refused[0], LISTE.refused[0]] }],
    ["duplicate view in the guard", { ...LISTE, migrationGuard: [LISTE.migrationGuard[0], LISTE.migrationGuard[0]] }],
    ["empty signature", { ...LISTE, refused: [{ ...LISTE.refused[0], signature: [] }] }],
    ["view that is not an identifier", { ...LISTE, refused: [{ ...LISTE.refused[0], view: "V Inventee" }] }],
    ["column that is not an identifier", { ...LISTE, refused: [{ ...LISTE.refused[0], signature: ["a-b"] }] }],
    ["cause outside the closed list", { ...LISTE, refused: [{ ...LISTE.refused[0], cause: "x" }] }],
    ["schema outside the closed list", { ...LISTE, migrationGuard: [{ view: "v_gardee", schema: "autre" }] }],
    ["version other than 1", { ...LISTE, version: 2 }],
    ["missing key", { version: 1, refused: [] }],
  ];
  for (const [nom, valeur] of mauvaises) {
    assert.equal(codeDe(typeof valeur === "string" ? valeur : JSON.stringify(valeur)), "CONTRACT_INVALID", nom);
  }
});

test("the cause t13 (leak T13, R-20261126-118) is admitted, and a cause that only starts like it is not", () => {
  const avec = (cause: string) => ({ ...LISTE, refused: [{ ...LISTE.refused[0], cause }] });
  assert.deepEqual(lireListeVuesRefusees(JSON.stringify(avec("t13"))), avec("t13"));
  for (const cause of ["t1", "t130", "t13x", "T13"]) assert.equal(codeDe(JSON.stringify(avec(cause))), "CONTRACT_INVALID", cause);
});

test("a missing file is CONTRACT_MISSING, a folder or an unreadable path CONTRACT_INVALID, and the refusal names no path", () => {
  for (const [chemin, code] of [
    [new URL("./fichier-qui-n-existe-pas.json", import.meta.url), "CONTRACT_MISSING"],
    [new URL("./", import.meta.url), "CONTRACT_INVALID"],
  ] as const) {
    try {
      chargerListeVuesRefusees(chemin);
      assert.fail("a refusal was expected");
    } catch (erreur) {
      assert.ok(erreur instanceof RefusContrat);
      assert.equal(erreur.code, code);
      assert.equal(erreur.message.includes("fichier-qui-n-existe-pas"), false);
    }
  }
});

test("the loader gives the raw content of the file of contrats/ (V4)", () => {
  assert.deepEqual(chargerListeVuesRefusees(FICHIER_REEL), JSON.parse(readFileSync(FICHIER_REEL, "utf8")));
});

test("the default path resolves to contrats/vues-refusees.json at the root of the repository (V4)", () => {
  assert.equal(fileURLToPath(CHEMIN_VUES_REFUSEES), fileURLToPath(FICHIER_REEL));
  assert.deepEqual(chargerListeVuesRefusees(CHEMIN_VUES_REFUSEES), chargerListeVuesRefusees(FICHIER_REEL));
});

test("the real file validates against the schema, and the schema equals its published file", () => {
  assert.equal(Value.Check(SchemaVuesRefusees, JSON.parse(readFileSync(FICHIER_REEL, "utf8"))), true);
  const attendus = genererSchemasDesListes();
  assert.deepEqual(Object.keys(attendus), ["contrats/schemas/vues-refusees.schema.json"]);
  for (const [chemin, contenu] of Object.entries(attendus)) {
    assert.equal(readFileSync(new URL(`../../../${chemin}`, import.meta.url), "utf8"), contenu, chemin);
    assert.equal(contenu.includes("~"), false);
  }
});
