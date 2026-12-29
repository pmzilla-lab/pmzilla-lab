// masking-optional, task 7.7 (D15), written first by the tester agent: the answer to a page holds only the numbers that page shows, and the
// fingerprint of a sheet written while masking is on leaves out what is read but not sent. Storage and view doubles, invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { AUTHOR, DATE, SCOPE, call, mount, sheetViews, storageWithThresholds } from "./small-numbers-aide.ts";
import type { Setting, Views } from "./small-numbers-aide.ts";

const ON = { enabled: true, threshold: 5 };

// The closed list: each number field of an answer (path, `[]` for a list) and the element of the page that shows it. A new field must be
// added here with its element, or the test fails.
const CELL = "(value|items|part|threshold)";
const SHEET: Array<[RegExp, string]> = [
  [/^\.method\.(period\.quarters\[\]\.(year|quarter)|version)$/, "method face: context line"],
  [/^\.method\.thresholds\[\]\.value$/, "method face: thresholds"],
  [new RegExp("^\\.method\\.(coverage|maskedCells\\[\\]\\.cell)\\." + CELL + "$"), "method face: coverage and masked cells"],
  [new RegExp("^\\.(chart|p85)\\.(quarters\\[\\]|pooledYear)\\.(lead|cycle|items)\\." + CELL + "$"), "key figures, evidence table and chart"],
  [new RegExp("^\\.ratios\\.(quarters\\[\\]|pooledYear)\\.(median|p85)\\." + CELL + "$"), "ratios of hypothesis 1"],
  [/^\.waitShares\.(median|p85|markers\.(refutation|confirmation))\.(ratio|share|waitShare|workShare|threshold)$/, "bars of the share of waiting"],
  [new RegExp("^\\.(explanations\\[dependencies\\]\\.measure|unplannedProductShare|tasksWithoutTeamShare)\\." + CELL + "$"), "competing explanations"],
  [/^\.criterion\.rules\.(holds|fails|sample)\.values\.[a-z0-9_]+$/, "validation criterion"],
];
const DASHBOARD: Array<[RegExp, string]> = [
  [/^\.threshold$/, "masking note"],
  [new RegExp("^\\.teams\\[\\]\\.points\\[\\]\\.(lead|cycle|items)\\." + CELL + "$"), "table lead time against cycle time"],
];

function numbers(value: unknown, path: string, out: Array<[string, number]>): Array<[string, number]> {
  if (typeof value === "number") out.push([path, value]);
  // An explanation is named in its path: the page shows the measure of the dependencies only (R-1109, D15).
  else if (Array.isArray(value)) for (const v of value) numbers(v, path + (path === ".explanations" ? "[" + (v as { name: string }).name + "]" : "[]"), out);
  else if (value !== null && typeof value === "object") for (const [k, v] of Object.entries(value)) numbers(v, path + "." + k, out);
  return out;
}

// A throughput of 37 and 36 items with a cycle time in every quarter and year.
function views(throughput = 37): Views {
  const v = sheetViews();
  for (const row of v.rows.get("v_team_lead_time_throughput")!) Object.assign(row, { throughput, items_lt: 36, items_ct: 36, items_without_commitment: 0 });
  // Three quarters of ready queue, so that the capacity of hypothesis 1 has a measure to send (R-1109).
  v.rows.set("v_team_ready_queue", ["2026-01-01", "2026-04-01", "2026-07-01"].map((quarter_start) => ({ team: "team-a", quarter_start, ready: 12 })));
  return v;
}

async function answers(setting: Setting | null) {
  const storage = await storageWithThresholds(setting);
  const { app } = mount(storage, views());
  const out: Array<[string, Array<[RegExp, string]>, unknown]> = [];
  for (const chart of ["lead_cycle_h5", "lead_cycle_h1"]) {
    const id = await storage.creer({ chart: chart as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR });
    const r = await call(app, "GET", "/api/sheets/" + id);
    assert.equal(r.status, 200, r.raw);
    out.push([chart, SHEET, r.body]);
  }
  const d = await call(app, "GET", "/api/dashboards/lead_cycle");
  assert.equal(d.status, 200, d.raw);
  out.push(["dashboard", DASHBOARD, d.body]);
  await app.close();
  return out;
}

test("Number that no page shows: no throughput and no count of items without commitment, masking off then on", async () => {
  for (const setting of [null, ON]) {
    for (const [name, , body] of await answers(setting)) {
      const found = numbers(body, "", []);
      assert.ok(found.length > 0, name);
      assert.deepEqual(found.filter(([path, n]) => n === 37 || /throughput|withoutCommitment|without_commitment|items_old|itemsOld/i.test(path)), [], name);
    }
  }
});

test("Number field without a page: each number field of an answer is in the closed list, else the test names it", async () => {
  for (const setting of [null, ON]) {
    for (const [name, list, body] of await answers(setting)) {
      const unknown = [...new Set(numbers(body, "", []).map(([path]) => path))].filter((path) => !list.some(([pattern]) => pattern.test(path)));
      assert.deepEqual(unknown, [], name);
    }
  }
});

test("Fingerprint and a number not sent: a throughput of 37 or 36 gives the same fingerprint when position and verdict are the same", async () => {
  const sheet = async (throughput: number) => {
    const storage = await storageWithThresholds(ON);
    const id = await storage.creer({ chart: "lead_cycle_h5" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR });
    const { app } = mount(storage, views(throughput));
    const r = await call(app, "GET", "/api/sheets/" + id);
    await app.close();
    assert.equal(r.status, 200, r.raw);
    return r.body;
  };
  const [a, b] = [await sheet(37), await sheet(36)];
  assert.deepEqual([a.verdict, a.throughputPositions], [b.verdict, b.throughputPositions]);
  assert.equal(a.method.fingerprint, b.method.fingerprint);
});
