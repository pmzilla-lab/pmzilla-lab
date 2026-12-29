// Change mothra-conviction-hypothesis-criterion, slice 0, task 3.2 (design D5, D6), written before the code: the block "Hypothesis tested" of the
// hypothesis 1 conviction page, on invented answers made by the contract. The criterion of each sheet comes from criterionOfSheet of the contract
// (loaded at the call, so that each test is red on its own while the module is absent), never written by hand; the texts expected are the catalogue's,
// formatted by the page's own functions (valeurSeuil, longDate), so that no wording is copied here (a corrected text changes no test).
// Scenarios: "Criterion set", "Criterion not set", "No team compared or ranked", "Confirmed", "Not settled", "Insufficient sample", "Older published
// version", "Criterion before / after the reading", "Counter-hypothesis missing in one catalogue", "Rule text missing". Masking: the cases "masked" and
// "insufficient_sample" show the block with no figure of the measure and no estimate. Replaces: nothing.
// Removal: permanent while Mothra serves these convictions.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { createIntl } from "react-intl";

import type { ReponseFiche } from "../src/api/fiche.ts";
import { CONVICTION_CRITERIA, CONVICTION_HYPOTHESES, CRITERION_KINDS } from "@mothra/contract";
import { CLES_CRITERE, FicheConviction } from "../src/composants/FicheConviction.ts";
import { longDate } from "../src/i18n/dates.ts";
import { valeurSeuil } from "../src/composants/valeurSeuil.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { CAS_H1, EQUIPE_SYNTHETIQUE, IDENTIFIANT_OPAQUE, ficheH1 } from "./fiches-h1.ts";
import type { CasH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const ABSENT = "@@cle absente@@";
// The exact motif of TitreSection (MotifBarres): an svg of class motif-barres, aria-hidden, holding only its five rects. Any other svg is not it.
const MOTIF = '<svg viewBox="0 0 29 16" aria-hidden="true" focusable="false" class="motif-barres">(?:<rect [^>]*></rect>){5}</svg>';
const CHEMIN = "@mothra/contract";
type Critere = Record<string, any>;
interface EntreeHistorique {
  code: string;
  value: number;
  setOn: string;
}
const charger = async (): Promise<{ criterionOfSheet(kind: string, history: readonly EntreeHistorique[], firstReadOn: string | null): Critere }> =>
  (await import(CHEMIN)) as never;
const cat = (langue: Langue, cle: string): string => catalogues[langue][cle] ?? ABSENT;

const ecrit = (code: string, value: number, setOn: string): EntreeHistorique => ({ code, value, setOn });
const SEUILS: EntreeHistorique[] = [
  ecrit("h1_lower", 1.5, "2026-10-27"),
  ecrit("h1_upper", 3, "2026-10-27"),
  ecrit("sample_median_min_items", 10, "2026-10-27"),
  ecrit("sample_p85_min_items", 20, "2026-10-27"),
];
const SANS_HAUT = SEUILS.filter((s) => s.code !== "h1_upper");
const CODES_REGLES = { holds: ["h1_upper"], fails: ["h1_lower"], sample: ["sample_median_min_items", "sample_p85_min_items"] } as const;
const REGLE_MARQUEE: Record<CasH1, "holds" | "fails" | null> = {
  confirmed: "holds", refuted: "fails", not_settled: null, insufficient_sample: null, masked: null, not_comparable: "fails",
};

async function avecCritere(f: ReponseFiche, historique: readonly EntreeHistorique[] = SEUILS, premiereLecture: string | null = null): Promise<ReponseFiche> {
  const { criterionOfSheet } = await charger();
  return { ...f, criterion: criterionOfSheet("lead_cycle_h1", historique, premiereLecture) } as unknown as ReponseFiche;
}
const page = (f: ReponseFiche, langue: Langue): string => rendre(h(FicheConviction, { fiche: f }), langue).replaceAll("&#x27;", "'");
const intlDe = (langue: Langue) => createIntl({ locale: langue, messages: catalogues[langue] });

// The block: from its title to the evidence card (it comes after the statement and before the evidence, D5).
function bloc(html: string, langue: Langue): string {
  // The title is the TitreSection h2: its decorative section motif (svg, aria-hidden) comes before the text, so the block starts at the h2 itself.
  const iTitre = html.indexOf(cat(langue, "conviction.hypothesis.title"));
  const debut = iTitre < 0 ? -1 : html.lastIndexOf("<h2", iTitre);
  const fin = html.indexOf("carte carte-preuve");
  assert.ok(debut >= 0, "the block " + langue + " is on the page");
  assert.ok(fin > debut, "the block comes before the evidence");
  return html.slice(debut, fin);
}
function regle(langue: Langue, code: "holds" | "fails" | "sample", valeurs: Record<string, number>): string {
  const intl = intlDe(langue);
  const v = Object.fromEntries(Object.entries(valeurs).map(([c, n]) => [c, valeurSeuil(intl, c, n)]));
  return intl.formatMessage({ id: "conviction.criterion.lead_cycle_h1." + code }, v) as string;
}
const VALEURS = { holds: { h1_upper: 3 }, fails: { h1_lower: 1.5 }, sample: { sample_median_min_items: 10, sample_p85_min_items: 20 } };

// ---- scenario Criterion set --------------------------------------------------------------------------------------------------------

test("scenario Criterion set: after the statement and before the evidence, the counter-hypothesis, the three rules with their values and the criterion date, in both languages", async () => {
  for (const langue of ["en", "fr"] as const) {
    const intl = intlDe(langue);
    const html = page(await avecCritere(ficheH1("confirmed")), langue);
    assert.ok(html.indexOf("<h1") < html.indexOf(cat(langue, "conviction.hypothesis.title")), "after the statement");
    const b = bloc(html, langue);
    const t = texte(b);
    assert.match(b, new RegExp("<h2[^>]*>(?:" + MOTIF + ")?\\s*" + cat(langue, "conviction.hypothesis.title")), "the title is a heading of level 2, as the insets");
    assert.ok(t.includes(cat(langue, "conviction.counterHypothesis.label")), langue + " label");
    assert.ok(t.includes(cat(langue, "conviction.counterHypothesis.lead_cycle_h1")), langue + " counter-hypothesis");
    for (const code of ["holds", "fails", "sample"] as const) assert.ok(t.includes(regle(langue, code, VALEURS[code])), langue + " rule " + code);
    assert.ok(t.includes(intl.formatMessage({ id: "conviction.criterion.title" }, { date: longDate(intl, "2026-10-27") }) as string), langue + " criterion date");
    assert.equal(t.includes(cat(langue, "conviction.criterion.setAfterReading")), false, "no mention before the reading");
    assert.equal(t.includes(cat(langue, "conviction.criterion.notSet")), false);
  }
});

test("the rules read in the order holds, fails, sample, and the block holds no field to type and no form", async () => {
  const html = page(await avecCritere(ficheH1("confirmed")), "en");
  const b = bloc(html, "en");
  const t = texte(b);
  const places = (["holds", "fails", "sample"] as const).map((c) => t.indexOf(regle("en", c, VALEURS[c])));
  assert.ok(places.every((p) => p >= 0));
  assert.deepEqual([...places].sort((a, b2) => a - b2), places);
  assert.equal(/<(input|textarea|select|form|button)\b/.test(b), false);
});

// ---- the rule met is the one of the verdict (scenarios Confirmed, Not settled, Insufficient sample) -----------------------------------------

test("the rule marked as met is the one the verdict gives: holds for confirmed, fails for refuted, none otherwise; the sample rule stays shown", async () => {
  const ordre = ["holds", "fails", "sample"] as const;
  for (const cas of CAS_H1) {
    for (const langue of ["en", "fr"] as const) {
      const t = texte(bloc(page(await avecCritere(ficheH1(cas)), langue), langue));
      const met = cat(langue, "conviction.criterion.met");
      const marquee = REGLE_MARQUEE[cas];
      assert.equal(t.split(met).length - 1, marquee === null ? 0 : 1, cas + " " + langue + " : the mark appears once, on one rule, or not at all");
      for (const code of ordre) assert.ok(t.includes(regle(langue, code, VALEURS[code])), cas + " " + code + " stays shown");
      if (marquee !== null) {
        const debut = t.indexOf(regle(langue, marquee, VALEURS[marquee])) + regle(langue, marquee, VALEURS[marquee]).length;
        const suivante = ordre[ordre.indexOf(marquee) + 1];
        const fin = t.indexOf(regle(langue, suivante, VALEURS[suivante]));
        const place = t.indexOf(met);
        assert.ok(place >= debut && place < fin, cas + " " + langue + " : the mark sits with the rule " + marquee);
      }
    }
  }
});

test("the mark is a text, never a colour alone, and follows the verdict field of the answer alone", async () => {
  const f = await avecCritere(ficheH1("confirmed"));
  assert.ok(texte(bloc(page(f, "en"), "en")).includes(cat("en", "conviction.criterion.met")));
  const t = texte(bloc(page({ ...f, verdict: "refuted" } as unknown as ReponseFiche, "en"), "en"));
  const iMet = t.indexOf(cat("en", "conviction.criterion.met"));
  assert.ok(iMet > t.indexOf(regle("en", "fails", VALEURS.fails)) && iMet < t.indexOf(regle("en", "sample", VALEURS.sample)));
});

// ---- masking: no measure, no count, no estimate, no team -----------------------------------------------------------------------------------

test("the block shows no measure, no count, no team name, no other team's value and no rank, on the complete and the reduced form, masked and insufficient cases included", async () => {
  for (const cas of CAS_H1) {
    for (const jeu of ["synthetic", "real"] as const) {
      const b = bloc(page(await avecCritere(ficheH1(cas, { jeu })), "fr"), "fr");
      const t = texte(b);
      assert.equal(b.includes("7919"), false, cas + " " + jeu);
      assert.equal(t.includes(EQUIPE_SYNTHETIQUE), false);
      assert.equal(t.includes(IDENTIFIANT_OPAQUE), false);
      assert.equal(t.includes(cat("fr", "cellState.masked")), false, cas + " " + jeu + " : the block holds no masked cell and estimates none");
      assert.equal(/(rang|classement|\brank)/i.test(t), false, "no rank");
      // The only svg allowed is the decorative section motif of the title (class motif-barres, aria-hidden, five rects, no information), as on every section title.
      assert.equal(/<(table|svg|canvas|meter|progress)\b/.test(b.replace(new RegExp(MOTIF, "g"), "")), false, "no chart and no table in the block");
    }
  }
});

// ---- scenario Criterion not set --------------------------------------------------------------------------------------------------------

test("scenario Criterion not set: the counter-hypothesis and the not-set sentence, no rule value, no date", async () => {
  for (const langue of ["en", "fr"] as const) {
    const t = texte(bloc(page(await avecCritere(ficheH1("confirmed"), SANS_HAUT), langue), langue));
    const intl = intlDe(langue);
    assert.ok(t.includes(cat(langue, "conviction.criterion.notSet")), langue);
    assert.ok(t.includes(cat(langue, "conviction.counterHypothesis.lead_cycle_h1")), langue);
    for (const valeur of [valeurSeuil(intl, "h1_lower", 1.5), valeurSeuil(intl, "h1_upper", 3)]) assert.equal(t.includes(valeur), false, langue + " " + valeur);
    assert.equal(t.includes(cat(langue, "conviction.criterion.met")), false, "no rule is marked");
    assert.equal(t.includes(longDate(intl, "2026-10-27")), false);
  }
});

// ---- scenario Older published version --------------------------------------------------------------------------------------------------

test("scenario Older published version: a version with no criterion field shows the counter-hypothesis and the not-recorded sentence, no rule value", () => {
  for (const langue of ["en", "fr"] as const) {
    const f = ficheH1("confirmed");
    assert.equal("criterion" in f, false);
    const t = texte(bloc(page(f, langue), langue));
    const intl = intlDe(langue);
    assert.ok(t.includes(cat(langue, "conviction.criterion.notRecorded")), langue);
    assert.ok(t.includes(cat(langue, "conviction.counterHypothesis.lead_cycle_h1")), langue);
    assert.equal(t.includes(valeurSeuil(intl, "h1_upper", 3)), false);
    assert.equal(t.includes(cat(langue, "conviction.criterion.met")), false);
  }
});

// ---- scenarios Criterion before / on the day of / after the reading ----------------------------------------------------------------------

test("the mention set after the reading is shown next to the criterion when the answer carries the mark, and only then", async () => {
  const jourMeme = [...SANS_HAUT, ecrit("h1_upper", 3, "2026-11-10")];
  const apres = [...SANS_HAUT, ecrit("h1_upper", 4, "2026-11-20")];
  for (const langue of ["en", "fr"] as const) {
    const mention = cat(langue, "conviction.criterion.setAfterReading");
    assert.equal(texte(bloc(page(await avecCritere(ficheH1("confirmed"), SEUILS, "2026-11-10"), langue), langue)).includes(mention), false, langue + " before the reading");
    assert.ok(texte(bloc(page(await avecCritere(ficheH1("confirmed"), jourMeme, "2026-11-10"), langue), langue)).includes(mention), langue + " the day of the reading");
    const tardif = texte(bloc(page(await avecCritere(ficheH1("confirmed"), apres, "2026-11-10"), langue), langue));
    assert.ok(tardif.includes(mention), langue + " after the reading");
    assert.ok(tardif.includes(regle(langue, "holds", { h1_upper: 4 })), "the value of 2026-11-20 is the one shown");
  }
});

// ---- kind outside the transition list ---------------------------------------------------------------------------------------------------------

test("a hypothesis 5 page whose version holds no criterion shows the block with its own counter-hypothesis, the not-recorded sentence and no met mark", () => {
  for (const langue of ["en", "fr"] as const) {
    const { criterion: _sans, ...f } = ficheH5("confirmed") as ReponseFiche & { criterion?: unknown };
    const t = texte(bloc(page(f as ReponseFiche, langue), langue));
    assert.ok(t.includes(cat(langue, "conviction.counterHypothesis.lead_cycle_h5")), langue);
    assert.ok(t.includes(cat(langue, "conviction.criterion.notRecorded")), langue);
    assert.equal(t.includes(cat(langue, "conviction.counterHypothesis.lead_cycle_h1")), false, langue);
    assert.equal(t.includes(cat(langue, "conviction.criterion.met")), false, langue);
  }
});

// ---- the catalogues (scenarios Counter-hypothesis missing in one catalogue, Rule text missing) -----------------------------------------

const CLES_TRANCHE_0 = [
  "conviction.hypothesis.title",
  "conviction.counterHypothesis.label",
  "conviction.criterion.title",
  "conviction.criterion.met",
  "conviction.criterion.notSet",
  "conviction.criterion.notRecorded",
  "conviction.criterion.setAfterReading",
  "conviction.counterHypothesis.lead_cycle_h1",
  "conviction.criterion.lead_cycle_h1.holds",
  "conviction.criterion.lead_cycle_h1.fails",
  "conviction.criterion.lead_cycle_h1.sample",
];

test("every key of slice 0 is in both catalogues, non empty", () => {
  for (const langue of ["en", "fr"] as const) {
    for (const cle of CLES_TRANCHE_0) {
      const valeur = catalogues[langue][cle];
      assert.ok(typeof valeur === "string" && valeur.trim() !== "", "texte de conviction absent : " + cle + " (" + langue + ")");
    }
  }
});

test("each rule text carries the placeholders named by its threshold codes, and the title of the criterion carries the date, in both catalogues", () => {
  for (const langue of ["en", "fr"] as const) {
    for (const code of ["holds", "fails", "sample"] as const) {
      const valeur = catalogues[langue]["conviction.criterion.lead_cycle_h1." + code] ?? "";
      for (const seuil of CODES_REGLES[code]) assert.ok(valeur.includes("{" + seuil + "}"), langue + " " + code + " : {" + seuil + "}");
    }
    assert.ok((catalogues[langue]["conviction.criterion.title"] ?? "").includes("{date}"), langue);
  }
});

test("the counter-hypothesis is a text of the catalogues, never a field of the answer: the page reads none from the sheet", async () => {
  const f = await avecCritere({ ...ficheH1("confirmed"), counter_hypothesis: { text: "Typed by a user.", lang: "en" } } as unknown as ReponseFiche);
  assert.equal(page(f, "en").includes("Typed by a user."), false);
});

// ---- audit of Argus, G20 -----------------------------------------------------------------------------------------------------------------

test("CLES_CRITERE holds, for every kind, the catalogue keys declared by the contract, and no other kind", () => {
  const attendu = Object.fromEntries(
    CRITERION_KINDS.map((genre) => [
      genre,
      {
        contre: CONVICTION_HYPOTHESES[genre]?.counterHypothesis,
        holds: CONVICTION_CRITERIA[genre]?.holds.key,
        fails: CONVICTION_CRITERIA[genre]?.fails.key,
        sample: CONVICTION_CRITERIA[genre]?.sample.key,
      },
    ]),
  );
  assert.deepEqual(CLES_CRITERE, attendu);
});

const litteral = (s: string): string => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

test("the label of the counter-hypothesis and its text are separated in the text itself, not by style alone, in both languages", async () => {
  for (const langue of ["en", "fr"] as const) {
    const b = bloc(page(await avecCritere(ficheH1("confirmed")), langue), langue);
    // A block element ends a run of text; an inline element (strong, span) does not: only the former, or a written blank, separates.
    const t = texte(b.replace(/<\/(?:p|div|li|dt|dd|h2|h3)>/g, "$& "));
    const libelle = litteral(cat(langue, "conviction.counterHypothesis.label"));
    const contre = litteral(cat(langue, "conviction.counterHypothesis.lead_cycle_h1"));
    assert.match(t, new RegExp(libelle + "(?:\\s*:)?\\s+" + contre), langue + " : a blank or a block boundary between the label and the text");
  }
});

test("the only element of class critere-atteinte is the mark of the verdict: one when a rule is met, none otherwise", async () => {
  const elements = (html: string): number => [...html.matchAll(/\bclass="([^"]*)"/g)].filter(([, classes]) => classes.split(/\s+/).includes("critere-atteinte")).length;
  for (const cas of CAS_H1) {
    for (const langue of ["en", "fr"] as const) {
      const b = bloc(page(await avecCritere(ficheH1(cas)), langue), langue);
      assert.equal(elements(b), REGLE_MARQUEE[cas] === null ? 0 : 1, cas + " " + langue);
    }
  }
  assert.equal(elements(bloc(page(await avecCritere(ficheH1("confirmed"), SANS_HAUT), "en"), "en")), 0, "criterion not set");
});
