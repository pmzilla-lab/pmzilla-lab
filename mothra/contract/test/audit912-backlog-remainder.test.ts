// Audit R-912, masking B3: on the backlog panel, fewer items under a year than the number are read as none, as on the sheet (R-1131).
// Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer } from "../src/index.ts";
import type { ReponseVue } from "../src/index.ts";

const value = (v: number) => ({ state: "value" as const, value: v });

test("40 items, 38 over a year, masking at 5: neither the count over a year nor the share is shown", () => {
  const row = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items: value(40), age_mean_days: value(400), age_median_days: value(390), items_over_year: value(38), share_percent: value(95) };
  const view = { view: "v_team_backlog_age", threshold: 5, columns: [], rows: [row], sources: ["flow"] } as unknown as ReponseVue;
  const cell = backlogAgeAnswer({ view, dataset: "synthetic", dataDate: "2026-10-05", showNames: false }).teams[0].points[0].backlog;
  assert.equal(cell.itemsOverYear?.state, "masked");
  assert.equal(cell.sharePercent?.state, "masked");
});
