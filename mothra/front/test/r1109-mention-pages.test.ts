// R-1109, group 6 (design D7, author 27/12): the mention on the WIP-age and WIP cycle time pages, and the statement of a sheet whose mention
// the server withholds. Written by the tester before the code. Invented values.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { createIntl } from "react-intl";

import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours, wipCycleTimeBody } from "@mothra/contract";

import { Fiche } from "../src/composants/Fiche.ts";
import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { FicheWipCycleTime } from "../src/composants/FicheWipCycleTime.ts";
import { shortDate } from "../src/i18n/dates.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const LANGUAGES: readonly Langue[] = ["fr", "en"];
const FIRST_READ = "2026-10-30";
const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as never;
const value = (x: number) => ({ state: "value", value: x });
const history = (...entries: Array<[string, number, string]>) => entries.map(([code, v, setOn]) => ({ code, value: v, setOn })) as never;
const served = (body: object, chart: string) => ({ ...body, id: "sheet-1", state: "published", publishedOn: "2026-11-21", dataset: "synthetic", chart, scope: "product" });

const AGE_CODES: Array<[string, number]> = [["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]];
function ageSheet(withMention: boolean) {
  const entries = AGE_CODES.map(([code, v]): [string, number, string] => [code, v, withMention && code === "wip_inflow_ratio_min" ? "2026-11-05" : "2026-10-27"]);
  return served(corpsAgeTravailEnCours({
    chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: FIRST_READ, historique: history(...entries),
    vue: view("v_wip_flow_weekly", [{ week: "pooled_year", started_n: value(40), finished_n: value(30), abandoned_n: value(12) }]), empreinte: "f".repeat(64),
  }), "wip_age");
}

const CYCLE_ENDS = ["2026-05-31", "2026-06-30"];
function cycleSheet(withMention: boolean) {
  const rank: Array<[string, number, string]> = withMention ? [["wip_cycle_rank_min", 0.6, "2026-10-20"], ["wip_cycle_rank_min", 0.5, "2026-11-05"]] : [["wip_cycle_rank_min", 0.5, "2026-10-27"]];
  const others: Array<[string, number]> = [["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]];
  return served(wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-07-05", firstReading: FIRST_READ, fingerprint: "f".repeat(64),
    history: history(...rank, ...others.map(([code, v]): [string, number, string] => [code, v, "2026-10-27"])),
    ageView: view("v_wip_age_monthly", CYCLE_ENDS.map((month_end) => ({ month_end, wip_n: value(40), start_unknown_n: value(6) }))),
    cycleView: view("v_wip_cycle_time_monthly", CYCLE_ENDS.map((month_end) => ({ month_end, finished_n: value(30), median_cycle_days: value(20), p85_cycle_days: value(40) }))),
  }), "wip_cycle_time");
}

const render = (component: unknown, fiche: unknown, langue: Langue): string =>
  rendre(h(component as never, { fiche, methodeOuverte: true }), langue).replaceAll("&#x27;", "'");
// The lines of the threshold list of a WIP page, by code: their text.
const lines = (html: string): Map<string, string> => new Map([...html.matchAll(/<li\b[^>]*data-seuil="([^"]+)"[^>]*>(.*?)<\/li>/g)].map((m) => [m[1]!, texte(m[2]!.replaceAll("><", "> <"))]));
const catalogue = (langue: Langue) => catalogues[langue] as Record<string, string>;
const badge = (html: string) => /data-etat="([^"]+)"/.exec(html)?.[1];

function modifiedLine(langue: Langue): string {
  const intl = createIntl({ locale: langue, messages: catalogues[langue] });
  return intl.formatMessage({ id: "fiche.thresholdModifiedLine" }, { value: intl.formatNumber(0.6), date: shortDate(intl, "2026-10-20") });
}

const PAGES = [
  ["WIP age", FicheAgeTravail, ageSheet, "wip_inflow_ratio_min", { fr: () => "Seuil fixé après lecture, le 5 nov. 2026. Aucune valeur avant.", en: () => "Threshold fixed after reading, on Nov 5, 2026. No value before." }],
  ["WIP cycle time", FicheWipCycleTime, cycleSheet, "wip_cycle_rank_min", { fr: () => modifiedLine("fr"), en: () => modifiedLine("en") }],
] as const;

for (const [name, component, sheet, code, expected] of PAGES) {
  test("the " + name + " page shows the mention under the line of its threshold and on no other, in both languages", () => {
    for (const langue of LANGUAGES) {
      const withIt = render(component, sheet(true), langue);
      const without = render(component, sheet(false), langue);
      const found = lines(withIt);
      const plainLines = lines(without);
      const mention = expected[langue]();
      assert.ok(plainLines.get(code) !== undefined, "control: the line of " + code);
      assert.ok(found.get(code)!.includes(mention), langue + ": " + found.get(code));
      for (const [other, line] of found) if (other !== code) assert.equal(line, plainLines.get(other), langue + " " + other);
      assert.equal(texte(withIt).split(mention).length, 2, langue + ": once on the page");
      assert.equal(badge(withIt), badge(without), langue + ": the same verdict");
    }
  });

  test("the " + name + " page with a masked verdict and no mention sent shows no sentence in its place (green before the code)", () => {
    for (const langue of LANGUAGES) {
      const text = texte(render(component, { ...sheet(false), verdict: "masked" }, langue));
      for (const key of ["fiche.method.thresholdsStatementFlagged", "fiche.thresholdFirstSetAfterReadingLine", "fiche.thresholdModifiedLine"]) {
        assert.ok(!text.includes(catalogue(langue)[key]!.split("{")[0]!.trim()), langue + " " + key);
      }
    }
  });
}

// The server withholds the mention and says so in the method face; the page only follows the field.
const CLAIM = /before any reading|avant toute lecture/i;
const AT_LEAST_ONE = { en: "At least one of them was fixed after the data were first read.", fr: "Au moins un l'a été après la première lecture des données." } as const;
const WITHHELD: Array<[string, unknown, () => unknown]> = [
  ["published sheet with a masked measure", Fiche, () => {
    const base = ficheSimulee();
    return ficheSimulee({ state: "published", publishedOn: "2026-11-21", method: { ...base.method, thresholdFixedAfterReading: true } } as never);
  }],
  ["hypothesis 1 with a masked verdict", FicheConviction, () => {
    const base = ficheH1("masked") as unknown as { method: object };
    return { ...base, method: { ...base.method, thresholdFixedAfterReading: true } };
  }],
];

for (const [name, component, fiche] of WITHHELD) {
  test("the page of a " + name + " says that a threshold was fixed after the reading, with no mention under any threshold", () => {
    for (const langue of LANGUAGES) {
      const html = render(component, fiche(), langue);
      assert.ok(texte(html).includes(AT_LEAST_ONE[langue]), langue);
      assert.doesNotMatch(texte(html), CLAIM, langue);
      assert.ok(!html.includes("fiche-seuil-modifie"), langue + ": no line under a threshold");
    }
  });
}
