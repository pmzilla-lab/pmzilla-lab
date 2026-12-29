// Change mothra-conviction-hypothesis-criterion, slice 1, task 5.1 (design D5, D6), written before the code. Invented figures, no team, no key, no name.
// Scenarios: "Criterion set", "Criterion not set", "Older published version", "Confirmed", "Not settled", "Insufficient sample", "No team compared or
// ranked", "Rule text missing", on the pages of hypothesis 5 and of the governance wait. Masking: masked and insufficient cases, complete and reduced,
// show thresholds and dates only. Accessibility: a heading of level 2, the rule met told as text. Replaces: nothing. Removal: permanent.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { createIntl } from "react-intl";

import { criterionOfSheet } from "@mothra/contract";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { FicheConviction } from "../src/composants/FicheConviction.ts";
import { longDate } from "../src/i18n/dates.ts";
import { FicheGouvernance } from "../src/composants/FicheGouvernance.ts";
import { valeurSeuil } from "../src/composants/valeurSeuil.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { CAS_GOUVERNANCE, ficheGouvernance } from "./fiches-gouvernance.ts";
import { CAS_H5, ficheH5 } from "./fiches-h5.ts";
import { EQUIPE_SYNTHETIQUE } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const RULES = ["holds", "fails", "sample"] as const;
const SAMPLE = { sample_median_min_items: 10, sample_p85_min_items: 20 };
const KINDS = {
  lead_cycle_h5: {
    values: {
      holds: { h5_band: 0.2, h5_floor: 0.8, attachment_threshold_points: 10 },
      fails: { h5_double_band: 0.4, h5_run_rises: 2, h5_run_min_cumulative_rise: 0.1, h5_low_floor: 0.6 },
      sample: SAMPLE,
    },
    cases: CAS_H5 as readonly string[],
    sheet: (c: string, jeu: "synthetic" | "real") => ficheH5(c as (typeof CAS_H5)[number], { jeu }),
    component: FicheConviction as never,
  },
  epic_governance_wait: {
    values: {
      holds: { c2_governance_days_max: 30, c2_governance_share_max: 40 },
      fails: { c2_governance_days_max: 30, c2_governance_share_max: 40 },
      sample: SAMPLE,
    },
    cases: CAS_GOUVERNANCE as readonly string[],
    sheet: (c: string, jeu: "synthetic" | "real") => ficheGouvernance(c as (typeof CAS_GOUVERNANCE)[number], { jeu }),
    component: FicheGouvernance as never,
  },
};
type Kind = keyof typeof KINDS;

const cat = (langue: Langue, key: string): string => catalogues[langue][key] ?? "@@missing key " + key + "@@";
const intlOf = (langue: Langue) => createIntl({ locale: langue, messages: catalogues[langue] });
const history = (kind: Kind, without?: string) =>
  Object.entries(Object.assign({}, ...Object.values(KINDS[kind].values)) as Record<string, number>)
    .filter(([code]) => code !== without)
    .map(([code, value]) => ({ code, value, setOn: "2026-10-27" }));
const withCriterion = (kind: Kind, sheet: ReponseFiche, without?: string): ReponseFiche =>
  ({ ...sheet, criterion: criterionOfSheet(kind, history(kind, without), null) }) as ReponseFiche;

function rule(langue: Langue, kind: Kind, name: (typeof RULES)[number]): string {
  const intl = intlOf(langue);
  const values = Object.fromEntries(Object.entries(KINDS[kind].values[name]).map(([c, n]) => [c, valeurSeuil(intl, c, n as number)]));
  return intl.formatMessage({ id: "conviction.criterion." + kind + "." + name }, values) as string;
}

// The block: from the h2 of its title to the evidence card.
function block(kind: Kind, sheet: ReponseFiche, langue: Langue): string {
  const html = rendre(h(KINDS[kind].component, { fiche: sheet }), langue).replaceAll("&#x27;", "'");
  const title = html.indexOf(cat(langue, "conviction.hypothesis.title"));
  assert.ok(title >= 0, kind + " " + langue + " : the block is on the page");
  const start = html.lastIndexOf("<h2", title);
  const end = html.indexOf("carte carte-preuve");
  assert.ok(start >= 0 && end > start, "a heading of level 2, before the evidence");
  return html.slice(start, end);
}

for (const kind of Object.keys(KINDS) as Kind[]) {
  const first = KINDS[kind].cases[0]!;

  test(kind + ": the keys of the kind are in both catalogues, each rule with the placeholders of its codes", () => {
    for (const langue of ["en", "fr"] as const) {
      const counter = "conviction.counterHypothesis." + kind;
      assert.ok((catalogues[langue][counter] ?? "").trim() !== "", "texte de conviction absent : " + counter + " (" + langue + ")");
      for (const name of RULES) {
        const key = "conviction.criterion." + kind + "." + name;
        const value = catalogues[langue][key] ?? "";
        assert.ok(value.trim() !== "", "texte de conviction absent : " + key + " (" + langue + ")");
        for (const code of Object.keys(KINDS[kind].values[name])) assert.ok(value.includes("{" + code + "}"), key + " {" + code + "}");
      }
    }
  });

  test(kind + ": scenario Criterion set, the counter-hypothesis, the three rules with their values and the date", () => {
    for (const langue of ["en", "fr"] as const) {
      const intl = intlOf(langue);
      const t = texte(block(kind, withCriterion(kind, KINDS[kind].sheet(first, "synthetic")), langue));
      assert.ok(t.includes(cat(langue, "conviction.counterHypothesis." + kind)));
      for (const name of RULES) assert.ok(t.includes(rule(langue, kind, name)), langue + " " + name);
      assert.ok(t.includes(intl.formatMessage({ id: "conviction.criterion.title" }, { date: longDate(intl, "2026-10-27") }) as string));
    }
  });

  test(kind + ": the rule marked as met is the one of the verdict, as text", () => {
    for (const c of KINDS[kind].cases) {
      const sheet = withCriterion(kind, KINDS[kind].sheet(c, "synthetic"));
      const expected = sheet.verdict === "confirmed" ? "holds" : sheet.verdict === "refuted" ? "fails" : null;
      const t = texte(block(kind, sheet, "en"));
      const met = cat("en", "conviction.criterion.met");
      assert.equal(t.split(met).length - 1, expected === null ? 0 : 1, c);
      if (expected !== null) {
        const next = RULES[RULES.indexOf(expected) + 1]!;
        const at = t.indexOf(met);
        assert.ok(at > t.indexOf(rule("en", kind, expected)) && at < t.indexOf(rule("en", kind, next)), c + " : the mark sits with " + expected);
      }
    }
  });

  test(kind + ": masking, the block holds no count, no masked cell, no estimate, no team and no rank on every case, complete and reduced", () => {
    for (const c of KINDS[kind].cases) {
      for (const jeu of ["synthetic", "real"] as const) {
        const b = block(kind, withCriterion(kind, KINDS[kind].sheet(c, jeu)), "fr");
        const t = texte(b);
        for (const sentinel of ["7919", "6007", "9973"]) assert.equal(b.replace(/\s/g, "").includes(sentinel), false, c + " " + jeu);
        assert.equal(t.includes(cat("fr", "cellState.masked")), false, c);
        assert.equal(t.includes(EQUIPE_SYNTHETIQUE), false, c);
        assert.equal(/(classement|\brang\b|\brank)/i.test(t), false, c);
      }
    }
  });

  test(kind + ": scenarios Criterion not set and Older published version, a sentence and no rule", () => {
    for (const langue of ["en", "fr"] as const) {
      const sheet = KINDS[kind].sheet(first, "synthetic");
      const missing = Object.keys(KINDS[kind].values.holds)[0]!;
      const notSet = texte(block(kind, withCriterion(kind, sheet, missing), langue));
      const old = texte(block(kind, sheet, langue));
      assert.ok(notSet.includes(cat(langue, "conviction.criterion.notSet")));
      assert.ok(old.includes(cat(langue, "conviction.criterion.notRecorded")));
      for (const t of [notSet, old]) {
        assert.ok(t.includes(cat(langue, "conviction.counterHypothesis." + kind)));
        assert.equal(t.includes(rule(langue, kind, "sample")), false);
        assert.equal(t.includes(cat(langue, "conviction.criterion.met")), false);
      }
    }
  });
}
