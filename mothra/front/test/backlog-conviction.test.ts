import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import { BacklogConviction } from "../src/composants/BacklogConviction.ts";
import { genreDeFiche } from "../src/convictions.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";

const quarter = (n: number) => ({ year: 2026, quarter: n });
const sheet = {
  id: "7",
  state: "published",
  publishedOn: "2026-12-15",
  verdict: "confirmed",
  explanations: [{ name: "unplanned_work", state: "not_measurable", reason: "defects_team_coverage_insufficient" }],
  attachmentSignalShown: false,
  attachmentSignalReasons: [],
  managementQuestion: "predictability",
  backlog: { quarter: "2026-07-01", ageMeanDays: { state: "value", value: 40 }, ageMedianDays: { state: "value", value: 35 } },
  method: { method: "backlog_size_and_age", hypothesis: "h2", version: 1, dataDate: "2026-12-14", scope: { level: "team" }, period: { quarters: [quarter(1), quarter(2), quarter(3)] } },
} as unknown as ReponseFiche;

test("the face of a hypothesis 2 sheet: one statement, its figures and section titles with their text", () => {
  const html = renderToStaticMarkup(h(IntlProvider, { locale: "en", messages: catalogues.en }, h(BacklogConviction, { fiche: sheet })));
  assert.equal(genreDeFiche(sheet), "backlog_h2");
  assert.equal(html.match(/<h1\b/g)?.length, 1);
  assert.ok((html.match(/<h2\b/g)?.length ?? 0) >= 4);
  assert.ok(html.includes("Backlog figures"));
});

// R-1048: the two sentences under the badge. The expected texts are written here, not read from the catalogue.
const UNAVAILABLE = {
  en: "“Confirmed” is not possible: at least one competing explanation has no recorded threshold read when the sheet was computed.",
  fr: "« Confirmée » n'est pas possible : au moins une explication concurrente n'a pas de seuil enregistré lu au calcul de la fiche.",
} as const;
const BOTH_ABOVE = {
  en: "The backlog size and the share over a year are both above their upper threshold.",
  fr: "La taille du backlog et la part de plus d'un an dépassent toutes deux leur seuil haut.",
} as const;
const LANGUAGES = ["fr", "en"] as const;

const value = (n: number) => ({ state: "value", value: n });
const masked = { state: "masked" };
const thresholds = [{ code: "h2_size", value: 50 }, { code: "h2_age", value: 25 }];

// The text of the note paragraph of the given code, undefined when the face has no such paragraph.
function note(locale: "fr" | "en", figures: Record<string, unknown>, code: string, explanations: unknown[] = sheet.explanations): string | undefined {
  const fiche = { ...sheet, explanations, backlog: { ...sheet.backlog, ...figures }, method: { ...sheet.method, thresholds } } as unknown as ReponseFiche;
  const html = renderToStaticMarkup(h(IntlProvider, { locale, messages: catalogues[locale] }, h(BacklogConviction, { fiche })));
  const found = html.match(new RegExp(`<p[^>]*data-note="${code}"[^>]*>(.*?)</p>`));
  return found?.[1].replaceAll("&#x27;", "'");
}

test("the sheet says why confirmed is not possible while a threshold is missing, in French and in English", () => {
  const unread = [{ name: "capacity", state: "not_ruled_out", reason: "no_adopted_threshold" }];
  for (const locale of LANGUAGES) assert.equal(note(locale, {}, "confirmation_unavailable", unread), UNAVAILABLE[locale]);
});

test("both upper thresholds exceeded, by values or by states: the sentence is there, without the word of confirmation", () => {
  const exceeded = [
    { items: value(51), sharePercent: value(26) },
    { sizeState: "backlog_size_above_threshold", shareState: "share_over_year_above_age_threshold" },
  ];
  for (const locale of LANGUAGES) {
    for (const figures of exceeded) {
      const text = note(locale, figures, "above_both_thresholds");
      assert.equal(text, BOTH_ABOVE[locale]);
      assert.doesNotMatch(text ?? "", /confirm/i);
    }
  }
});

test("one threshold only, an equality or a masked figure: no sentence about both thresholds", () => {
  const notBoth = {
    "size only": { items: value(51), sharePercent: value(24) },
    "share only": { items: value(49), sharePercent: value(26) },
    "size at the threshold": { items: value(50), sharePercent: value(26) },
    "share at the threshold": { items: value(51), sharePercent: value(25) },
    "size masked": { items: masked, sharePercent: value(26) },
    "share masked": { items: value(51), sharePercent: masked },
    "size state only": { sizeState: "backlog_size_above_threshold", shareState: "share_over_year_not_above_age_threshold" },
    "size state masked": { sizeState: "backlog_size_masked", shareState: "share_over_year_above_age_threshold" },
    "share state not shown": { sizeState: "backlog_size_above_threshold", shareState: "share_not_shown" },
  };
  for (const locale of LANGUAGES) {
    for (const [name, figures] of Object.entries(notBoth)) assert.equal(note(locale, figures, "above_both_thresholds"), undefined, name);
  }
});
