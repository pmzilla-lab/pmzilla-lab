// Task 3.1, requirement "Reach levels are a closed list of three" (design D1). Level U.
// Written first by the tester agent (mothra-reach-by-release, slice 0), without code to read: red by construction, the module `mothra/contract/src/reach/pur.ts`
// (sub-path `@mothra/contract/reach`) does not exist yet. Synthetic counts only. Assumptions of the tester, to confirm and never to weaken (one place to correct
// if the code names things otherwise): the module exports REACH_LEVELS (the closed list of codes), REACH_COUNT_MAX, validateReachDeclaration(body) and
// reachByRelease({ threshold, releases: [{ release, releaseDate, declaration: { solution, need, outcome, declaredAt } | null }] }); a cell is
// { state: "value", value } or { state: "masked", reason: "under_threshold" }; the answer is { releases, trend, limits, competingExplanations }.
import assert from "node:assert/strict";
import { test } from "node:test";

const MODULE = new URL("../src/reach/pur.ts", import.meta.url).href;
async function chargerModule(): Promise<Record<string, any>> {
  return (await import(MODULE)) as Record<string, any>;
}

test("Three levels in a fixed order: the closed list holds solution, need, outcome, in this order, and nothing else", async () => {
  const { REACH_LEVELS } = await chargerModule();
  assert.deepEqual([...REACH_LEVELS], ["solution", "need", "outcome"]);
});

test("The list is frozen: no code can be added at run time", async () => {
  const { REACH_LEVELS } = await chargerModule();
  assert.ok(Object.isFrozen(REACH_LEVELS));
});

test("Any other level is not accepted by the declaration check", async () => {
  const { validateReachDeclaration } = await chargerModule();
  const verdict = validateReachDeclaration({ solution: 1, need: 1, outcome: 1, vision: 1 });
  assert.equal(verdict.ok, false);
  assert.equal(verdict.code, "INVALID_REQUEST");
});

// masking-optional: the cases of reach-masquage.test.ts that stay true once the complementary masking and the floor are removed, moved here
// unchanged, and the scenario "Reach by release" of the one rule.
type Cellule = { state: string; value?: number; reason?: string };
const NIVEAUX = ["solution", "need", "outcome"] as const;
const date = (i: number) => "2027-0" + (i + 1) + "-01";

function declaree(release: string, i: number, solution: number, need: number, outcome: number) {
  return { release, releaseDate: date(i), declaration: { solution, need, outcome, declaredAt: "2026-12-01" } };
}
async function lire(solution: number, need: number, outcome: number, seuil: number | null = 5) {
  const { reachByRelease } = await chargerModule();
  const r = reachByRelease({ threshold: seuil, releases: [declaree("r1", 0, solution, need, outcome)] });
  return r.releases[0] as { state: string; total: Cellule; counts: Record<string, Cellule>; shares: Record<string, Cellule> };
}
const visible = (c: Cellule, valeur: number) => c.state === "value" && c.value === valeur;

test("Reach by release: { 2, 6, 7 } shows everything with masking off; at 5 solution and the three shares are masked, need and outcome are shown, the total masked with its term", async () => {
  const libre = await lire(2, 6, 7, null);
  assert.ok(visible(libre.counts.solution!, 2) && visible(libre.counts.need!, 6) && visible(libre.counts.outcome!, 7) && visible(libre.total, 15));
  for (const n of NIVEAUX) assert.equal(libre.shares[n]!.state, "value", n);
  const masquee = await lire(2, 6, 7, 5);
  assert.deepEqual(masquee.counts.solution, { state: "masked", reason: "under_threshold" });
  assert.ok(visible(masquee.counts.need!, 6) && visible(masquee.counts.outcome!, 7));
  assert.deepEqual(masquee.total, { state: "masked", reason: "under_threshold" });
  for (const n of NIVEAUX) assert.equal(masquee.shares[n]!.state, "masked", n);
});

test("Trend not drawn because of masking: three releases, one with a masked total, give no line", async () => {
  const { reachByRelease } = await chargerModule();
  const releases = [declaree("r1", 0, 9, 8, 7), declaree("r2", 1, 2, 6, 7), declaree("r3", 2, 6, 9, 9)];
  const r = reachByRelease({ threshold: 5, releases });
  assert.equal(r.trend.drawn, false);
  assert.equal(r.trend.reason, "too_few_releases");
  assert.equal(reachByRelease({ threshold: null, releases }).trend.drawn, true);
});

test("A release without declaration is not_declared: no count, no zero, no total, no share", async () => {
  const { reachByRelease } = await chargerModule();
  const r = reachByRelease({ threshold: 5, releases: [{ release: "r1", releaseDate: date(0), declaration: null }] });
  const e = r.releases[0];
  assert.equal(e.state, "not_declared");
  for (const cle of ["counts", "total", "shares"]) assert.ok(!(cle in e), cle + " must be absent");
  assert.ok(!JSON.stringify(e).includes('"value":0'));
});

test("Shares when all counts are visible: { 5, 6, 9 } gives 25, 30 and 45", async () => {
  const e = await lire(5, 6, 9);
  assert.ok(visible(e.shares.solution!, 25) && visible(e.shares.need!, 30) && visible(e.shares.outcome!, 45));
});

test("Shares are whole percents of the total", async () => {
  const e = await lire(5, 5, 5);
  for (const n of NIVEAUX) assert.ok(Number.isInteger(e.shares[n]!.value), n);
});

test("Trend from three releases: two visible totals give no line and too_few_releases, three give a line", async () => {
  const { reachByRelease } = await chargerModule();
  const deux = reachByRelease({ threshold: 5, releases: [declaree("r1", 0, 9, 8, 7), declaree("r2", 1, 8, 8, 8)] });
  assert.equal(deux.trend.drawn, false);
  assert.equal(deux.trend.reason, "too_few_releases");
  const trois = reachByRelease({ threshold: 5, releases: [declaree("r1", 0, 9, 8, 7), declaree("r2", 1, 8, 8, 8), declaree("r3", 2, 6, 9, 9)] });
  assert.equal(trois.trend.drawn, true);
});

test("An undeclared release does not count toward the three releases of the trend", async () => {
  const { reachByRelease } = await chargerModule();
  const r = reachByRelease({ threshold: 5, releases: [declaree("r1", 0, 9, 8, 7), { release: "r2", releaseDate: date(1), declaration: null }, declaree("r3", 2, 6, 9, 9)] });
  assert.equal(r.trend.drawn, false);
  assert.equal(r.trend.reason, "too_few_releases");
});

test("A release with masked shares is a gap of the line, never bridged", async () => {
  const { reachByRelease } = await chargerModule();
  const r = reachByRelease({ threshold: 5, releases: [declaree("r1", 0, 9, 8, 7), declaree("r2", 1, 1, 2, 12), declaree("r3", 2, 6, 9, 9), declaree("r4", 3, 5, 9, 10)] });
  assert.equal(r.trend.drawn, true);
  assert.deepEqual(r.trend.gaps, ["r2"]);
});

test("Releases are returned in release-date order whatever the order given, and the order never depends on the counts", async () => {
  const { reachByRelease } = await chargerModule();
  const r = reachByRelease({ threshold: 5, releases: [declaree("r3", 2, 1, 1, 30), declaree("r1", 0, 30, 1, 1), declaree("r2", 1, 10, 10, 10)] });
  assert.deepEqual(r.releases.map((e: { release: string }) => e.release), ["r1", "r2", "r3"]);
});

test("The reach is labelled declarative and indirect: the four limit codes and the four competing explanations, declared or not", async () => {
  const { reachByRelease } = await chargerModule();
  for (const releases of [[], [declaree("r1", 0, 9, 8, 7)], [{ release: "r1", releaseDate: date(0), declaration: null }]]) {
    const r = reachByRelease({ threshold: 5, releases });
    assert.deepEqual([...r.limits], ["declared_not_measured", "indirect_indicator", "coverage_unknown", "competing_explanations"]);
    assert.deepEqual([...r.competingExplanations], ["product_mix", "epic_size", "season", "declarer_change"]);
  }
});

test("Nothing ranks, grades or compares: the answer holds no rank, score, target, verdict or team field", async () => {
  const { reachByRelease } = await chargerModule();
  const brut = JSON.stringify(reachByRelease({ threshold: 5, releases: [declaree("r1", 0, 9, 8, 7), declaree("r2", 1, 8, 8, 8), declaree("r3", 2, 6, 9, 9)] }));
  for (const interdit of ["rank", "score", "grade", "target", "verdict", "team", "colour", "color", "better", "worse"]) {
    assert.ok(!new RegExp('"[^"]*' + interdit, "i").test(brut), "a key names " + interdit);
  }
});
