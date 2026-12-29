// masking-optional D15 and D16, blocker P5 of the review of the branch: guard tests of rules already coded, written by the tester agent. Each one fails
// when its rule is removed. Synthetic rows only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat } from "../src/chargeur.ts";
import * as rule from "../src/regle-petits-nombres.ts";

const { appliquerRegle, masquerCorps, resolveMaskedVerdict } = rule;
const CONTRACT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));
const value = (n: number) => ({ state: "value" as const, value: n });
const masked = { state: "masked" as const, threshold: 5 };
const frozen = (body: unknown) => masquerCorps(body as Parameters<typeof masquerCorps>[0], 5) as any;

// A frozen lead time body of hypothesis 1: [lead time count, cycle time count] per quarter and for the year; the coverage is the cycle time
// count of the year, old items included.
function leadBody(quarters: [number, number][], pooled: [number, number], coverage: number) {
  const stat = (items: number) => ({ state: "value", value: 10, items });
  const point = (quarter: string, [lt, ct]: [number, number]) => ({ quarter, lead: stat(lt), cycle: stat(ct) });
  return {
    method: { hypothesis: "h1_first_half", coverage: value(coverage), fingerprint: "f".repeat(64) },
    explanations: [],
    chart: { quarters: quarters.map((q, i) => point("2026-Q" + (i + 1), q)), pooledYear: point("pooled_year", pooled) },
  };
}
const QUARTERS: [number, number][] = [[9, 9], [9, 9], [9, 9]];

test("frozen sheet of hypothesis 1: sizes 3 under the coverage are masked with their statistics, 5 under are shown", () => {
  const hidden = frozen(leadBody(QUARTERS, [27, 27], 30));
  assert.deepEqual([hidden.chart.pooledYear.lead, hidden.chart.pooledYear.cycle, hidden.method.coverage], [masked, masked, masked]);
  assert.equal(hidden.chart.quarters[0].cycle.items, 9);
  const shown = frozen(leadBody(QUARTERS, [27, 27], 32));
  assert.deepEqual([shown.chart.pooledYear.cycle.items, shown.method.coverage], [27, value(32)]);
});

test("frozen sheet: a cycle time count above the lead time count, the difference is judged in absolute value", () => {
  assert.deepEqual(frozen(leadBody([[12, 15]], [12, 15], 40)).chart.quarters[0].lead, masked);
  assert.equal(frozen(leadBody([[10, 15]], [10, 15], 40)).chart.quarters[0].lead.items, 10);
});

test("Another cause than masking: a verdict that stands without masking as not_comparable or not_measurable is given with its reason", () => {
  for (const verdict of ["not_comparable", "not_measurable"]) {
    const first = { verdict: "insufficient_data", reasons: ["masked_totals"] };
    const got = resolveMaskedVerdict(first, () => ({ verdict, reasons: ["definition_changed"] }), 5);
    assert.deepEqual(got, { verdict, reasons: ["definition_changed"] });
  }
});

// A declaration of totals on a double: the yearly totals of the unplanned share per team, over its months.
test("Coverage resting on a masked total: the month term, the total and the yearly coverage are masked, the other total is shown", () => {
  const view = CONTRACT.views.find((v) => v.name === "v_team_unplanned_share")!;
  const totals = rule.TOTALS as Record<string, readonly unknown[]>;
  const declared = totals[view.name]!;
  totals[view.name] = ["defects_done", "defects_with_team"].map((column) => ({ column, totalRow: { quarter_start: "year" }, within: [] }));
  try {
    const row = (quarter_start: string, done: number, withTeam: number, coverage: number) =>
      ({ team: null, quarter_start, done: 30, unplanned: 6, share_percent: 20, defects_done: done, defects_with_team: withTeam, coverage_percent: coverage });
    const [month, , year] = appliquerRegle(view, [row("m1", 20, 3, 15), row("m2", 20, 29, 90), row("year", 40, 32, 80)], 5) as any[];
    assert.deepEqual([month.defects_with_team, year.defects_with_team, year.coverage_percent, year.defects_done], [masked, masked, masked, value(40)]);
  } finally {
    totals[view.name] = declared;
  }
});

test("Hidden number that nothing gives back: a term no declaration ties to the total leaves it shown, and is not in the answer", () => {
  const view = CONTRACT.views.find((v) => v.name === "v_team_flow_inout")!;
  const row = (team: string, created: number) => ({ team, quarter_start: "2026-07-01", type_group: "defect", created, done: 30, unsent_term: 7 });
  const rows = appliquerRegle(view, [row("team-a", 3), row("team-b", 27), row("(produit)", 30)], 5) as any[];
  assert.deepEqual(rows[2].created, value(30));
  assert.doesNotMatch(JSON.stringify(rows), /unsent_term|:3\b/);
});
