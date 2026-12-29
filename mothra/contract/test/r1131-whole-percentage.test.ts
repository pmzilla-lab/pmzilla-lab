// masking-one-sheet (R-1131), design D2: a percentage kept without its counts is whole, and masked when a single total fits it. Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { masquerCorps } from "../src/regle-petits-nombres.ts";

type Body = Parameters<typeof masquerCorps>[0];
const point = (quarter: string, lead: number, cycle: number) => ({
  quarter,
  lead: { state: "value", value: 15, items: lead },
  cycle: { state: "value", value: 10, items: cycle },
});

// A sheet stored with its counts: three quarters and their blocked share.
function share(quarters: Array<[number, number]>, part: number, items: number): unknown {
  const sum = (i: 0 | 1) => quarters.reduce((total, q) => total + q[i], 0);
  const body = {
    verdict: "not_settled",
    verdictReasons: [],
    explanations: [{ name: "dependencies", state: "not_ruled_out", reason: "at_or_above_threshold", measure: { state: "value", value: (100 * part) / items, items, part } }],
    chart: { quarters: quarters.map((q, i) => point("2026-Q" + (i + 1), ...q)), pooledYear: point("pooled_year", sum(0), sum(1)) },
    method: { hypothesis: "h5", thresholds: [], fingerprint: "f".repeat(64), insufficientSamples: [] },
  };
  const read = masquerCorps(body as unknown as Body, 5) as unknown as { explanations: Array<{ measure: unknown }> };
  return read.explanations[0]!.measure;
}

const FIRST: Array<[number, number]> = [[20, 20], [20, 18], [20, 18]];

test("Percentage not rounded: 17 of 60 is sent as 28", () => {
  assert.deepEqual(share(FIRST, 17, 60), { state: "value", value: 28, countsHiddenAt: 5 });
});

test("Percentage that a single total fits: 18 of 30 is masked with no count", () => {
  assert.deepEqual(share([[10, 5], [10, 5], [10, 8]], 18, 30), { state: "masked", threshold: 5 });
});
