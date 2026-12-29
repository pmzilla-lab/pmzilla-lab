// R-814, end-of-slice review of slice 2, finding P2 (tasks 28.2, design D7): the contest section of a published, a contested and a replaced sheet, in
// both languages. A refusal of the server is told after a click, which a static rendering cannot do: it is walked in tests/e2e/demo-parcours.spec.ts.
// Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import type { SourceCycleFiche } from "../src/api/cycleFiche.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { ContestSection } from "../src/composants/ContestSection.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre, texte } from "./rendu.ts";

const done = async () => ({ ok: true as const });
const cycle: SourceCycleFiche = { lister: async () => [], relire: done, publier: done, contest: done, withdraw: done, correct: done };
const contest = { id: "1", contester: "agile-lead-2", role: "agile_lead", reason: "data_error", text: "A wrong figure.", date: "2026-10-05" };

const sheet = (state: string, contests: object[], replaces?: string) => ({ state, contests, replaces, method: { version: 1 } }) as unknown as ReponseFiche;

for (const lang of ["en", "fr"] as const) {
  const words = catalogues[lang] as Record<string, string>;
  const render = (s: ReponseFiche) => rendre(h(ContestSection, { id: "7", sheet: s, cycle, after: (a) => a }), lang);
  const has = (html: string, key: string) => texte(html).replaceAll("&#x27;", "'").includes(words[key]!);

  test(`contest section, published sheet (${lang}): the form, no contest line, no withdrawal nor correction`, () => {
    const html = render(sheet("published", []));
    assert.ok(has(html, "fiche.contest.submit"));
    assert.ok(!html.includes("<li"));
    assert.ok(!has(html, "fiche.contest.withdraw") && !has(html, "fiche.contest.correct"));
  });

  test(`contest section, contested sheet (${lang}): the contest, its withdrawal, the correction and the form`, () => {
    const html = render(sheet("contested", [contest], "3"));
    assert.ok(texte(html).includes("A wrong figure.") && texte(html).includes("agile-lead-2"));
    for (const key of ["fiche.contest.withdraw", "fiche.contest.correct", "fiche.contest.submit", "fiche.contest.reason.data_error"]) assert.ok(has(html, key), key);
    assert.ok(texte(html).includes(words["fiche.contest.correctionOf"]!.replace("{id}", "3")));
  });

  test(`contest section, replaced sheet (${lang}): the closed contest is read, nothing can be done`, () => {
    const html = render(sheet("replaced", [{ ...contest, closedCause: "corrected" }]));
    assert.ok(has(html, "fiche.contest.closed.corrected"));
    assert.ok(!html.includes("<form") && !html.includes("<button"));
  });
}
