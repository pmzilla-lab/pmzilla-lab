// The written conclusion at the head of the two product sheets (R-835 task 3.3, change mothra-public-demo-rebondine, design D6; requirement "A product sheet opens on
// its written conclusion"). Written before the code; red until FicheAgeTravail and FicheWipCycleTime show the `effect` of the served sheet at their head.
// Every body comes from the contract on synthetic rows. Invented figures, no team, no key.
// Replaces: nothing. Removal: permanent while the two kinds are served.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours, wipCycleTimeBody } from "@mothra/contract";
import type { LigneReponse, ReponseVue } from "@mothra/contract";

import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { FicheWipCycleTime } from "../src/composants/FicheWipCycleTime.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

// The two sentences of design D6, seeded as the field `effect`.
const AGE_SENTENCE = "This is not true at the scale of the product: it finishes about as many items as it starts.";
const CYCLE_SENTENCE = "This is not true at the scale of the product: more work in progress does not go with a longer cycle time.";
const ADDRESS = "#/tableau?team=0123456789abcdef";

const value = (x: number) => ({ state: "value" as const, value: x });
const served = { state: "published", publishedOn: "2026-12-15", dataset: "synthetic", scope: "product" };

function ageSheet(effect: string) {
  const rows = ([["2026-W40", 12, 9, 5], ["pooled_year", 125, 100, 30]] as const).map(
    ([week, s, f, a]) => ({ week, started_n: value(s), finished_n: value(f), abandoned_n: value(a) }) as unknown as LigneReponse,
  );
  const body = corpsAgeTravailEnCours({
    chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: ([["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]] as const)
      .map(([code, v]) => ({ code, value: v, setOn: "2026-12-10" })),
    vue: { view: "v_wip_flow_weekly", threshold: 5, columns: [], rows, sources: ["flow"] } as unknown as ReponseVue,
    empreinte: "f".repeat(64),
  });
  return { ...body, ...served, id: "sheet-age", chart: "wip_age", effect: { text: effect, lang: "en" as const } };
}

function cycleSheet(effect: string) {
  const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as never;
  const ends = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31"];
  const body = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-04-05", firstReading: null, fingerprint: "f".repeat(64),
    history: ([["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]] as const).map(([code, v]) => ({ code, value: v, setOn: "2026-04-01" })),
    ageView: view("v_wip_age_monthly", ends.map((month_end, i) => ({ month_end, wip_n: value(10 + i), start_unknown_n: value(0) }))),
    cycleView: view("v_wip_cycle_time_monthly", ends.map((month_end, i) => ({ month_end, finished_n: value(31 + i), median_cycle_days: value(101 + i), p85_cycle_days: value(201 + i) }))),
  });
  return { ...body, ...served, id: "sheet-cycle", chart: "wip_cycle_time", effect: { text: effect, lang: "en" as const } };
}

const SHEETS = [
  { kind: "wip_age", sentence: AGE_SENTENCE, render: (effect: string, lang: Langue) => rendre(h(FicheAgeTravail as never, { fiche: ageSheet(effect) }), lang) },
  { kind: "wip_cycle_time", sentence: CYCLE_SENTENCE, render: (effect: string, lang: Langue) => rendre(h(FicheWipCycleTime as never, { fiche: cycleSheet(effect) }), lang) },
];

// The links of a markup fragment, each with its tag and content.
const links = (html: string): string[] => html.match(/<a\b[^>]*>[\s\S]*?<\/a>/g) ?? [];

for (const { kind, sentence, render } of SHEETS) {
  test("scenario Conclusion at the head: " + kind + " shows its conclusion once, before the evidence, with no link", () => {
    for (const lang of ["en", "fr"] as const) {
      const html = render(sentence, lang);
      const at = html.indexOf(sentence);
      assert.ok(at >= 0, lang + ": the conclusion is shown, as its author wrote it");
      assert.equal(html.indexOf(sentence, at + 1), -1, lang + ": shown once");
      const evidence = html.indexOf("<table");
      assert.ok(evidence >= 0, lang + ": the evidence is on the page");
      assert.ok(at < evidence, lang + ": before the evidence");
      assert.ok(links(html).every((a) => !a.includes(sentence)), lang + ": the conclusion is not in a link");
    }
  });

  test("scenario Conclusion at the head: " + kind + " keeps the language of the author in the other locale", () => {
    const html = render(sentence, "fr");
    assert.match(html, new RegExp('lang="en"[^>]*>' + sentence.slice(0, 40)), "the English text is marked as English on the French page");
  });

  test("scenario Address stays text: " + kind + " shows an address written in the conclusion as text, with no link", () => {
    const written = "See " + ADDRESS;
    const html = render(written, "en");
    assert.ok(html.includes(written), "shown as text");
    assert.ok(!html.includes('href="' + ADDRESS), "no link to the address");
    assert.ok(links(html).every((a) => !a.includes(ADDRESS)), "the address is not in a link");
  });
}
