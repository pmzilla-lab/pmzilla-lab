// The fingerprint end-to-end pass of 22/12: the context line of a conviction page is one element, so that the team scope ("Team <identifier>") could not be read
// on its own. The scope sits in its own element; the text of the whole line is unchanged. Synthetic sheet, opaque identifier, no name.
// Replaces: nothing. Removal: permanent while the context line holds the team scope.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ficheH1, IDENTIFIANT_OPAQUE } from "./fiches-h1.ts";
import { rendre } from "./rendu.ts";

test("the team scope of the context line is an element of its own, and the line keeps its whole text", () => {
  for (const langue of ["en", "fr"] as const) {
    const catalogue = catalogues[langue];
    const scope = catalogue["conviction.scope.team"].replace("{team}", IDENTIFIANT_OPAQUE);
    const html = rendre(h(FicheConviction, { fiche: ficheH1("confirmed") }), langue);
    const line = /<span class="fiche-contexte">(.*?<\/data>.*?)<\/span><\/div>/.exec(html)?.[1] ?? "";
    const own = /<span>([^<]*<data [^>]*>[^<]*<\/data>[^<]*)<\/span>/.exec(line)?.[1] ?? "";
    assert.equal(own.replace(/<[^>]*>/g, ""), scope, langue + ": scope element");
    const whole = line.replace(/<[^>]*>/g, "");
    assert.ok(whole.startsWith(scope + " · "), langue + ": the line still starts with the scope: " + whole);
  }
});
