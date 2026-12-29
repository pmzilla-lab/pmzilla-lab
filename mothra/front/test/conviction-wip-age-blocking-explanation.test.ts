// Fix of the end-of-slice review of slice 1 of mothra-conviction-wip-age (R-827; spec "Data agree, explanations not measurable", design D6 step 7), written
// before the code: under `inconclusive`, the reasons under the badge name each blocking explanation instead of repeating one reason.
// The body is produced by `corpsAgeTravailEnCours` on synthetic rows of the views, never written by hand. Invented figures, no team, no key.
// Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { corpsAgeTravailEnCours } from "@mothra/contract";

import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

const v = (value: number) => ({ state: "value" as const, value });
const THRESHOLDS: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
];
const answer = (view: string, rows: unknown[]) => ({ view, threshold: 5, columns: [], rows, sources: ["flow"] });
const MONTH_ENDS = ["2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"];

// The data agree (125 started for 100 finished, both median-age series rise): only the explanations keep the verdict open.
function body() {
  return corpsAgeTravailEnCours({
    chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: THRESHOLDS.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })),
    vue: answer("v_wip_flow_weekly", [{ week: "pooled_year", started_n: v(125), finished_n: v(100), abandoned_n: v(30) }]),
    vueMensuelle: answer("v_wip_age_monthly", MONTH_ENDS.map((month_end, i) => ({
      month_end, wip_n: v(143), atypical_n: v(11), dormant_n: v(13), start_unknown_n: v(7), defects_wip_n: v(9),
      median_age_days: v(100 + 10 * i), p85_age_days: v(397), median_age_without_atypical_days: v(90 + 9 * i),
    }))),
    empreinte: "f".repeat(64),
  } as never);
}

const unescaped = (html: string): string => html.replace(/<[^>]*>/g, "").replaceAll("&#x27;", "'");

// The reason lines of the verdict, under the badge. The explanations section below holds no element of this class.
function reasonLines(served: ReturnType<typeof body>, lang: Langue): string[] {
  const sheet = { ...served, id: "sheet-age", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_age", scope: "product" };
  const html = rendre(h(FicheAgeTravail as never, { fiche: sheet }), lang);
  return [...html.matchAll(/<p class="fiche-raison"[^>]*>(.*?)<\/p>/g)].map((m) => unescaped(m[1]!));
}

const nameOf = (code: string, lang: Langue): string => (catalogues[lang] as Record<string, string>)["fiche.wip.explanation." + code]!;

test("scenario Data agree, explanations not measurable: each blocking explanation is named under the verdict, on its own line, in both languages", () => {
  const served = body();
  assert.equal(served.verdict, "inconclusive");
  assert.equal(served.explanationReasons.length, 5);
  for (const lang of ["en", "fr"] as const) {
    const lines = reasonLines(served, lang);
    for (const { explanation } of served.explanationReasons) {
      assert.equal(lines.filter((l) => l.includes(nameOf(explanation, lang))).length, 1, lang + ": " + explanation);
    }
    assert.equal(new Set(lines).size, lines.length, lang + ": no reason line is repeated");
  }
});

test("one blocking explanation among the five: it alone is named under the verdict", () => {
  const served = body();
  const blocking = served.explanationReasons.filter((e) => e.explanation === "waiting_not_working");
  assert.equal(blocking.length, 1);
  for (const lang of ["en", "fr"] as const) {
    const lines = reasonLines({ ...served, explanationReasons: blocking }, lang);
    assert.equal(lines.length, 1, lang);
    assert.ok(lines[0]!.includes(nameOf("waiting_not_working", lang)), lang + ": " + lines[0]);
  }
});
