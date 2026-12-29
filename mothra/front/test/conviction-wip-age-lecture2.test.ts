// Slice 1 of mothra-conviction-wip-age, task 10.3: the front rendering of reading 2 as served (spec "Reading 2, age of the work in progress"), written before the code.
// The body is produced by `corpsAgeTravailEnCours` on synthetic rows of the views, never written by hand. Invented figures, no team, no key.
// Texts of design D10 compared as validated. Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { createIntl } from "react-intl";

import { corpsAgeTravailEnCours } from "@mothra/contract";

import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { shortDate } from "../src/i18n/dates.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

const v = (x: number | "m") => (x === "m" ? { state: "masked" as const, threshold: 5 } : { state: "value" as const, value: x });
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
];
const reponse = (view: string, rows: unknown[]) => ({ view, threshold: 5, columns: [], rows, sources: ["flow"] });
const FINS = ["2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"];

// `premiere`: the median ages of the first month end, masked by the option of masking ("m") or NULL in the view, on too few items ("n").
function page(premiere: "m" | "n" = "m"): string {
  const absent = premiere === "n" ? { state: "no_data" as const } : v("m");
  const corps = corpsAgeTravailEnCours({
    chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: SEPT.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })),
    vue: reponse("v_wip_flow_weekly", [{ week: "pooled_year", started_n: v(125), finished_n: v(100), abandoned_n: v(30) }]),
    vueMensuelle: reponse("v_wip_age_monthly", FINS.map((month_end, i) => ({
      month_end, wip_n: v(143), atypical_n: v(137), dormant_n: v(131), start_unknown_n: v(17), defects_wip_n: v(9),
      median_age_days: i === 0 ? absent : v(211 + 9 * i), p85_age_days: v(397), median_age_without_atypical_days: i === 0 ? absent : v(151 + 7 * i),
    }))),
    vueReference: reponse("v_wip_cycle_time_reference", [{ period: "pooled_year", p85_cycle_days: v(149) }]),
    empreinte: "f".repeat(64),
  } as never);
  return rendre(h(FicheAgeTravail as never, { fiche: { ...corps, id: "fiche-age-2", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_age", scope: "product" } }), "en");
}

test("reading 2 is shown as served: caption, every month end, counts, median and P85 age, atypical and dormant lines", () => {
  const texte = page().replace(/<[^>]*>/g, " ");
  assert.ok(texte.includes("age of the work in progress at each month end"));
  const intl = createIntl({ locale: "en", messages: catalogues.en });
  for (const fin of FINS) assert.ok(texte.includes(shortDate(intl, fin)), fin);
  for (const chiffre of ["143", "137", "131", "397", "274"]) assert.match(texte, new RegExp("\\b" + chiffre + "\\b"), chiffre);
  assert.ok(texte.includes("older than the P85 cycle time"));
  assert.ok(texte.includes("dormant items shown apart"));
  assert.ok(texte.includes("items in progress without a known start, left out"));
});

test("a masked month-end statistic is shown as masked, never a number, and without the note statistic on too few items", () => {
  const html = page("m");
  assert.match(html, /data-state="masked"/);
  assert.ok(!html.replace(/<[^>]*>/g, " ").includes("statistic on too few items"), "no note for a cell that masking hides");
});

test("a month-end statistic NULL on too few items is shown as no data, never masked nor a number, with the note statistic on too few items", () => {
  const html = page("n");
  assert.match(html, /data-state="no_data"/);
  assert.doesNotMatch(html, /data-state="masked"/);
  assert.ok(html.replace(/<[^>]*>/g, " ").includes("statistic on too few items"));
});
