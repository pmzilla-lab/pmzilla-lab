// R-1109: one source for the default thresholds of the explanations, read by the demo seed and never by the verdict (spec "Recorded defaults shown",
// review of b2218183f, dead list). Written by the tester before the fix. Reads source files only.
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";

import { seuilDansLesBornes } from "@mothra/contract";

import { EXPLANATION_DEFAULT_THRESHOLDS, EXPLANATION_DEFAULTS_DATE } from "../src/fiches/seuils-defaut.ts";

const root = new URL("../../", import.meta.url);
const read = (path: string) => readFileSync(new URL(path, root), "utf8");
const sources = (folder: string) =>
  (readdirSync(new URL(folder, root), { recursive: true }) as string[]).filter((f) => f.endsWith(".ts")).map((f) => folder + f);

test("the defaults are the decided values, within their bounds, dated with the decision", () => {
  assert.deepEqual(EXPLANATION_DEFAULT_THRESHOLDS.map((t) => [t.code, t.value]), [["capacity_ready_weeks_max", 4], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25]]);
  assert.equal(EXPLANATION_DEFAULTS_DATE, "2026-12-26");
  for (const t of EXPLANATION_DEFAULT_THRESHOLDS) assert.ok(seuilDansLesBornes(t.code, t.value), t.code);
});

test("the demo seed reads the list and its date, and copies neither", () => {
  const seed = read("outils/graine.ts");
  assert.match(seed, /EXPLANATION_DEFAULT_THRESHOLDS/);
  assert.match(seed, /EXPLANATION_DEFAULTS_DATE/);
  assert.doesNotMatch(seed, /capacity_ready_weeks_max\s*:/);
});

test("no file of the verdict reads the defaults", () => {
  const readers = [...sources("contract/src/"), ...sources("server/src/")].filter((path) => path !== "server/src/fiches/seuils-defaut.ts" && /EXPLANATION_DEFAULT/.test(read(path)));
  assert.deepEqual(readers, []);
});
