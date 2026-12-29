// Unit tests of the branches of the masking rule that no other test reached (change masking-optional, coverage floor). Synthetic only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { masquerCorps, resolveMaskedVerdict } from "../src/regle-petits-nombres.ts";

const value = (n: number) => ({ state: "value" as const, value: n });
const masked = { state: "masked" as const, threshold: 5 };
const noData = { state: "no_data" as const };
const frozen = (body: unknown) => masquerCorps(body as Parameters<typeof masquerCorps>[0], 5) as any;

test("frozen lead series: a series without a pooled year, ratios of a year with a hidden term", () => {
  const stat = (items: number) => ({ state: "value", value: 10, items });
  const got = frozen({
    method: {},
    explanations: [],
    chart: { quarters: [{ quarter: "2026-Q1", lead: stat(9), cycle: stat(9) }] },
    p85: { quarters: [{ quarter: "2026-Q1", lead: stat(2), cycle: stat(9) }], pooledYear: { quarter: "pooled_year", lead: stat(2), cycle: stat(9) } },
    ratios: {
      quarters: [{ quarter: "2026-Q1", median: noData, p85: { state: "value", value: 2 } }],
      pooledYear: { quarter: "pooled_year", median: noData, p85: { state: "value", value: 2 } },
    },
  });
  assert.equal(got.chart.pooledYear, undefined);
  assert.equal(got.chart.quarters[0].cycle.items, 9);
  assert.deepEqual([got.ratios.pooledYear.median, got.ratios.pooledYear.p85], [noData, masked]);
  assert.equal(got.fingerprint, undefined);
});

test("frozen WIP-age body: cells without data stay without data next to masked terms", () => {
  const week = (started: number) => ({ started: value(started), finished: value(9), abandoned: value(9), netFlow: noData, runningSum: noData });
  const end = (wip: number) => ({
    wip: value(wip), atypical: value(9), dormant: value(9), startUnknown: value(9), defectsWip: value(9),
    medianAge: noData, p85Age: noData, medianAgeWithoutAtypical: noData,
  });
  const got = frozen({
    inflowOutflow: { weeks: [week(2), week(9)], pooledYear: { started: value(11), finished: value(18), abandoned: value(18) } },
    ageSnapshot: { monthEnds: [end(2)] },
  });
  assert.deepEqual(got.inflowOutflow.weeks.map((w: any) => [w.netFlow, w.runningSum]), [[noData, noData], [noData, noData]]);
  const [first] = got.ageSnapshot.monthEnds;
  assert.deepEqual([first.wip, first.medianAge, first.medianAgeWithoutAtypical], [masked, noData, noData]);
});

const THRESHOLDS = [{ code: "sample_median_min_items", value: 10 }];
const short = { verdict: "insufficient_sample" };
const verdictOf = (full: Record<string, unknown>, first: Record<string, unknown> = short, threshold: number | null = 5) =>
  resolveMaskedVerdict(first as { verdict: string }, () => ({ verdict: "insufficient_sample", ...full }), threshold).verdict;

test("a verdict already given, or masking off, is returned as built", () => {
  assert.equal(verdictOf({}, { verdict: "supported" }), "supported");
  assert.equal(verdictOf({}, short, null), "insufficient_sample");
});

test("a zero or full share of a large backlog gives masked, another share or no size threshold says the lack", () => {
  const backlog = (items: number | undefined, share: number) => ({
    method: { thresholds: THRESHOLDS },
    backlog: { ...(items === undefined ? {} : { items: value(items) }), sharePercent: value(share) },
  });
  assert.equal(verdictOf(backlog(20, 0)), "masked");
  assert.equal(verdictOf(backlog(20, 100)), "masked");
  assert.equal(verdictOf(backlog(20, 50)), "insufficient_sample");
  assert.equal(verdictOf(backlog(undefined, 0)), "insufficient_sample");
  assert.equal(verdictOf({ thresholds: [], backlog: { sharePercent: value(0) } }), "insufficient_sample");
  assert.equal(verdictOf({ method: { thresholds: [] } }, { ...short, backlog: { items: masked } }), "insufficient_sample");
});

test("a size threshold that the sheet needs and does not carry is an error", () => {
  const full = { h1Reasons: ["median_insufficient_sample"], method: { thresholds: [] } };
  assert.throws(() => verdictOf(full, { ...short, chart: { quarters: [] } }), /seuil absent/);
});

test("hypothesis 5 without a coverage nor a chart, and a total whose shown term holds no number", () => {
  assert.equal(verdictOf({ method: { hypothesis: "h5", thresholds: [...THRESHOLDS, { code: "sample_p85_min_items", value: 10 }] } }), "insufficient_sample");
  const first = { ...short, chart: { quarters: [{ cycle: { state: "value" } }, { cycle: masked }] } };
  const full = { h1Reasons: ["median_insufficient_sample"], method: { thresholds: THRESHOLDS, coverage: value(7) } };
  assert.equal(verdictOf(full, first), "insufficient_sample");
});
