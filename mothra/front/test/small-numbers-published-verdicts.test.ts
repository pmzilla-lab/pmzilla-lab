// Acceptance test of masking-published-verdicts (R-1119), "The page that turns masking on says when published verdicts are hidden",
// written before the code by the tester agent. The sentences are those of the spec, written here, not read from the catalogue.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { smallNumbersOptions } from "../src/api/smallNumbers.ts";
import { PageSmallNumbers } from "../src/pages/PageSmallNumbers.ts";
import { rendre, texte } from "./rendu.ts";

const SENTENCE = {
  fr: "Activer le masquage, ou augmenter ce nombre, cache aussi le verdict d'une fiche déjà publiée quand un de ses chiffres est masqué. Les textes écrits sur la fiche restent visibles.",
  en: "Turning masking on, or raising this number, also hides the verdict of a sheet already published when one of its figures is masked. The texts written on the sheet stay visible.",
} as const;
const FORMER = { fr: "gardent leur verdict visible", en: "keep their verdict visible" } as const;

for (const lang of ["fr", "en"] as const) {
  for (const enabled of [false, true]) {
    test("Sentence before the control, " + lang + ", masking " + (enabled ? "on" : "off"), async () => {
      const source = { lire: async () => ({ enabled, threshold: 5 }), enregistrer: async () => ({ ok: true }) } as never;
      const client = new QueryClient();
      await client.prefetchQuery(smallNumbersOptions((source as { lire: never }).lire));
      const html = rendre(h(QueryClientProvider, { client }, h(PageSmallNumbers, { source })), lang).replaceAll("&#x27;", "'");
      assert.match(html, /<input\b/, "control rendered");
      assert.ok(texte(html).includes(SENTENCE[lang]), "sentence");
      assert.ok(!texte(html).includes(FORMER[lang]), "the former sentence is gone");
      assert.ok(html.indexOf(SENTENCE[lang]) < html.search(/<input\b/), "before the control");
    });
  }
}
