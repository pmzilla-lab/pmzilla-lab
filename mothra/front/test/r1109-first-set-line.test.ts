// Decision of the author (27/12, point 2): a threshold first set after the creation of the sheet shows the mention of a threshold
// modified after reading, in both languages. Written by the tester before the code. Invented values.
// Decision of the author (27/12 08:42 and 09:16): two exact wordings, and no sentence about data already seen on a sheet with a mention.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { Fiche } from "../src/composants/Fiche.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { rendre, texte } from "./rendu.ts";

const KEY = "fiche.thresholdFirstSetAfterReadingLine";

function screen(langue: Langue): string {
  const base = ficheSimulee();
  const threshold = { code: "unplanned_share_max", value: 25, fixedOn: "2026-11-20", fixedBy: "author_alone" as const, firstSetAfterReading: { firstSetOn: "2026-11-05" } };
  return texte(rendre(h(Fiche, { fiche: ficheSimulee({ method: { ...base.method, thresholds: [threshold] } }), methodeOuverte: true }), langue));
}

test("the line of a first value set after reading is in both catalogues", () => {
  assert.equal((catalogues.en as Record<string, string>)[KEY], "Threshold fixed after reading, on {date}. No value before.");
  assert.equal((catalogues.fr as Record<string, string>)[KEY], "Seuil fixé après lecture, le {date}. Aucune valeur avant.");
});

test("the method face says in English that no value existed before the date of the first one", () => {
  const html = screen("en");
  assert.match(html, /Threshold fixed after reading, on Nov 5, 2026\. No value before\./);
  assert.doesNotMatch(html, /former value/);
});

test("the method face says it in French", () => {
  assert.match(screen("fr"), /Seuil fixé après lecture, le 5 nov\. 2026\. Aucune valeur avant\./);
});

// The statement above the table must not claim what a flagged line denies (limit 4 of the estimate).
const CLAIM = /before any reading|avant toute lecture/i;

function screenWith(mention: object, langue: Langue): string {
  const base = ficheSimulee();
  const threshold = { code: "unplanned_share_max", value: 25, fixedOn: "2026-11-20", fixedBy: "author_alone" as const, ...mention };
  return texte(rendre(h(Fiche, { fiche: ficheSimulee({ method: { ...base.method, thresholds: [threshold] } }), methodeOuverte: true }), langue));
}

for (const [name, mention] of [
  ["modified after reading", { modifiedAfterReading: { formerValue: 20, formerDate: "2026-10-28" } }],
  ["first set after reading", { firstSetAfterReading: { firstSetOn: "2026-11-05" } }],
] as Array<[string, object]>) {
  for (const langue of ["en", "fr"] as const) {
    test("a sheet with a threshold " + name + " never says the thresholds were fixed before any reading (" + langue + ")", () => {
      assert.doesNotMatch(screenWith(mention, langue), CLAIM);
    });
  }
}

// The statement of a flagged sheet, word for word (the fixture fixes the thresholds on Oct 28, 2026).
const FLAGGED = {
  en: "Thresholds fixed on October 28, 2026 by the author of the sheet. At least one of them was fixed after the data were first read.",
  fr: "Seuils fixés le 28 octobre 2026 par l'auteur de la fiche. Au moins un l'a été après la première lecture des données.",
} as const;
const UNFLAGGED = {
  en: "Thresholds fixed on October 28, 2026: set by the author alone, before any reading of real data by Mothra. The author had already seen real aggregated data in the monthly flow reports.",
  fr: "Seuils fixés le 28 octobre 2026 : fixés par l'auteur seul, avant toute lecture de données réelles par Mothra. L'auteur avait déjà vu des données réelles agrégées dans les rapports de flux mensuels.",
} as const;
const ALREADY_SEEN = /had already seen|avait déjà vu/i;
const plain = (html: string): string => html.replaceAll("&#x27;", "'");

for (const [name, mention] of [
  ["modified after reading", { modifiedAfterReading: { formerValue: 20, formerDate: "2026-10-28" } }],
  ["first set after reading", { firstSetAfterReading: { firstSetOn: "2026-11-05" } }],
] as Array<[string, object]>) {
  test("a sheet with a threshold " + name + " shows the exact statement and nothing about data already seen, in both languages", () => {
    for (const langue of ["en", "fr"] as const) {
      const html = plain(screenWith(mention, langue));
      assert.ok(html.includes(FLAGGED[langue]), html);
      assert.doesNotMatch(html, ALREADY_SEEN, langue);
    }
  });
}

test("a sheet with no flagged threshold keeps its statement word for word, in both languages", () => {
  for (const langue of ["en", "fr"] as const) {
    const html = plain(screenWith({}, langue));
    assert.match(html, CLAIM, langue);
    assert.ok(html.includes(UNFLAGGED[langue]), html);
  }
});

test("a published sheet with no flagged threshold is shown as before, in both languages", () => {
  const base = ficheSimulee();
  for (const langue of ["en", "fr"] as const) {
    const sheet = ficheSimulee({ state: "published", publishedOn: "2026-11-21", method: base.method } as never);
    assert.ok(plain(texte(rendre(h(Fiche, { fiche: sheet, methodeOuverte: true }), langue))).includes(UNFLAGGED[langue]), langue);
  }
});

// Decision of the author (27/12, ~10:22, point 3 B): on a published sheet whose threshold was modified after reading, only the mention
// changes; verdict, measures, threshold and publication date stay frozen.
const PUBLISHED_ON = { en: "Published on November 21, 2026", fr: "Publiée le 21 novembre 2026" } as const;
const MODIFIED_LINE = { en: "Threshold modified after reading", fr: "Seuil modifié après lecture" } as const;
const LINE = /<p class="fiche-seuil-modifie">.*?<\/p>/g;

test("a published sheet with a threshold modified after reading shows the new mention and nothing else changes, in both languages", () => {
  const base = ficheSimulee();
  const threshold = { code: "unplanned_share_max", value: 25, fixedOn: "2026-11-20", fixedBy: "author_alone" as const };
  const published = (mention: object) =>
    ficheSimulee({ state: "published", publishedOn: "2026-11-21", method: { ...base.method, thresholds: [{ ...threshold, ...mention }] } } as never);
  for (const langue of ["en", "fr"] as const) {
    // The rendered HTML, tags kept: the line of the mention is found by its class.
    const show = (mention: object) => plain(rendre(h(Fiche, { fiche: published(mention), methodeOuverte: true }), langue));
    const before = show({});
    const after = show({ modifiedAfterReading: { formerValue: 20, formerDate: "2026-10-28" } });
    assert.ok(after.includes(FLAGGED[langue]), after);
    assert.equal(after.match(LINE)?.length, 1, langue);
    assert.ok(after.match(LINE)![0].includes(MODIFIED_LINE[langue]), after);
    assert.ok(after.includes(PUBLISHED_ON[langue]), after);
    // Once the statement and the line of the mention are set aside, the two screens are the same: verdict, measures, value, dates.
    assert.equal(after.replace(LINE, "").replace(FLAGGED[langue], ""), before.replace(UNFLAGGED[langue], ""), langue);
  }
});
