// The page of the kind wip_cycle_time (task 5.2). Written before the code. Every body shown comes from wipCycleTimeBody on synthetic rows.
// Interface the rows expect: front/src/composants/FicheWipCycleTime.ts exports FicheWipCycleTime({ fiche }), the served body with id, state and dataset;
// it renders a badge data-etat="<verdict>" and computes nothing. Keys of the kind hold "wip_cycle" or "wipCycle" in their name.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { createIntl } from "react-intl";

import { wipCycleTimeBody } from "@mothra/contract";
import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";
import type { SheetChart } from "@mothra/contract/listes-fiche";

import { convictionsServies } from "../src/Application.ts";
import { convictionDuHash } from "../src/api/adresse.ts";
import { FicheWipCycleTime } from "../src/composants/FicheWipCycleTime.ts";
import { shortDate } from "../src/i18n/dates.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { GENRES_DE_PORTEE_PRODUIT, graphiquesOfferts } from "../src/pages/PageTableau.ts";
import { rendre } from "./rendu.ts";

const { en, fr } = catalogues;
const KIND = "wip_cycle_time" as unknown as SheetChart;
const text = (html: string): string => html.replace(/<[^>]*>/g, " ").replaceAll("&#x27;", "'");
const CAUSAL = /\bcauses?\b|\bcause de\b|provoque/i;
const value = (x: number) => ({ state: "value", value: x });
const ENDS = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"];

function sheet(verdict?: string) {
  const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as never;
  const body = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-07-05", firstReading: null, fingerprint: "f".repeat(64),
    history: ([["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]] as const).map(([code, v]) => ({ code, value: v, setOn: "2026-07-01" })),
    ageView: view("v_wip_age_monthly", ENDS.map((month_end, i) => ({ month_end, wip_n: value(10 + i), start_unknown_n: value(0) }))),
    cycleView: view("v_wip_cycle_time_monthly", ENDS.map((month_end, i) => ({
      month_end, finished_n: value(31 + i), median_cycle_days: i === 4 ? { state: "no_data" } : value(101 + i), p85_cycle_days: i === 4 ? { state: "no_data" } : value(201 + i),
    }))),
  });
  return { ...body, ...(verdict === undefined ? {} : { verdict }), id: "sheet-1", state: "published", publishedOn: "2026-07-06", dataset: "synthetic", chart: "wip_cycle_time", scope: "product" };
}

const page = (f: ReturnType<typeof sheet>, lang: Langue = "en"): string => rendre(h(FicheWipCycleTime as never, { fiche: f }), lang);

test("scenario Limit on every sheet: the limit is next to every verdict, in both languages, and no causal word is outside it", () => {
  for (const lang of ["en", "fr"] as const) {
    const limit = catalogues[lang]["fiche.limit.correlation_not_causation"]!;
    for (const verdict of ["supported", "contradicted", "inconclusive", "insufficient_data"]) {
      const html = page(sheet(verdict), lang).replaceAll("&#x27;", "'");
      const badge = html.search(new RegExp('<span class="badge[^"]*" data-etat="' + verdict + '"'));
      assert.ok(badge >= 0, verdict);
      assert.ok(html.includes(limit) && Math.abs(html.indexOf(limit) - badge) < 1200, verdict + ": limit next to the verdict");
      assert.doesNotMatch(text(html).replaceAll(limit, ""), CAUSAL, verdict);
    }
  }
});

test("the page shows the count of finished items beside each median and P85, and the month without a value as insufficient data", () => {
  const rows = [...page(sheet()).matchAll(/<tr\b[^>]*>.*?<\/tr>/g)].map((m) => text(m[0]));
  // The first month end may be incomplete (design "Declared limits"): it is read apart, below.
  for (let i = 1; i < ENDS.length; i++) {
    const row = rows.find((r) => new RegExp("\\b" + (31 + i) + "\\b").test(r));
    assert.ok(row !== undefined, "count of month " + i);
    if (i !== 4) assert.ok(row.includes(String(101 + i)) && row.includes(String(201 + i)), "median and P85 beside the count of month " + i);
    else assert.match(row, /insufficient data/i);
  }
  assert.match(text(page(sheet())), /pairs without a value/i);
  assert.match(text(page(sheet(), "fr")), /paires sans valeur/i);
});

test("the first month end shows its work in progress only: its count, median and P85 are absent", () => {
  for (const [lang, note] of [["en", /not shown/i], ["fr", /non montré/i]] as const) {
    const html = page(sheet(), lang);
    // The short date of this month end holds "31" itself: it is removed before the values are checked.
    const end = shortDate(createIntl({ locale: lang, messages: catalogues[lang] }), ENDS[0]!);
    const first = [...html.matchAll(/<tr\b[^>]*>.*?<\/tr>/g)].map((m) => text(m[0])).find((r) => r.includes(end));
    assert.ok(first !== undefined, "the row of the first month end");
    const values = first.replace(end, "");
    assert.match(values, /\b10\b/, lang + ": the work in progress");
    assert.doesNotMatch(values, /\b(31|101|201)\b/, lang + ": finished, median, P85");
    assert.match(values, note, lang);
  }
});

test("the limit start_unknown_left_out is on the page, in both languages", () => {
  for (const lang of ["en", "fr"] as const) {
    const label = catalogues[lang]["fiche.wip_cycle.limit.start_unknown_left_out"]!;
    assert.ok(label !== undefined && label !== "", lang);
    const html = page(sheet(), lang).replaceAll("&#x27;", "'");
    assert.ok(html.includes('data-limite="start_unknown_left_out"') && html.includes(label), lang);
  }
});

test("the statement of design D7 is in each catalogue, the keys of the kind have parity and no causal word", () => {
  assert.ok(Object.values(en).includes("When more work is in progress, finished items take longer."));
  assert.ok(Object.values(fr).includes("Quand le travail en cours est plus élevé, les éléments finis prennent plus de temps."));
  const keys = (c: Record<string, string>) => Object.keys(c).filter((k) => /wip_?cycle/i.test(k)).sort();
  assert.ok(keys(en).length > 0);
  assert.deepEqual(keys(fr), keys(en));
  for (const catalogue of [en, fr]) for (const k of keys(catalogue)) if (!/correlation_not_causation/.test(k)) assert.doesNotMatch(catalogue[k]!, CAUSAL, k);
});

test("wip_cycle_time is a product-level kind: in the closed list, not served on real data, never offered in the team form", () => {
  assert.ok((SHEET_CHARTS as readonly string[]).includes("wip_cycle_time"));
  assert.ok(GENRES_DE_PORTEE_PRODUIT.includes(KIND));
  assert.ok(convictionsServies(false).includes(KIND));
  assert.ok(!convictionsServies(true).includes(KIND));
  assert.ok(!graphiquesOfferts(false).includes(KIND));
  assert.ok(!graphiquesOfferts(true).includes(KIND));
  assert.deepEqual(convictionDuHash("#/conviction/wip_cycle_time"), { genre: "wip_cycle_time" });
});
