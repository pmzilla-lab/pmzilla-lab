// Audit R-912, S1: a written text longer than the maximum is refused on its length, before the e-mail pattern reads it
// (that pattern costs the square of the length). Synthetic texts only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { TEXTE_LONGUEUR_MAX, verifierTexteEcrit } from "../src/texte.ts";

test("an over-long text holding an e-mail address is refused as too long, the pattern not being run on it", () => {
  const text = `${"a".repeat(TEXTE_LONGUEUR_MAX)} someone@example.org`;
  assert.deepEqual(verifierTexteEcrit(text, []), { ok: false, reason: "too_long", count: [...text].length, max: TEXTE_LONGUEUR_MAX });
});
