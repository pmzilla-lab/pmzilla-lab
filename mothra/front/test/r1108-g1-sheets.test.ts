// R-1108, G1 defect 5: the reading tables of the two work-in-progress sheets are styled and never cut a week or a date. Written before the code.
// Every body comes from the contract on synthetic rows. Invented figures, no team, no key. Replaces: nothing. Removal: permanent while both kinds are served.
// Not covered: "a conclusion before the table rows" of defect 5 (no spec or DESIGN.md sentence says which); defects 2 and 7 contradict specs in force.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement as h } from "react";

import { corpsAgeTravailEnCours, wipCycleTimeBody } from "@mothra/contract";

import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { FicheWipCycleTime } from "../src/composants/FicheWipCycleTime.ts";
import { rendre } from "./rendu.ts";

const value = (x: number) => ({ state: "value" as const, value: x });
const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as never;
const ENDS = ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31"];
const served = (chart: string) => ({ id: "sheet-1", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart, scope: "product" });

function ageSheet(): string {
  const thresholds: Array<[string, number]> = [
    ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
    ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
  ];
  const body = corpsAgeTravailEnCours({
    chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: null, empreinte: "f".repeat(64),
    historique: thresholds.map(([code, v]) => ({ code, value: v, setOn: "2026-12-10" })),
    vue: view("v_wip_flow_weekly", [{ week: "2026-W01", started_n: value(12), finished_n: value(9), abandoned_n: value(6) }, { week: "pooled_year", started_n: value(125), finished_n: value(100), abandoned_n: value(30) }]),
    vueMensuelle: view("v_wip_age_monthly", ENDS.map((month_end, i) => ({
      month_end, wip_n: value(143), atypical_n: value(137), dormant_n: value(131), start_unknown_n: value(17), defects_wip_n: value(9),
      median_age_days: value(211 + i), p85_age_days: value(397), median_age_without_atypical_days: value(151 + i),
    }))),
    vueReference: view("v_wip_cycle_time_reference", [{ period: "pooled_year", p85_cycle_days: value(149) }]),
  } as never);
  return rendre(h(FicheAgeTravail as never, { fiche: { ...body, ...served("wip_age") } }), "fr");
}

function cycleSheet(): string {
  const body = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-09-05", firstReading: null, fingerprint: "f".repeat(64),
    history: ([["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]] as const).map(([code, v]) => ({ code, value: v, setOn: "2026-09-01" })),
    ageView: view("v_wip_age_monthly", ENDS.map((month_end, i) => ({ month_end, wip_n: value(10 + i), start_unknown_n: value(0) }))),
    cycleView: view("v_wip_cycle_time_monthly", ENDS.map((month_end, i) => ({ month_end, finished_n: value(31 + i), median_cycle_days: value(101 + i), p85_cycle_days: value(201 + i) }))),
  });
  return rendre(h(FicheWipCycleTime as never, { fiche: { ...body, ...served("wip_cycle_time") } }), "fr");
}

const READINGS: Array<[string, () => string]> = [["wip_inflow_outflow", ageSheet], ["wip_age_snapshot", ageSheet], ["wip_cycle_time_pairs", cycleSheet]];

const css = readFileSync(new URL("../src/styles/styles.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const RULES = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].flatMap(([, selectors, body]) => selectors!.split(",").map((s) => ({ selector: s.trim(), body: body! })));

const classesOf = (tag: string): string[] => (/\bclass="([^"]*)"/.exec(tag)?.[1] ?? "").split(/\s+/).filter(Boolean);

function table(html: string, reading: string): { classes: string[]; rows: string[] } {
  const found = [...html.matchAll(/<table\b[^>]*>[\s\S]*?<\/table>/g)].map((m) => m[0]).find((t) => t.slice(0, t.indexOf(">")).includes(`data-lecture="${reading}"`));
  assert.ok(found !== undefined, "table absent: " + reading);
  return { classes: classesOf(found.slice(0, found.indexOf(">") + 1)), rows: [...found.matchAll(/<th\b[^>]*scope="row"[^>]*>/g)].map((m) => m[0]) };
}

const has = (selector: string, name: string): boolean => new RegExp("\\." + name + "(?![\\w-])").test(selector);

for (const [reading, sheet] of READINGS) {
  test(`R-1108 G1 5: the cells of the table ${reading} are styled (border and padding)`, () => {
    const { classes } = table(sheet(), reading);
    for (const cell of ["th", "td"]) {
      const bodies = RULES.filter((r) => new RegExp("\\s" + cell + "$").test(r.selector) && classes.some((c) => has(r.selector, c))).map((r) => r.body).join(";");
      assert.match(bodies, /(^|[;\s])border(-bottom)?\s*:/, reading + " " + cell + ": no border");
      assert.match(bodies, /(^|[;\s])padding\s*:/, reading + " " + cell + ": no padding");
    }
  });

  test(`R-1108 G1 5: the week or date that heads a row of ${reading} is never cut`, () => {
    const { classes, rows } = table(sheet(), reading);
    assert.ok(rows.length > 0, "no row header");
    const nowrap = RULES.filter((r) => /white-space\s*:\s*nowrap/.test(r.body));
    for (const header of rows) {
      const kept = nowrap.some(
        (r) => classesOf(header).some((c) => has(r.selector, c)) || (/\sth(\[scope="?row"?\])?$/.test(r.selector) && classes.some((c) => has(r.selector, c))),
      );
      assert.ok(kept, reading + ": the row header can wrap");
    }
  });
}
