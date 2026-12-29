// Task 8.4 of masking-optional (design D7, D16; scenarios "Masked", "Text and way to the setting", "Verdict given but held back"): the three texts of
// the verdict "masked" on every sheet page, with the link to the setting for the administrator alone. Written before the code by the tester agent.
// Assumptions where the spec gives none (adapt the name, never weaken): each sheet component takes "droits" as PageFiche does, the link is offered to
// who holds "manage_small_numbers", and its address is "#/reglages/petits-nombres". Every body is synthetic.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours, wipCycleTimeBody } from "@mothra/contract";

import { droitsDe } from "../src/api/comptes.ts";
import { BacklogConviction } from "../src/composants/BacklogConviction.ts";
import { Fiche } from "../src/composants/Fiche.ts";
import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { FicheGouvernance } from "../src/composants/FicheGouvernance.ts";
import { FicheWipCycleTime } from "../src/composants/FicheWipCycleTime.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { ficheGouvernance } from "./fiches-gouvernance.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { rendre } from "./rendu.ts";

const LINK = "#/reglages/petits-nombres";
const TEXTS = {
  en: {
    "conviction.badge.masked": "Not possible: masked figures",
    "conviction.finding.masked": "No verdict is possible because of masking: figures it depends on are masked.",
    "conviction.masked.setting": "Masking is set by the administrator in Settings > Small numbers. To get a verdict after changing this setting, create a new sheet.",
  },
  fr: {
    "conviction.badge.masked": "Impossible : chiffres masqués",
    "conviction.finding.masked": "Le verdict est impossible à cause du masquage : des chiffres dont il dépend sont masqués.",
    "conviction.masked.setting": "Le masquage se règle dans Réglages > Petits nombres, par l'administrateur. Pour obtenir un verdict après un changement de ce réglage, créez une nouvelle fiche.",
  },
} as const;
const NAME = { en: "Small numbers", fr: "Petits nombres" } as const;
const LANGUAGES: readonly Langue[] = ["fr", "en"];
const ADMIN = droitsDe({ id: "admin-a", roles: ["admin"], admin: true });
const OTHER = droitsDe({ id: "lead-a", roles: ["agile_lead", "author"], admin: false });

const view = (name: string, rows: unknown[]) => ({ view: name, threshold: 5, columns: [], rows, sources: ["flow"] }) as never;
const masked = { state: "masked", threshold: 5 } as const;
const history = (...entries: Array<[string, number]>) => entries.map(([code, value]) => ({ code, value, setOn: "2026-07-01" })) as never;

function wipAge(verdict: string): unknown {
  const body = corpsAgeTravailEnCours({
    chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: history(["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]),
    vue: view("v_wip_flow_weekly", [{ week: "pooled_year", started_n: masked, finished_n: masked, abandoned_n: masked }]), empreinte: "f".repeat(64),
  });
  return { ...body, verdict, id: "sheet-age", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_age", scope: "product" };
}

function wipCycle(verdict: string): unknown {
  const ends = ["2026-05-31", "2026-06-30"];
  const body = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-07-05", firstReading: null, fingerprint: "f".repeat(64),
    history: history(["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]),
    ageView: view("v_wip_age_monthly", ends.map((month_end) => ({ month_end, wip_n: masked, start_unknown_n: masked }))),
    cycleView: view("v_wip_cycle_time_monthly", ends.map((month_end) => ({ month_end, finished_n: masked, median_cycle_days: masked, p85_cycle_days: masked }))),
  });
  return { ...body, verdict, id: "sheet-cycle", state: "published", publishedOn: "2026-07-06", dataset: "synthetic", chart: "wip_cycle_time", scope: "product" };
}

const backlog = (verdict: string): unknown => ({
  id: "7", state: "published", publishedOn: "2026-12-15", verdict, explanations: [], attachmentSignalShown: false, attachmentSignalReasons: [],
  managementQuestion: "predictability",
  backlog: { quarter: "2026-07-01", ageMeanDays: masked, ageMedianDays: masked },
  method: { method: "backlog_size_and_age", hypothesis: "h2", version: 1, dataDate: "2026-12-14", scope: { level: "team" }, period: { quarters: [1, 2, 3].map((quarter) => ({ year: 2026, quarter })) } },
});

// Every sheet page of the front, each with its sheet of verdict "masked".
const PAGES: ReadonlyArray<readonly [string, unknown, () => unknown]> = [
  ["hypothesis 1", FicheConviction, () => ficheH1("masked")],
  ["hypothesis 5", FicheConviction, () => ficheH5("masked")],
  ["governance wait", FicheGouvernance, () => ficheGouvernance("masked")],
  ["WIP age", FicheAgeTravail, () => wipAge("masked")],
  ["WIP and cycle time", FicheWipCycleTime, () => wipCycle("masked")],
  ["backlog", BacklogConviction, () => backlog("masked")],
  ["sheet screen", Fiche, () => ({ ...ficheSimulee({}), verdict: "masked", verdictReasons: ["median_masked"] })],
];

// The visible text of the page, blank runs folded. Tags are removed before the escapes are put back, so that the ">" of a text stays.
const words = (html: string): string => html.replace(/<[^>]*>/g, "").replaceAll("&gt;", ">").replaceAll("&#x27;", "'").replace(/\s+/g, " ");
const folded = (s: string): string => s.replace(/\s+/g, " ");
const page = (component: unknown, fiche: unknown, droits: unknown, langue: Langue): string => rendre(h(component as never, { fiche, droits }), langue);

for (const [name, component, fiche] of PAGES) {
  test("verdict masked on the page of " + name + ": badge, finding and setting in both languages, the link for the administrator alone", () => {
    for (const langue of LANGUAGES) {
      for (const [who, droits] of [["administrator", ADMIN], ["other account", OTHER]] as const) {
        const html = page(component, fiche(), droits, langue);
        const where = langue + " " + who;
        for (const [key, expected] of Object.entries(TEXTS[langue])) assert.ok(words(html).includes(folded(expected)), where + " " + key);
        const links = [...html.matchAll(new RegExp('<a\\b[^>]*href="' + LINK + '"[^>]*>(.*?)</a>', "g"))].map((m) => words(m[1]!));
        assert.deepEqual(links, who === "administrator" ? [NAME[langue]] : [], where + " link to the setting");
      }
    }
  });
}

test("a lack of data that is not masking shows neither the finding nor the setting of masking", () => {
  for (const langue of LANGUAGES) {
    for (const [component, fiche] of [[FicheConviction, ficheH1("insufficient_sample")], [FicheGouvernance, ficheGouvernance("insufficient_sample")]] as const) {
      const text = words(page(component, fiche, ADMIN, langue));
      assert.ok(text.length > 100, langue + ": the page is not empty");
      assert.ok(!text.includes(TEXTS[langue]["conviction.finding.masked"]), langue);
      assert.ok(!text.includes(TEXTS[langue]["conviction.masked.setting"]), langue);
    }
  }
});

test("a verdict held back by a masked throughput stays, with its reason, followed by the setting", () => {
  for (const langue of LANGUAGES) {
    const held = { ...ficheH5("not_settled"), h5Reasons: ["throughput_masked"] };
    const text = words(page(FicheConviction, held, ADMIN, langue));
    const reason = text.indexOf(folded(catalogues[langue]["fiche.reason.throughput_masked"]!));
    assert.ok(reason >= 0, langue + ": the reason");
    assert.ok(text.indexOf(TEXTS[langue]["conviction.masked.setting"]) > reason, langue + ": the setting follows the reason");
    assert.ok(!text.includes(TEXTS[langue]["conviction.badge.masked"]), langue + ": not the masked badge");
  }
});
