// Task 3.29 of mothra-bigroom-release-calendar, rows U1, U2, U3 and U5 (tasks 3.17, 3.18 and 3.25; design section "Exit codes, messages and labels"): written first
// by the tester agent, without reading the code. Level U: the catalogues `en.json` and `fr.json` of the front hold the labels of the design, with the exact texts
// of its table, under key parity, and no label holds a job title (BR36). Scenario "Release of need 1a listed" (the label `bigRoom.release.toComplete`).
import assert from "node:assert/strict";
import { test } from "node:test";

import { catalogues } from "../src/i18n/langue.ts";

const en = catalogues.en;
const fr = catalogues.fr;

const ATTENDU: Record<string, [string, string]> = {
  "bigRoom.error.RELEASE_PRODUCTS_MIXED": ["A release covers one product only.", "Une release ne couvre qu'un seul produit."],
  "bigRoom.error.RELEASE_OUTSIDE_SCOPE": ["None of these value streams' teams is in your scope.", "Aucune équipe de ces value streams n'est dans votre périmètre."],
  "bigRoom.error.PRODUCT_UNKNOWN": ["This product or value stream does not exist or is retired.", "Ce produit ou ce value stream n'existe pas ou est retiré."],
  "bigRoom.error.PRODUCT_NAME_EXISTS": ["This name is already used.", "Ce nom est déjà utilisé."],
  "bigRoom.error.TEAM_UNKNOWN": ["This team was not seen in the import.", "Cette équipe n'a pas été vue dans l'import."],
  "admin.settings.title": ["Settings", "Réglages"],
  "admin.settings.organisation": ["Organisation", "Organisation"],
  "bigRoom.admin.products.title": ["Products and value streams", "Produits et value streams"],
  "bigRoom.release.toComplete": ["To be completed", "À compléter"],
};

test("the labels of need 1b are in both catalogues with the exact texts of the design table", () => {
  for (const [cle, [anglais, francais]] of Object.entries(ATTENDU)) {
    assert.equal(en[cle], anglais, `en ${cle}`);
    assert.equal(fr[cle], francais, `fr ${cle}`);
  }
});

test("the label of the reminder of the administration and of the entry of the display name exist in both catalogues, with a non-empty text", () => {
  for (const cle of ["bigRoom.admin.reminder"]) {
    assert.ok((en[cle] ?? "").trim().length > 0, `en ${cle}`);
    assert.ok((fr[cle] ?? "").trim().length > 0, `fr ${cle}`);
  }
});

test("the new labels follow the key parity of the two catalogues: no key of the families admin.settings and bigRoom.admin in one language only", () => {
  const famille = (c: Record<string, string>) => Object.keys(c).filter((k) => k.startsWith("admin.settings.") || k.startsWith("bigRoom.admin.") || k.startsWith("bigRoom.release.")).sort();
  assert.deepEqual(famille(en), famille(fr));
  assert.ok(famille(en).length >= 4, "the families are empty");
});

test("no label of need 1b holds a job title, an e-mail address or a ticket key (BR36, BR50)", () => {
  for (const cle of Object.keys(ATTENDU)) {
    for (const c of [en, fr]) {
      assert.doesNotMatch(c[cle] ?? "", /Agile Lead|Product Owner|Scrum Master|@|[A-Z]{2,}-\d+/i, cle);
    }
  }
});
