// R-1109 task 4.3, scenario "Mention on a threshold outside the criterion": the block Hypothesis tested follows the thresholds of its own criterion
// only. Written by the tester after the code, not run at writing. Invented values.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { criterionOfSheet } from "@mothra/contract";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const FIRST_READ = "2026-10-30";
const BEFORE = "2026-10-27";
const AFTER = "2026-11-05";
const criterionCodes: Array<[string, number]> = [["h1_lower", 1.5], ["h1_upper", 3], ["sample_median_min_items", 10], ["sample_p85_min_items", 20]];

// The threshold carrying the mention is the only one with one; the criterion is computed by the contract from the same history.
function screen(code: string, value: number, mention: object, langue: Langue): string {
  const history = [...criterionCodes.filter(([c]) => c !== code).map(([c, v]) => ({ code: c, value: v, setOn: BEFORE })), { code, value, setOn: AFTER }];
  const base = ficheH1("confirmed");
  const thresholds = history.map((t) => ({ code: t.code, value: t.value, fixedOn: t.setOn, fixedBy: "author_alone" as const, ...(t.code === code ? mention : {}) }));
  const sheet = { ...base, method: { ...base.method, thresholds }, criterion: criterionOfSheet("lead_cycle_h1", history, FIRST_READ) } as unknown as ReponseFiche;
  return texte(rendre(h(FicheConviction, { fiche: sheet, methodeOuverte: true }), langue)).replaceAll("&#x27;", "'");
}

const MENTIONS: Array<[string, object, string]> = [
  ["first set after reading", { firstSetAfterReading: { firstSetOn: AFTER } }, "fiche.thresholdFirstSetAfterReadingLine"],
  ["modified after reading", { modifiedAfterReading: { formerValue: 20, formerDate: BEFORE } }, "fiche.thresholdModifiedLine"],
];
// The text of a line before its first value.
const start = (langue: Langue, key: string) => (catalogues[langue] as Record<string, string>)[key]!.split(/[{:,]/)[0]!.trim();

for (const [name, mention, line] of MENTIONS) {
  test("a threshold outside the criterion " + name + " shows its mention on the method face and none in the block", () => {
    for (const langue of ["en", "fr"] as const) {
      const html = screen("unplanned_share_max", 25, mention, langue);
      assert.ok(html.includes(start(langue, line)), "the method face carries the mention, " + langue);
      assert.ok(!html.includes(catalogues[langue]["conviction.criterion.setAfterReading"]!), "the block says nothing, " + langue);
    }
  });

  test("control: a threshold of the criterion " + name + " raises the mention of the block", () => {
    for (const langue of ["en", "fr"] as const) {
      const html = screen("h1_upper", 3, mention, langue);
      assert.ok(html.includes(catalogues[langue]["conviction.criterion.setAfterReading"]!), langue);
    }
  });
}
