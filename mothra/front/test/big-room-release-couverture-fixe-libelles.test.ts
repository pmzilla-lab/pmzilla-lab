// Change mothra-bigroom-release-product-fixed (reserve#358), design "Exit codes, messages and labels": the label of the new refusal code, exact texts, in both
// catalogues. Written first by the tester agent, without reading the code. Level U. The answer 422 RELEASE_COVERAGE_FIXED is shown to the organiser by this
// label (WCAG 2.2 AA, 3.3.1: the error is described in text, in the language of the page); the generic coverage of the labels of the module is in
// big-room-libelles.test.ts (every code of the list has its label, key parity).
import assert from "node:assert/strict";
import { test } from "node:test";

import { catalogues } from "../src/i18n/langue.ts";

test("bigRoom.error.RELEASE_COVERAGE_FIXED holds the exact English and French texts of the design", () => {
  assert.equal(catalogues.en["bigRoom.error.RELEASE_COVERAGE_FIXED"], "The product and value streams of a release cannot be changed.");
  assert.equal(catalogues.fr["bigRoom.error.RELEASE_COVERAGE_FIXED"], "Le produit et les value streams d’une release ne se changent pas.");
});
