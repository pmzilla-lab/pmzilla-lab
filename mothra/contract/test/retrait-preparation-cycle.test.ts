// Removal of the preparation of a cycle: the contract package (change mothra-cycle-preparation-removal, tasks 3.1 and 3.2, design D1 and D6; R-20261205-02, R-20261205-05).
// It states the ABSENCE of what leaves (the module cycle-preparation, its subpath, its re-exports, `totalDesCellules`, `RefusMasquageCycle`, the include of the coverage
// floors, the server test of the three refused views) and the PRESENCE of what stays (`RefusVueFermee` with its code, reason and message, `totalDePlage`,
// `partDeDebitEnCorrection`, the base class kept non-exported). Red before task 3.2, except the "stays" tests, which are green before and after (task 3.1).
// Synthetic only: no real data, no database. Removal: permanent while the contract package exists.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";

import * as contrat from "../src/index.ts";
import { PLANCHER, cellule, partDeDebitEnCorrection, totalDePlage } from "../src/index.ts";
import { RefusVueFermee } from "../src/masquage-vues-refusees.ts";

const lire = (relatif: string): string => readFileSync(new URL(relatif, import.meta.url), "utf8");
const existe = (relatif: string): boolean => existsSync(new URL(relatif, import.meta.url));

// ---- what stays: green before and after (task 3.1) -----------------------------------------------------------------------------------
test("RefusVueFermee keeps its code, its reason and its message, and is an Error", () => {
  const erreur = new RefusVueFermee();
  assert.equal(erreur.code, "MASKING_REFUSED");
  assert.equal(erreur.reason, "masking_not_guaranteed");
  assert.equal(erreur.message, "MASKING_REFUSED: masking_not_guaranteed");
  assert.equal(erreur.name, "RefusVueFermee");
  assert.ok(erreur instanceof Error);
});

test("the package entry still exports RefusVueFermee, totalDePlage and partDeDebitEnCorrection, unchanged", () => {
  assert.equal(contrat.RefusVueFermee, RefusVueFermee);
  const trois = [{ period: "2026-Q1", count: cellule(10, PLANCHER) }];
  assert.deepEqual(totalDePlage(trois, "2026-Q1", "2026-Q1"), cellule(10, PLANCHER));
  assert.deepEqual(partDeDebitEnCorrection(cellule(10, PLANCHER), cellule(30, PLANCHER)), { state: "value", value: 25 });
});

// ---- what leaves: red before task 3.2 ------------------------------------------------------------------------------------------------
test("the module cycle-preparation and its subpath are gone", () => {
  assert.equal(existe("../src/cycle-preparation/"), false);
  const paquet = JSON.parse(lire("../package.json")) as { exports: Record<string, string> };
  assert.equal("./cycle-preparation" in paquet.exports, false);
  assert.equal(Object.values(paquet.exports).some((chemin) => chemin.includes("cycle-preparation")), false);
});

test("the package entry no longer re-exports the page, the cycle names or totalDesCellules", () => {
  const source = lire("../src/index.ts");
  for (const nom of ["cycle-preparation", "totalDesCellules", "RefusMasquageCycle", "VUES_CYCLE", "SchemaReponseCyclePreparation", "cadrerSelonMapping", "choisirCycle"]) {
    assert.equal(source.includes(nom), false, nom);
  }
  const exports = contrat as Record<string, unknown>;
  for (const nom of ["totalDesCellules", "RefusMasquageCycle", "VUES_CYCLE", "cellulesCyclePlancher", "verifierPorteeDomaine", "MOTIF_CLE_CYCLE"]) {
    assert.equal(nom in exports, false, nom);
  }
});

test("no source of the package names the removed module or the removed rule", () => {
  for (const fichier of ["masquage-totaux.ts", "masquage-totaux-pur.ts", "masquage-vues-refusees.ts", "chargeur.ts", "plancher.ts"]) {
    const source = lire(`../src/${fichier}`);
    assert.equal(source.includes("cycle-preparation"), false, fichier);
    assert.equal(source.includes("totalDesCellules"), false, fichier);
    assert.equal(source.includes("RefusMasquageCycle"), false, fichier);
  }
});

test("the base class of RefusVueFermee is the non-exported RefusMasquage of masquage-vues-refusees.ts, with the same fields", () => {
  const source = lire("../src/masquage-vues-refusees.ts");
  assert.match(source, /^class RefusMasquage extends Error \{/m);
  assert.doesNotMatch(source, /export class RefusMasquage\b/);
  assert.match(source, /class RefusVueFermee extends RefusMasquage\b/);
  const erreur = new RefusVueFermee();
  assert.equal(Object.getPrototypeOf(RefusVueFermee).name, "RefusMasquage");
  // « the same fields » : code et reason ; `name` (forme Error) est posé par le constructeur, avant comme après le retrait (RefusVueFermee fixait déjà this.name).
  assert.equal(erreur.code, "MASKING_REFUSED");
  assert.equal(erreur.reason, "masking_not_guaranteed");
  assert.equal(erreur.message, "MASKING_REFUSED: masking_not_guaranteed");
  assert.deepEqual(Object.keys(erreur).sort(), ["code", "name", "reason"]);
});

test("the coverage floors no longer include the removed module", () => {
  const planchers = readFileSync(new URL("../../outils/planchers-couverture.json", import.meta.url), "utf8");
  assert.equal(planchers.includes("cycle-preparation"), false);
  assert.equal(planchers.includes("src/*.ts"), true);
});

test("the tests of the removed page are gone, and the server and front comments no longer cite it", () => {
  for (const fichier of ["cycle-preparation.test.ts", "cycle-preparation-fonctions.test.ts", "cycle-preparation-parite.test.ts", "cycle-preparation-plancher.test.ts"]) {
    assert.equal(existe(`./${fichier}`), false, fichier);
  }
  assert.equal(existe("../../server/test/vues-cycle-refusees.test.ts"), false);
  const totaux = lire("./masquage-totaux.test.ts");
  assert.equal(totaux.includes("totalDesCellules"), false);
  assert.equal(totaux.includes("cycle-preparation"), false);
  assert.equal(lire("../../front/test/habillage-donnees-reelles.test.ts").includes("preparation of a cycle"), false);
  assert.equal(readFileSync(new URL("../../../tests/e2e/filtres-panneaux.spec.ts", import.meta.url), "utf8").includes("preparation of a cycle"), false);
  assert.equal(existe("../../../tests/e2e/cycle-preparation.spec.ts"), false);
});
