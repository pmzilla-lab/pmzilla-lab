// R-1109 task 2.1, scenario "The sheet says why it cannot be confirmed": the sentence of no_adopted_threshold sits under the unplanned-work
// explanation and under neither of the two others. Written by the tester after the code, not run at writing. Invented values.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { Fiche } from "../src/composants/Fiche.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { rendre, texte } from "./rendu.ts";

test("only the explanation without a threshold carries the sentence, in French and in English", () => {
  const sheet = ficheSimulee({
    verdictReasons: [{ explanation: "unplanned_work", state: "not_ruled_out", reason: "no_adopted_threshold" }],
    explanations: [
      { name: "unplanned_work", state: "not_ruled_out", reason: "no_adopted_threshold" },
      { name: "capacity", state: "ruled_out" },
      { name: "dependencies", state: "ruled_out" },
    ],
  } as never);
  for (const langue of ["en", "fr"] as const) {
    const sentence = catalogues[langue]["fiche.reason.no_adopted_threshold"]!;
    const html = rendre(h(Fiche, { fiche: sheet }), langue);
    const rows = [...html.matchAll(/<li [^>]*data-explication="([a-z_]+)"[^>]*>(.*?)<\/li>/g)].map((m) => [m[1], texte(m[2]!).replaceAll("&#x27;", "'").includes(sentence)]);
    assert.deepEqual(rows, [["unplanned_work", true], ["capacity", false], ["dependencies", false]], langue);
  }
});
