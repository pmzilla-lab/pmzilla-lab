// R-1108, defects G1 1, 3, 4, 6 and 8 of the screen captures of 26/12, against DESIGN.md. Written before the code: red until the front is fixed.
// Markup and stylesheet only, no browser: what a screen really looks like (cut words, alignment at 320) stays to be seen on the captures.
// Interface the rows expect: a label that wraps a checkbox carries the class `checkbox-label`. Synthetic rows only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { corpsAgeTravailEnCours, KIND_AGE_TRAVAIL_EN_COURS, wipCycleTimeBody } from "@mothra/contract";

import { sourceComptesHttp, optionsComptes } from "../src/api/comptes.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { BacklogConviction } from "../src/composants/BacklogConviction.ts";
import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { FicheMethode } from "../src/composants/FicheMethode.ts";
import { FicheWipCycleTime } from "../src/composants/FicheWipCycleTime.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageComptes } from "../src/pages/PageComptes.ts";
import { CAS_H1, ficheH1 } from "./fiches-h1.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { rendre } from "./rendu.ts";

const LANGUAGES = ["en", "fr"] as const;
const CSS = readFileSync(new URL("../src/styles/styles.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const RULES = [...CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1]!.split(",").map((s) => s.trim()), body: m[2]! }));
// The declarations of every rule that names the selector, in the order of the sheet, media blocks included.
const declarations = (selector: string): string => RULES.filter((r) => r.selectors.includes(selector)).map((r) => r.body).join(";");

// ---- defect 1: the attachment signal is computed for hypothesis 5 only ----------------------------------------------------------------------------

test("R-1108 defect 1: a hypothesis 1 sheet has no attachment signal row, whatever its state", () => {
  for (const lang of LANGUAGES) {
    for (const kase of CAS_H1) {
      const html = rendre(h(FicheConviction, { fiche: ficheH1(kase) }), lang);
      assert.match(html, /data-explication="/, lang + " " + kase + ": the competing explanations stay");
      assert.doesNotMatch(html, /data-signal="/, lang + " " + kase);
      assert.ok(!html.includes(catalogues[lang]["fiche.signal.notRaised"]!), lang + " " + kase);
    }
  }
});

test("R-1108 defect 1: a backlog sheet has no attachment signal row", () => {
  const quarter = (n: number) => ({ year: 2026, quarter: n });
  const sheet = {
    id: "7", state: "published", publishedOn: "2026-12-15", verdict: "not_settled",
    explanations: [{ name: "unplanned_work", state: "not_measurable", reason: "defects_team_coverage_insufficient" }],
    attachmentSignalShown: false, attachmentSignalReasons: [], managementQuestion: "predictability",
    backlog: { quarter: "2026-07-01", ageMeanDays: { state: "value", value: 40 }, ageMedianDays: { state: "value", value: 35 } },
    method: { method: "backlog_size_and_age", hypothesis: "h2", version: 1, dataDate: "2026-12-14", scope: { level: "team" }, period: { quarters: [quarter(1), quarter(2), quarter(3)] } },
  } as unknown as ReponseFiche;
  for (const lang of LANGUAGES) {
    const html = rendre(h(BacklogConviction, { fiche: sheet }), lang);
    assert.match(html, /data-explication="unplanned_work"/, lang);
    assert.doesNotMatch(html, /data-signal="/, lang);
  }
});

test("R-1108 defect 1, guard: a hypothesis 5 sheet keeps the signal row, where the signal is computed", () => {
  for (const lang of LANGUAGES) assert.match(rendre(h(FicheConviction, { fiche: ficheH5("confirmed") }), lang), /data-signal="not_raised"/, lang);
});

// ---- defect 3: no word cut in the middle ----------------------------------------------------------------------------------------------------------

test("R-1108 defect 3: no rule of the stylesheet lets a word break anywhere", () => {
  const offenders = RULES.filter((r) => /overflow-wrap:\s*anywhere|word-break:\s*break-all/.test(r.body)).map((r) => r.selectors.join(", "));
  assert.deepEqual(offenders, []);
});

test("R-1108 defect 3, guard: a wide table scrolls inside its container instead of widening the page", () => {
  assert.match(declarations(".tableau-conteneur"), /overflow-x:\s*auto/);
});

// The class of every element that holds a table, from the outermost to the closest; one entry per table of the markup.
function ancestorsOfTables(html: string): string[][] {
  const stack: string[] = [];
  const found: string[][] = [];
  for (const [, closing, name, attributes] of html.matchAll(/<(\/?)([a-z][a-z0-9]*)\b([^>]*)>/g)) {
    if (closing) stack.pop();
    else {
      if (name === "table") found.push([...stack]);
      if (!attributes!.endsWith("/") && !["br", "hr", "img", "input"].includes(name!)) stack.push(/\bclass="([^"]*)"/.exec(attributes!)?.[1] ?? "");
    }
  }
  return found;
}

test("R-1108 defect 3: on the open method face, the tables of thresholds, coverage and insufficient samples each scroll in a container", () => {
  const method = { ...ficheH1("insufficient_sample").method, maskedCells: [], insufficientSamples: ["lead_median_days@pooled_year"] };
  for (const lang of LANGUAGES) {
    const html = rendre(h(FicheMethode, { methode: method, id: "method" }), lang);
    assert.match(html, /data-tableau="seuils"/, lang);
    assert.match(html, /data-tableau="insuffisants"/, lang);
    const tables = ancestorsOfTables(html);
    assert.equal(tables.length, 3, lang + ": thresholds, coverage, insufficient samples");
    const outside = tables.flatMap((classes, rank) => (classes.some((c) => c.split(" ").includes("tableau-conteneur")) ? [] : [rank]));
    assert.deepEqual(outside, [], lang + ": tables outside .tableau-conteneur, by rank");
  }
});

// ---- defect 4: a checkbox of normal size, its label beside it, one choice per line ----------------------------------------------------------------

test("R-1108 defect 4: the checkbox itself is not sized to the target", () => {
  const sized = RULES.filter((r) => r.selectors.some((s) => s.includes('[type="checkbox"]')) && /(?:width|height):\s*var\(--target-min\)/.test(r.body));
  assert.deepEqual(sized.map((r) => r.selectors.join(", ")), []);
});

test("R-1108 defect 4: the label of a checkbox is the target, a row of its own with the text beside the box", () => {
  const rule = declarations(".checkbox-label");
  assert.match(rule, /display:\s*flex/);
  assert.match(rule, /flex-direction:\s*row/);
  assert.match(rule, /align-items:\s*center/);
  assert.match(rule, /min-height:\s*var\(--target-min\)/);
});

test("R-1108 defect 4: every role box of the accounts page is wrapped in such a label, with its text", async () => {
  const fetchList = (async () => new Response(JSON.stringify({ accounts: [] }), { status: 200, headers: { "content-type": "application/json" } })) as typeof fetch;
  const source = sourceComptesHttp(() => "admin-a", fetchList);
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  await client.prefetchQuery(optionsComptes(source.lister));
  const html = rendre(h(QueryClientProvider, { client }, h(PageComptes, { source })), "fr");
  const boxes = html.match(/<input\b[^>]*type="checkbox"/g) ?? [];
  const wrapped = html.match(/<label class="[^"]*\bcheckbox-label\b[^"]*"><input\b[^>]*type="checkbox"[^>]*\/>[^<]+<\/label>/g) ?? [];
  assert.ok(boxes.length > 0, "the creation form offers boxes");
  assert.equal(wrapped.length, boxes.length);
});

test("R-1108 defect 4: each source that draws a checkbox uses the class", () => {
  for (const page of ["PageComptes", "PageSmallNumbers", "PageBigRoom"]) {
    const source = readFileSync(new URL("../src/pages/" + page + ".ts", import.meta.url), "utf8");
    assert.match(source, /type: "checkbox"/, page);
    assert.match(source, /\bcheckbox-label\b/, page);
  }
});

// ---- defect 6: the badge of a contradicted verdict has the cross and the outline of "refuted" (DESIGN.md, States) ---------------------------------

const value = (x: number) => ({ state: "value", value: x });
const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as never;
const history = (list: Array<[string, number]>) => list.map(([code, v]) => ({ code, value: v, setOn: "2026-12-10" }));

function ageSheet() {
  const rows = [["2026-W40", 12, 9, 5], ["pooled_year", 125, 100, 30]].map(([week, s, f, a]) => ({ week, started_n: value(s as number), finished_n: value(f as number), abandoned_n: value(a as number) }));
  const body = corpsAgeTravailEnCours({
    chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null, empreinte: "f".repeat(64),
    historique: history([["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]]),
    vue: view("v_wip_flow_weekly", rows),
  });
  return { ...body, verdict: "contradicted", id: "sheet-age", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_age", scope: "product" };
}

function cycleSheet() {
  const ends = ["2026-05-31", "2026-06-30"];
  const body = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-07-05", firstReading: null, fingerprint: "f".repeat(64),
    history: history([["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]]) as never,
    ageView: view("v_wip_age_monthly", ends.map((month_end) => ({ month_end, wip_n: value(10), start_unknown_n: value(0) }))),
    cycleView: view("v_wip_cycle_time_monthly", ends.map((month_end) => ({ month_end, finished_n: value(31), median_cycle_days: value(101), p85_cycle_days: value(201) }))),
  });
  return { ...body, verdict: "contradicted", id: "sheet-cycle", state: "published", publishedOn: "2026-07-06", dataset: "synthetic", chart: "wip_cycle_time", scope: "product" };
}

test("R-1108 defect 6: the contradicted badge of both work in progress sheets has the cross icon and the solid outline", () => {
  const sheets = [["wip_age", FicheAgeTravail, ageSheet()], ["wip_cycle_time", FicheWipCycleTime, cycleSheet()]] as const;
  for (const lang of LANGUAGES) {
    for (const [kind, component, sheet] of sheets) {
      const html = rendre(h(component as never, { fiche: sheet }), lang);
      const badge = /<span class="badge[^"]*"[^>]*data-etat="contradicted"[^>]*>(?:<span[^>]*><\/span>)?/.exec(html)?.[0] ?? "";
      assert.ok(badge !== "", kind + " " + lang + ": badge");
      assert.match(badge, /data-contour="solid"/, kind + " " + lang);
      assert.match(badge, /data-icone="cross" aria-hidden="true"/, kind + " " + lang);
    }
  }
});

// ---- defect 8: the pills of the competing explanations stand in one column, the names are not cut --------------------------------------------------

test("R-1108 defect 8: the state pills share one column from one row to the next", () => {
  const row = /grid-template-columns:\s*([^;]+)/.exec(declarations(".explication-ligne"))?.[1]?.trim() ?? "";
  assert.ok(row !== "", "the row keeps a grid");
  // Each row is its own grid: a track sized by its content moves the pill from row to row, unless the rows take the tracks of the list (subgrid).
  if (!row.startsWith("subgrid")) assert.doesNotMatch(row, /\bauto\b|max-content|fit-content/);
});

test("R-1108 defect 8: at a narrow width the name of an explanation keeps whole words", () => {
  const templates = [".explication-ligne", ".explications-liste"].flatMap((s) => [...declarations(s).matchAll(/grid-template-columns:\s*([^;]+)/g)].map((m) => m[1]!.trim()));
  const oneColumn = templates.some((t) => t === "1fr" || t === "minmax(0, 1fr)" || t === "100%");
  const nameKeepsItsWidth = templates.filter((t) => !t.startsWith("subgrid")).every((t) => !t.startsWith("minmax(0"));
  assert.ok(oneColumn || nameKeepsItsWidth, "one column at a narrow width, or a first track that cannot shrink under its longest word: " + templates.join(" | "));
});
