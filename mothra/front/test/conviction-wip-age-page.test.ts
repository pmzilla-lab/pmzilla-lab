// The WIP-age conviction (change mothra-conviction-wip-age), task 7.2, front side: the page of the kind `wip_age`, its catalogue texts, its place in the menu and in the team form.
// Written before the code; red until task 7.2 exposes the kind with its page (design D11, exposure of the kind; the hidden-kind cases of conviction-wip-age-cache.test.ts fall in the same commit, as
// their header says). Every body shown here is produced by `corpsAgeTravailEnCours` of the contract on synthetic rows of the weekly view: never written by hand. Invented figures, no team, no key.
// Interface the rows expect (task 7.2): `mothra/front/src/composants/FicheAgeTravail.ts` exports `FicheAgeTravail({ fiche })`, where `fiche` is the body served (verdict, reasons, inflowOutflow, explanations,
// limits, ...) with `id`, `state`, `dataset`; it renders a badge `data-etat="<verdict>"`, the limits and the explanations as received, and computes nothing.
// Scenarios: "Limit on every sheet", "Front receives computed body", "Real dataset before the gate" (front side), "Kind hidden before its page" (reversed from 7.2 on).
// Replaces: the hidden-kind cases of conviction-wip-age-cache.test.ts (front). Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement as h } from "react";

import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";
import type { SheetChart } from "@mothra/contract/listes-fiche";
import type { LigneReponse, ReponseVue } from "@mothra/contract";
import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours } from "@mothra/contract";

import { convictionsServies } from "../src/Application.ts";
import { convictionDuHash } from "../src/api/adresse.ts";
import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { GENRES_DE_PORTEE_PRODUIT, graphiquesOfferts } from "../src/pages/PageTableau.ts";
import { rendre } from "./rendu.ts";

// The text of a markup fragment, tags removed; the text nodes are joined with a space, so adjacent cells never fuse into one token.
const texte = (html: string): string => html.replace(/<[^>]*>/g, " ");

const FRONT = new URL("..", import.meta.url).pathname;
const en = catalogues.en;
const fr = catalogues.fr;
const WIP = "wip_age" as unknown as SheetChart;

// ---- the texts of design D10 (validated by R-20261219-13): looked up by their text, never by an invented key ---------------------------------------
const D10: Array<[string, string, string]> = [
  ["wip_age", "We start more than we finish, and the work in progress ages.", "On démarre plus qu'on ne finit, et le travail en cours vieillit."],
  ["wip_inflow_outflow", "started, finished and abandoned items per week", "éléments démarrés, terminés et abandonnés par semaine"],
  ["wip_age_snapshot", "age of the work in progress at each month end", "âge du travail en cours à chaque fin de mois"],
  ["started", "started", "démarrés"],
  ["finished", "finished", "terminés"],
  ["abandoned", "abandoned after the start", "abandonnés après le démarrage"],
  ["net_flow", "started minus exits", "démarrés moins sorties"],
  ["atypical", "older than the P85 cycle time", "plus vieux que le P85 du cycle time"],
  ["dormant_items_inflate_wip", "forgotten items may swell the stock", "des éléments oubliés peuvent gonfler le stock"],
  ["waiting_not_working", "items may age while waiting, not because of starts", "les éléments peuvent vieillir en attente, pas à cause des démarrages"],
  ["larger_items_started", "items started lately may be larger", "les éléments démarrés récemment peuvent être plus gros"],
  ["capacity_change", "capacity may have changed; not measurable without personal data", "la capacité a pu changer ; non mesurable sans donnée individuelle"],
  ["seasonal_dip", "a holiday period may lower finishes", "une période de congés peut faire baisser les sorties"],
  ["correlation_not_causation", "a correlation, not a cause", "une corrélation, pas une cause"],
  ["start_unknown_left_out", "items in progress without a known start, left out", "éléments en cours sans démarrage connu, écartés"],
  ["dormant_shown_apart", "dormant items shown apart", "éléments dormants montrés à part"],
  ["history_truncated", "some histories start after the first state", "certains historiques commencent après le premier état"],
  ["start_coverage_too_low", "too few items in progress with a known start", "trop peu d'éléments en cours avec un démarrage connu"],
  ["statistic_under_floor", "statistic on too few items", "statistique sur trop peu d'éléments"],
  ["definition_changed_in_window", "a definition changed inside the window", "une définition a changé dans la fenêtre"],
  ["inflow_ratio_neutral", "neutral zone: no statement on the balance of the flow", "zone neutre : aucune déclaration sur l'équilibre du flux"],
];
const MOT_CAUSAL = /\bcauses?\b|\bcause de\b|provoque/i;
// The one validated D10 sentence that holds the word "cause" in a negation ("pas à cause des démarrages"): taken out of the examined text, exactly; the identical comparison above keeps its text unchanged.
const PHRASE_D10_VALIDEE = "les éléments peuvent vieillir en attente, pas à cause des démarrages";
const examine = (s: string): string => s.replace(PHRASE_D10_VALIDEE, "");

// ---- the body, from the contract on synthetic rows ---------------------------------------------------------------------------------------------
const v = (x: number | "m") => (x === "m" ? { state: "masked" as const, threshold: 5 } : { state: "value" as const, value: x });
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
];
const SEMAINES: Array<[string, number | "m", number | "m", number | "m"]> = [["2026-W40", 12, 9, 5], ["2026-W41", 15, 10, 6], ["2026-W42", 11, 8, "m"], ["pooled_year", 125, 100, 30]];

function vue(): ReponseVue {
  const rows = SEMAINES.map(([week, s, f, a]) => ({ week, started_n: v(s), finished_n: v(f), abandoned_n: v(a) }) as unknown as LigneReponse);
  return { view: "v_wip_flow_weekly", threshold: 5, columns: [], rows, sources: ["flow"] } as unknown as ReponseVue;
}

function fiche(verdict?: string, jeu: "synthetic" | "real" = "synthetic") {
  const corps = corpsAgeTravailEnCours({
    chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: SEPT.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })), vue: vue(), empreinte: "f".repeat(64),
  });
  return { ...corps, ...(verdict === undefined ? {} : { verdict }), id: "fiche-age-1", state: "published", publishedOn: "2026-12-15", dataset: jeu, chart: "wip_age", scope: "product" };
}

function page(f: ReturnType<typeof fiche>, langue: Langue = "en"): string {
  return rendre(h(FicheAgeTravail as never, { fiche: f }), langue).replaceAll("&#x27;", "'");
}

const VERDICTS = ["supported", "contradicted", "inconclusive", "insufficient_data"];

// ---- scenario Limit on every sheet ------------------------------------------------------------------------------------------------------------
test("scenario Limit on every sheet: the page shows the limit correlation_not_causation next to the badge of every verdict", () => {
  const limite = en["fiche.limit.correlation_not_causation"] ?? "a correlation, not a cause";
  for (const verdict of VERDICTS) {
    const html = page(fiche(verdict));
    const badge = html.search(new RegExp('<span class="badge[^"]*" data-etat="' + verdict + '"'));
    assert.ok(badge >= 0, verdict + ": badge");
    const dans = texte(html).includes(limite) ? html.indexOf(limite) : -1;
    assert.ok(dans >= 0, verdict + ": the limit text");
    assert.ok(Math.abs(dans - badge) < 1200, verdict + ": the limit is next to the verdict");
  }
});

test("scenario Limit on every sheet: the texts of design D10 are in both catalogues, in the language of each, and no causal word outside the limit", () => {
  const valeursEn = new Set(Object.values(en));
  const valeursFr = new Set(Object.values(fr));
  for (const [code, anglais, francais] of D10) {
    assert.ok(valeursEn.has(anglais), "en: " + code);
    assert.ok(valeursFr.has(francais), "fr: " + code);
    if (code !== "correlation_not_causation") {
      assert.doesNotMatch(anglais, MOT_CAUSAL, code);
      assert.doesNotMatch(examine(francais), MOT_CAUSAL, code);
    }
  }
  // Every catalogue entry the kind adds (its key names the kind) is checked, not only the validated list.
  for (const [nom, catalogue] of [["en", en], ["fr", fr]] as const) {
    for (const [cle, valeur] of Object.entries(catalogue)) {
      if (/wip/i.test(cle) && !/correlation_not_causation/.test(cle)) assert.doesNotMatch(examine(valeur), MOT_CAUSAL, nom + " " + cle);
    }
  }
});

test("scenario Limit on every sheet: key parity, English and French, for every key of the kind, with the same parameters", () => {
  const cles = (c: Record<string, string>) => Object.keys(c).filter((k) => /wip/i.test(k)).sort();
  assert.ok(cles(en).length >= D10.length - 1, "the keys of the kind exist");
  assert.deepEqual(cles(fr), cles(en));
  for (const k of cles(en)) assert.deepEqual([...fr[k].matchAll(/\{\s*(\w+)/g)].map((m) => m[1]).sort(), [...en[k].matchAll(/\{\s*(\w+)/g)].map((m) => m[1]).sort(), k);
});

test("no text of the page holds a team, a person or a ticket key", () => {
  const html = texte(page(fiche()));
  assert.doesNotMatch(html, /\b[A-Z][A-Z0-9]+-\d+\b/, "no ticket key");
  assert.doesNotMatch(html, /équipe|team [A-Z]\b/i);
});

// ---- scenario Front receives computed body -----------------------------------------------------------------------------------------------------
test("scenario Front receives computed body: the page renders the body as served, the five explanations not measurable, a masked cell as the catalogue's masked state", () => {
  const html = page(fiche());
  const t = texte(html);
  for (const code of ["dormant_items_inflate_wip", "waiting_not_working", "larger_items_started", "capacity_change", "seasonal_dip"]) {
    assert.ok(t.includes(D10.find((d) => d[0] === code)![1]), code);
  }
  assert.match(html, /data-etat="insufficient_data"/, "the verdict of slice 0 as the contract computed it");
  assert.match(html, /data-state="masked"/, "a masked cell");
  assert.ok(t.includes(en["cellState.masked"]));
  for (const semaine of ["2026-W40", "2026-W41", "2026-W42"]) assert.ok(t.includes(semaine), semaine);
  assert.ok(t.includes("-2"), "the net flow of the first week, as served");
});

test("scenario Front receives computed body: a static test finds no count, age, statistic, state or verdict computed in the front or in a route formatting", () => {
  const code = readFileSync(FRONT + "src/composants/FicheAgeTravail.ts", "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/[^\n]*/g, "");
  assert.doesNotMatch(code, /\bMath\.|\.reduce\(|\.sort\(|\+=|-=/, "no arithmetic on served figures");
  assert.doesNotMatch(code, /\.value\s*[-+*/]\s*\w|\w\s*[-+*/]\s*\w*\.value\b/, "no operation on a cell value");
  for (const litteral of ["supported", "contradicted", "inconclusive", "insufficient_data", "ruled_out", "not_measurable"]) {
    assert.doesNotMatch(code, new RegExp('===?\\s*"' + litteral + '"'), "no verdict or state decided in the front: " + litteral);
  }
});

// ---- scenario Real dataset before the gate (front) ---------------------------------------------------------------------------------------------
test("scenario Real dataset before the gate: wip_age is a product-level kind of the front, never served on the real dataset, never in the list of the kinds served on it", () => {
  assert.ok((SHEET_CHARTS as readonly string[]).includes("wip_age"), "in the contract's closed list from 7.2");
  assert.ok(GENRES_DE_PORTEE_PRODUIT.includes(WIP));
  assert.deepEqual([...GENRES_DE_PORTEE_PRODUIT].sort(), ["epic_governance_wait", "wip_age", "wip_cycle_time"]);
  assert.ok(convictionsServies(false).includes(WIP), "served on the synthetic dataset");
  assert.ok(!convictionsServies(true).includes(WIP), "not served on the real dataset");
  assert.ok(!convictionsServies(true, [...SHEET_CHARTS]).includes(WIP));
});

test("scenario Real dataset before the gate: the team form shows no choice for wip_age, never a team-scope creation", () => {
  assert.ok(!graphiquesOfferts(true).includes(WIP), "not offered as an enabled kind on the real dataset");
  assert.ok(!graphiquesOfferts(false).includes(WIP), "a product-level kind is never offered as a team-scope kind");
  assert.ok(en["fiche.mention.product_level"] !== undefined);
});

test("the address of a page of the kind is a route from 7.2 on, and the kinds of the guard test of the real dataset are those it lists (T4: that test is not touched)", () => {
  assert.deepEqual(convictionDuHash("#/conviction/wip_age"), { genre: "wip_age" });
});
