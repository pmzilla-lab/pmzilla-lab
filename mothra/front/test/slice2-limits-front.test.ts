// The two limits of slice 2 left out of Golem (decision of the author, 26/12): the WIP-age and WIP-cycle-time sheets cannot be contested on screen, and a
// correction cannot rewrite on screen the effect or the cause taken from the former version. The screen shows no control and no link for either.
// The source given to the page offers every action, so that an absence is the page's own. Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours, wipCycleTimeBody } from "@mothra/contract";
import type { LigneReponse, ReponseVue } from "@mothra/contract";

import { ADRESSE_FICHES, adresseFiche } from "../src/api/adresse.ts";
import type { SourceCycleFiche } from "../src/api/cycleFiche.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { PageFiche } from "../src/pages/PageFiche.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const done = async () => ({ ok: true as const });
const cycle: SourceCycleFiche = { lister: async () => [], relire: done, publier: done, contest: done, withdraw: done, correct: done, toReview: async () => [] };

const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as unknown as ReponseVue;
const count = (value: number) => ({ state: "value" as const, value });

function ageSheet(state: string) {
  const rows = ["2026-W40", "2026-W41", "pooled_year"].map((week) => ({ week, started_n: count(12), finished_n: count(9), abandoned_n: count(6) }) as unknown as LigneReponse);
  const thresholds = [["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]] as const;
  const body = corpsAgeTravailEnCours({
    chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: thresholds.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })), vue: view("v_wip_flow_weekly", rows), empreinte: "f".repeat(64),
  });
  return { ...body, id: "7", state, publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_age", scope: "product" };
}

function cycleTimeSheet(state: string) {
  const ends = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"];
  const thresholds = [["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]] as const;
  const body = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-05-05", firstReading: null, fingerprint: "f".repeat(64),
    history: thresholds.map(([code, value]) => ({ code, value, setOn: "2026-05-01" })),
    ageView: view("v_wip_age_monthly", ends.map((month_end, i) => ({ month_end, wip_n: count(10 + i), start_unknown_n: count(0) }))),
    cycleView: view("v_wip_cycle_time_monthly", ends.map((month_end, i) => ({ month_end, finished_n: count(31 + i), median_cycle_days: count(101 + i), p85_cycle_days: count(201 + i) }))),
  });
  return { ...body, id: "7", state, publishedOn: "2026-05-06", dataset: "synthetic", chart: "wip_cycle_time", scope: "product" };
}

function page(sheet: unknown, lang: Langue): string {
  const read = async () => sheet as ReponseFiche;
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  client.setQueryData(optionsFiche(read, "7").queryKey, sheet as ReponseFiche);
  return rendre(h(QueryClientProvider, { client }, h(PageFiche, { id: "7", lire: read, cycle })), lang).replaceAll("&#x27;", "'");
}

const buttons = (html: string): string[] => [...html.matchAll(/<button\b[^>]*>(.*?)<\/button>/g)].map((m) => texte(m[1]!));
const links = (html: string): string[] => [...html.matchAll(/<a\b[^>]*\bhref="([^"]*)"/g)].map((m) => m[1]!);
const fields = /<(form|input|textarea|select)\b/;

for (const lang of ["en", "fr"] as const) {
  const words = catalogues[lang] as Record<string, string>;

  for (const [kind, build] of [["WIP-age", ageSheet], ["WIP-cycle-time", cycleTimeSheet]] as const) {
    for (const state of ["draft", "published"]) {
      test(`${kind} sheet, ${state} (${lang}): no contest control and no link for one`, () => {
        const html = page(build(state), lang);
        assert.deepEqual(buttons(html), [words["fiche.method.show"]]);
        assert.deepEqual(links(html), [ADRESSE_FICHES]);
        assert.doesNotMatch(html, fields);
      });
    }
  }

  test(`correction draft (${lang}): the review only, nothing to rewrite the effect or the cause`, () => {
    const html = page({ ...ficheH1("not_settled", { etat: "draft" }), id: "7", replaces: "3" }, lang);
    assert.deepEqual(buttons(html), [words["fiche.method.show"], words["fiche.action.review"]]);
    assert.doesNotMatch(html, fields);
  });

  test(`contested sheet (${lang}): withdrawal, correction and contest only, no edit of the effect or the cause`, () => {
    const contest = { id: "1", contester: "agile-lead-2", role: "agile_lead", reason: "data_error", text: "A wrong figure.", date: "2026-10-05" };
    const html = page({ ...ficheH1("not_settled", { etat: "published" }), id: "7", state: "contested", contests: [contest] }, lang);
    assert.deepEqual(buttons(html), ["fiche.method.show", "fiche.contest.withdraw", "fiche.contest.correct", "fiche.contest.submit"].map((key) => words[key]));
  });
}

// The conviction page: a WIP sheet in progress gets no link to a life cycle screen that offers it neither review nor publication.
function convictionPage(genre: "wip_age" | "wip_cycle_time" | "lead_cycle_h1", sheet: unknown, lang: Langue): string {
  const read = async () => sheet as ReponseFiche;
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  client.setQueryData(optionsFiche(read, "7").queryKey, sheet as ReponseFiche);
  return rendre(h(QueryClientProvider, { client }, h(PageConviction, { conviction: { genre, id: "7" }, lire: read, avecCycle: true })), lang).replaceAll("&#x27;", "'");
}

for (const lang of ["en", "fr"] as const) {
  const words = catalogues[lang] as Record<string, string>;

  for (const state of ["draft", "reviewed"]) {
    for (const [genre, build] of [["wip_age", ageSheet], ["wip_cycle_time", cycleTimeSheet]] as const) {
      test(`conviction page, ${genre} sheet, ${state} (${lang}): no link to review or publish`, () => {
        const html = convictionPage(genre, build(state), lang);
        assert.ok(buttons(html).includes(words["fiche.method.show"]!), "the sheet itself is shown");
        assert.ok(!links(html).includes(adresseFiche("7")));
        assert.ok(!texte(html).includes(words["fiche.cycle.open"]!));
      });
    }

    // Without this, the tests above would pass on a page that never links any sheet.
    test(`conviction page, hypothesis 1 sheet, ${state} (${lang}): the link to review or publish stays`, () => {
      const html = convictionPage("lead_cycle_h1", { ...ficheH1("not_settled", { etat: state as "draft" | "reviewed" }), id: "7" }, lang);
      assert.ok(links(html).includes(adresseFiche("7")));
      assert.ok(texte(html).includes(words["fiche.cycle.open"]!));
    });
  }
}
