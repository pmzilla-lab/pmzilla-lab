// R-1131 (masking-one-sheet D3): `countsHiddenAt` is sent, only on a share sent without its counts, and it is the number chosen. Added beside
// sent-numbers.test.ts, whose closed list is left as it is. Invented team and figures, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { mount } from "./r1131-aide.ts";

function hidden(value: unknown, path: string, out: Array<[string, unknown]>): Array<[string, unknown]> {
  if (Array.isArray(value)) for (const v of value) hidden(v, path + "[" + String((v as { name?: unknown } | null)?.name ?? "") + "]", out);
  else if (value !== null && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) {
      if (k === "countsHiddenAt") out.push([path, value]);
      else hidden(v, path + "." + k, out);
    }
  }
  return out;
}

test("A share sent without its counts holds its whole percentage and the number, nothing else, and no other field carries it", async () => {
  const app = await mount({ quarters: [[30, 20], [20, 12], [20, 18]], blocked: [[7, 30], [7, 20], [7, 20]] });
  app.setting.value = 5;
  const answer = await app.read(await app.create("lead_cycle_h1"));
  await app.close();
  assert.deepEqual(hidden(answer, "", []), [[".explanations[dependencies].measure", { state: "value", value: 30, countsHiddenAt: 5 }]]);
});
