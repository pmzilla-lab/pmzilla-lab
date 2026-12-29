// masking-optional D16 point 2: a quarter of hypothesis 5 has to reach both sizes, so only the larger one tells whether a masked count is given back.
import assert from "node:assert/strict";
import { test } from "node:test";

import { resolveMaskedVerdict } from "../src/regle-petits-nombres.ts";

function answers(medianSize: number, p85Size: number): string[] {
  const thresholds = [
    { code: "sample_median_min_items", value: medianSize },
    { code: "sample_p85_min_items", value: p85Size },
  ];
  const hidden: { state: string; threshold?: number; value?: number } = { state: "masked", threshold: 11 };
  const masked = { verdict: "insufficient_sample", method: { hypothesis: "h5", thresholds, coverage: hidden }, chart: { quarters: [{ cycle: hidden }] } };
  return Array.from({ length: 11 }, (_, items) => {
    const full = { ...masked, method: { ...masked.method, coverage: { state: "value", value: items } } };
    return resolveMaskedVerdict(masked, () => full, 11).verdict;
  });
}

test("E1: a judged quarter of 0 to 10 items at the number 11, sizes 10 and 20, the lack is said", () => {
  assert.deepEqual(answers(10, 20), Array(11).fill("insufficient_sample"));
});

test("B2 stays: both sizes 10, the answer is masked whatever the count", () => {
  assert.deepEqual(answers(10, 10), Array(11).fill("masked"));
});
