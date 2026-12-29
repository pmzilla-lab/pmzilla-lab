// The flag "heldBackByMasking" of the reach trend (masking-optional D15): set only when masking alone keeps the line from being drawn.
import assert from "node:assert/strict";
import { test } from "node:test";

import { reachByRelease } from "../src/reach/pur.ts";

const release = (i: number, solution: number) => ({
  release: "r" + i,
  releaseDate: "2027-0" + i + "-01",
  declaration: { solution, need: 8, outcome: 7, declaredAt: "2026-12-01" },
});

test("three declared releases, one total masked: the trend is held back by masking", () => {
  const releases = [release(1, 9), release(2, 2), release(3, 6)];
  assert.equal(reachByRelease({ threshold: 5, releases }).trend.heldBackByMasking, true);
  assert.ok(!("heldBackByMasking" in reachByRelease({ threshold: null, releases }).trend));
});

test("two declared releases: the lack is real, whatever is masked", () => {
  const trend = reachByRelease({ threshold: 5, releases: [release(1, 2), release(2, 2)] }).trend;
  assert.equal(trend.reason, "too_few_releases");
  assert.ok(!("heldBackByMasking" in trend));
});
