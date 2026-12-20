// Task 5.2 (mothra-pmzilla-identity, design I5 and I6): Silhouette, MotifBarres and BandeauMarque, each in its states, decorative parts
// `aria-hidden`, no landmark role on the band, no action in the band; and the catalogue shows them before any screen uses them.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import { genererCatalogue } from "../scripts/catalogue.ts";
import type { Jetons } from "../scripts/generer-jetons.ts";
import { BandeauMarque } from "../src/composants/BandeauMarque.ts";
import { MotifBarres } from "../src/composants/MotifBarres.ts";
import { Silhouette } from "../src/composants/Silhouette.ts";
import { BARRES, CORPS, OEIL, POINT } from "../src/composants/silhouetteGeometrie.ts";
import { catalogues } from "../src/i18n/langue.ts";

const FRONT = new URL("..", import.meta.url).pathname;

function rendre(element: ReturnType<typeof h>): string {
  return renderToStaticMarkup(h(IntlProvider, { locale: "en", messages: catalogues.en }, element));
}

test("the geometry module holds the five bars, the body, the eye and the dot, with no colour and no unit", () => {
  assert.equal(BARRES.length, 5);
  assert.ok(CORPS.startsWith("M") && OEIL.startsWith("M"));
  assert.ok(POINT.r > 0);
  const source = readFileSync(`${FRONT}src/composants/silhouetteGeometrie.ts`, "utf8");
  assert.doesNotMatch(source, /#[0-9A-Fa-f]{3,8}\b|\b\d+(?:px|rem|em)\b|rgb\(|hsl\(/);
});

test("the silhouette is an inline SVG, aria-hidden, with no text, drawn from the geometry module, in its two sizes and two places", () => {
  for (const taille of ["grande", "petite"] as const) {
    for (const lieu of ["bandeau", "colonne"] as const) {
      const html = rendre(h(Silhouette, { taille, lieu }));
      assert.match(html, /^<svg\b[^>]*aria-hidden="true"/, `${taille} ${lieu}`);
      assert.match(html, new RegExp(`class="[^"]*silhouette-${taille}`), `${taille} ${lieu}`);
      assert.match(html, new RegExp(`class="[^"]*silhouette-${lieu}`), `${taille} ${lieu}`);
      assert.doesNotMatch(html, /<text\b|<title\b|<desc\b|role=|style=|fill="#/, `${taille} ${lieu}`);
      assert.equal((html.match(/<rect\b/g) ?? []).length, BARRES.length);
      assert.ok(html.includes(`d="${CORPS}"`) && html.includes(`d="${OEIL}"`));
    }
  }
});

test("the section motif is five decorative bars, aria-hidden, never carrying a text", () => {
  const html = rendre(h(MotifBarres));
  assert.match(html, /^<svg\b[^>]*aria-hidden="true"/);
  assert.equal((html.match(/<rect\b/g) ?? []).length, 5);
  assert.doesNotMatch(html, /<text\b|<title\b|role=|style=/);
});

test("the brand band holds the page h1, no landmark role, no action, the silhouette aria-hidden, in each of its states", () => {
  for (const taille of ["accueil", "petit"] as const) {
    for (const famille of ["heading", "display"] as const) {
      for (const secondaire of [undefined, "Secondary text"]) {
        const html = rendre(h(BandeauMarque, { titre: "The title", famille, taille, texteSecondaire: secondaire }));
        const etat = `${taille} ${famille} ${secondaire ?? "sans texte"}`;
        assert.match(html, /^<div class="bandeau-marque bandeau-(?:accueil|petit)"/, etat);
        assert.doesNotMatch(html, /role=|<header|<banner|<button|<a\b/, etat);
        assert.equal((html.match(/<h1\b/g) ?? []).length, 1, etat);
        assert.match(html, new RegExp(`<h1 class="[^"]*bandeau-titre-${famille}[^"]*">The title</h1>`), etat);
        assert.equal(html.includes("bandeau-secondaire"), secondaire !== undefined, etat);
        assert.match(html, new RegExp(`<svg\\b[^>]*aria-hidden="true"[^>]*class="[^"]*${taille === "accueil" ? "mascotte" : "silhouette-petite"}`), etat); // I14: the Mascot replaces the large silhouette in the home band
      }
    }
  }
});

test("the catalogue shows the three components in all their states before any screen uses them", () => {
  const source = JSON.parse(readFileSync(`${FRONT}src/styles/tokens.json`, "utf8")) as Jetons;
  const page = genererCatalogue(source, "");
  for (const titre of ["Silhouette", "Section motif", "Brand band"]) assert.ok(page.includes(titre), titre);
  assert.ok(page.includes("bandeau-accueil") && page.includes("bandeau-petit"));
  assert.ok(page.includes("bandeau-titre-display") && page.includes("bandeau-titre-heading"));
  assert.ok(page.includes("bandeau-secondaire"));
  assert.ok(page.includes("silhouette-grande") && page.includes("silhouette-petite"));
  assert.ok(page.includes("silhouette-bandeau") && page.includes("silhouette-colonne"));
});
