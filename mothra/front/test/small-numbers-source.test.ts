// Unit tests of the client of the "Small numbers" setting and of the reasons masking alone causes (masking-optional D6, D7, D16).
import assert from "node:assert/strict";
import { test } from "node:test";

import { smallNumbersHttpSource } from "../src/api/smallNumbers.ts";
import { isHeldBackByMasking } from "../src/composants/MaskedVerdictNote.ts";

const answer = (status: number, body: unknown): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("the setting is read as served, and a refused save gives back the code of the server", async () => {
  const read = smallNumbersHttpSource(() => "admin-a", answer(200, { enabled: true, threshold: 7 }));
  assert.deepEqual(await read.lire(), { enabled: true, threshold: 7 });
  const refused = smallNumbersHttpSource(() => "admin-a", answer(400, { error: "INVALID_REQUEST" }));
  assert.deepEqual(await refused.enregistrer({ enabled: true, threshold: 1 }), { ok: false, code: "INVALID_REQUEST" });
});

test("only the reasons that masking causes call for the setting", () => {
  assert.equal(isHeldBackByMasking(["throughput_masked"]), true);
  assert.equal(isHeldBackByMasking(["p85_masked"]), true);
  assert.equal(isHeldBackByMasking(["mapping_not_validated"]), false);
  assert.equal(isHeldBackByMasking([]), false);
});
