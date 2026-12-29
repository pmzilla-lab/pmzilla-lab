// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Task 64.4 (1) (design D5): the closed list of the sheet kinds validated for real data, alone in its file.
import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";

// backlog_h2 joined by the decision of the author, 23/12, and left it until R-1123 (R-1117, author 27/12).
test("Content of the list: exactly lead_cycle_h1, neither backlog_h2, lead_cycle_h5 nor epic_governance_wait", async () => {
  const module_ = (await import(new URL("../src/real-data-sheet-kinds.ts", import.meta.url).href)) as { REAL_DATA_SHEET_KINDS: readonly string[] };
  assert.deepEqual([...module_.REAL_DATA_SHEET_KINDS], ["lead_cycle_h1"]);
});

test("Content of the published-only list: exactly backlog_h2 (R-1117, until R-1123)", async () => {
  const module_ = (await import(new URL("../src/real-data-sheet-kinds.ts", import.meta.url).href)) as { REAL_DATA_PUBLISHED_ONLY_KINDS: readonly string[] };
  assert.deepEqual([...module_.REAL_DATA_PUBLISHED_ONLY_KINDS], ["backlog_h2"]);
});

test("the list file is a masking path, added to tools/finish_masking_paths.txt", () => {
  const paths = readFileSync(new URL("../../../tools/finish_masking_paths.txt", import.meta.url), "utf8").split("\n").map((l) => l.split("#")[0].trim());
  assert.ok(paths.includes("mothra/contract/src/real-data-sheet-kinds.ts"));
});
