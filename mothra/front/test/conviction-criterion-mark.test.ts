// Unit test: the mark of the verdict is separated from the rule text in the text itself, not by the CSS margin alone (R-20261221-79).
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { criterionOfSheet } from "@mothra/contract";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const history = [
  { code: "h1_lower", value: 1.5, setOn: "2026-10-27" },
  { code: "h1_upper", value: 3, setOn: "2026-10-27" },
  { code: "sample_median_min_items", value: 10, setOn: "2026-10-27" },
  { code: "sample_p85_min_items", value: 20, setOn: "2026-10-27" },
];

test("a blank separates the met rule from its mark, in both languages, for confirmed and refuted", () => {
  for (const verdict of ["confirmed", "refuted"] as const) {
    const sheet = { ...ficheH1(verdict), criterion: criterionOfSheet("lead_cycle_h1", history, null) } as unknown as ReponseFiche;
    for (const langue of ["en", "fr"] as const) {
      const mark = catalogues[langue]["conviction.criterion.met"]!;
      const rendered = texte(rendre(h(FicheConviction, { fiche: sheet }), langue)).replaceAll("&#x27;", "'");
      const at = rendered.indexOf(mark);
      assert.ok(at > 0, verdict + " " + langue + " : the mark is shown");
      assert.match(rendered.charAt(at - 1), /\s/, verdict + " " + langue + " : a blank before the mark");
    }
  }
});
