// Optional masking of small numbers (change masking-optional, design D6, task 7.1): the bounds of the setting, shared by the server and the
// front through the pure sub-path `@mothra/contract/petits-nombres`.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { SEUIL_MAX, SEUIL_MIN, SEUIL_PROPOSE } from "../src/reglage-petits-nombres.ts";

test("the number goes from 2 to 20 and 5 is proposed (Activation at 5, Refused values)", () => {
  assert.equal(SEUIL_MIN, 2);
  assert.equal(SEUIL_MAX, 20);
  assert.equal(SEUIL_PROPOSE, 5);
});

test("the sub-path of the setting is declared for the front", () => {
  const paquet = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8")) as { exports: Record<string, string> };
  assert.equal(paquet.exports["./petits-nombres"], "./src/reglage-petits-nombres.ts");
});
