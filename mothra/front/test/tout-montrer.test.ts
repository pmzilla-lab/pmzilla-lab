// masking-optional D3 and D7: small counts are shown, "no data" is its own state, the banner of real data says nothing of masking.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { CelluleDeTableau } from "../src/composants/Cellule.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre, texte } from "./rendu.ts";

test("counts of 0, 1 and 4 are shown as numbers", () => {
  for (const value of [0, 1, 4]) {
    const html = rendre(h(CelluleDeTableau, { valeur: { state: "value", value } }), "en");
    assert.ok(html.includes('data-state="value"'));
    assert.equal(texte(html), String(value));
  }
});

test("no_data is shown with its label in both languages, never as a number or as masked", () => {
  for (const [langue, libelle] of [["fr", "pas de donnée"], ["en", "no data"]] as const) {
    const html = rendre(h(CelluleDeTableau, { valeur: { state: "no_data" } as never }), langue);
    assert.ok(html.includes('data-state="no_data"'), html);
    assert.equal(texte(html), libelle);
  }
});

test("banner.real replaces banner.realReduced, and access.keyRequired exists in both languages", () => {
  const fr = catalogues.fr as Record<string, string>;
  const en = catalogues.en as Record<string, string>;
  assert.equal(fr["banner.real"], "Données réelles.");
  assert.equal(en["banner.real"], "Real data.");
  assert.equal(fr["banner.realReduced"], undefined);
  assert.equal(en["banner.realReduced"], undefined);
  assert.equal(fr["access.keyRequired"], "Ouvrez l'adresse affichée dans le Terminal au démarrage.");
  assert.equal(en["access.keyRequired"], "Open the address shown in the Terminal at start-up.");
});
