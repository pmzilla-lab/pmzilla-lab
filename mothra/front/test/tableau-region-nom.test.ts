// R-20261214-06 (WCAG 2.2 AA, 4.1.2) : le conteneur défilant des tableaux (tabindex=0) est un repère role="region" nommé par le catalogue.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { Tableau } from "../src/composants/Tableau.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

test("le libellé table.region existe, non vide, dans les deux langues", () => {
  for (const langue of ["en", "fr"] as const) {
    const libelle = (catalogues[langue] as Record<string, string>)["table.region"];
    assert.equal(typeof libelle, "string", `table.region absent (${langue})`);
    assert.ok(libelle.trim().length > 0);
  }
});

test("le conteneur défilant porte role=region et le libellé de sa langue", () => {
  for (const langue of ["en", "fr"] as const) {
    const libelle = (catalogues[langue] as Record<string, string>)["table.region"];
    const html = rendre(h(Tableau, { colonnes: ["team"], lignes: [{ team: "team-a" }], seuil: 5 }), langue);
    const ouverture = /<div\b[^>]*class="tableau-conteneur"[^>]*>/.exec(html)?.[0] ?? "";
    assert.match(ouverture, /role="region"/);
    assert.ok(ouverture.includes(`aria-label="${libelle}"`), `aria-label attendu (${langue}) : ${ouverture}`);
  }
});
