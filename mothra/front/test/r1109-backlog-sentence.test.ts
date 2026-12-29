// R-1109, third piece: the backlog sheet says that "confirmed" is not possible only while an explanation was read without a recorded threshold
// (draft spec of 26/12, "Backlog sentence only while a threshold is missing"; task 3.3). Written by the tester before the code. Invented sheet. The
// expected texts are written here, not read from the catalogue.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import { BacklogConviction } from "../src/composants/BacklogConviction.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";

const SENTENCE = {
  en: "“Confirmed” is not possible: at least one competing explanation has no recorded threshold read when the sheet was computed.",
  fr: "« Confirmée » n'est pas possible : au moins une explication concurrente n'a pas de seuil enregistré lu au calcul de la fiche.",
} as const;
const LANGUAGES = ["fr", "en"] as const;
const quarter = (n: number) => ({ year: 2026, quarter: n });

function note(locale: "fr" | "en", explanations: unknown[]): string | undefined {
  const fiche = {
    id: "7", state: "published", publishedOn: "2026-12-15", verdict: "not_settled", explanations, attachmentSignalShown: false, attachmentSignalReasons: [],
    managementQuestion: "predictability", backlog: { quarter: "2026-07-01", ageMeanDays: { state: "value", value: 40 }, ageMedianDays: { state: "value", value: 35 } },
    method: { method: "backlog_size_and_age", hypothesis: "h2", version: 1, dataDate: "2026-12-14", scope: { level: "team" }, period: { quarters: [quarter(3)] }, thresholds: [] },
  } as unknown as ReponseFiche;
  const html = renderToStaticMarkup(h(IntlProvider, { locale, messages: catalogues[locale] }, h(BacklogConviction, { fiche })));
  return html.match(/<p[^>]*data-note="confirmation_unavailable"[^>]*>(.*?)<\/p>/)?.[1].replaceAll("&#x27;", "'");
}

test("every threshold read: no sentence about confirmed, in French and in English", () => {
  const explanations = [
    { name: "unplanned_work", state: "ruled_out" },
    { name: "capacity", state: "not_ruled_out", reason: "at_or_above_threshold" },
    { name: "dependencies", state: "not_measurable", reason: "masked" },
  ];
  for (const locale of LANGUAGES) assert.equal(note(locale, explanations), undefined, locale);
});

test("one explanation read without a threshold: the sentence says so, in French and in English", () => {
  const explanations = [
    { name: "unplanned_work", state: "ruled_out" },
    { name: "capacity", state: "not_ruled_out", reason: "no_adopted_threshold" },
    { name: "dependencies", state: "ruled_out" },
  ];
  for (const locale of LANGUAGES) assert.equal(note(locale, explanations), SENTENCE[locale], locale);
});
