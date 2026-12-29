// Acceptance tests of mothra-conviction-published-sheets (R-1112), the page of the published sheets (requirements of mothra-front), written before
// the code by the tester agent. Server rendering, answers put in the query cache first. Invented values only.
// Assumptions the spec leaves open (single places to correct, never to weaken a test): component src/pages/PagePublishedSheets.ts exporting
// PagePublishedSheets({ genre, lister }); the lister is called (state, kind) and its options are optionsListeFiches(lister, state, kind).
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { ecranDuHash } from "../src/Application.ts";
import { optionsListeFiches } from "../src/api/cycleFiche.ts";
import { ErreurApi } from "../src/api/vue.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { rendre, texte } from "./rendu.ts";

const GENRE = "lead_cycle_h1";
const SCOPE = "team.0123456789abcdef";
type Lang = "en" | "fr";

interface Line {
  id: string;
  date?: string;
  verdict?: string;
  team?: string;
  teamNumber?: number;
  scope?: string;
}

// The answer under either shape: the entries as an array that also holds `sheets` and `more`.
function answer(lines: Line[], more = false) {
  const entries = lines.map(({ id, date = "2026-12-20", verdict = "confirmed", team, teamNumber, scope = SCOPE }) => ({
    id, chart: GENRE, scope, dataDate: date, state: "published", verdict,
    ...(team === undefined ? {} : { team }), ...(teamNumber === undefined ? {} : { teamNumber }),
  }));
  return Object.assign([...entries], { sheets: entries, more });
}

async function render(reply: ReturnType<typeof answer> | "refused", lang: Lang = "en", before?: (c: QueryClient) => void): Promise<string> {
  const path = "../src/pages/PagePublishedSheets.ts";
  const { PagePublishedSheets } = (await import(path)) as { PagePublishedSheets: (p: { genre: string; lister: unknown }) => never };
  const lister = async () => {
    if (reply === "refused") throw new ErreurApi("INTERNAL");
    return reply;
  };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  before?.(client);
  await client.prefetchQuery((optionsListeFiches as (...a: unknown[]) => never)(lister, "published", GENRE));
  return rendre(h(QueryClientProvider, { client }, h(PagePublishedSheets, { genre: GENRE, lister })), lang).replaceAll("&#x27;", "'");
}

const links = (html: string): string[] => [...html.matchAll(/href="#\/fiche\/([^"]+)"/g)].map((m) => m[1]!);
const message = (lang: Lang, key: string): string => {
  const value = (catalogues[lang] as Record<string, string>)[key];
  assert.ok(value, lang + " " + key);
  return value;
};

test("Unknown kind in the address: the home; a known kind has its own screen", () => {
  assert.notEqual(ecranDuHash("#/conviction-sheets/" + GENRE), ecranDuHash("#/"));
  for (const address of ["#/conviction-sheets/other", "#/conviction-sheets/LEAD_CYCLE_H1"]) assert.equal(ecranDuHash(address), ecranDuHash("#/"), address);
});

for (const lang of ["en", "fr"] as const) {
  test("Two teams, " + lang + ": two lines in the order of the answer (dates), no sort, filter, rank or total", async () => {
    // The order of the answer is the order by date; by verdict or by team number it would be the other one.
    const html = await render(answer([
      { id: "41", date: "2026-12-26", verdict: "refuted", teamNumber: 2 },
      { id: "17", date: "2026-12-20", verdict: "confirmed", teamNumber: 1 },
    ]), lang);
    const t = texte(html);
    assert.deepEqual(links(html), ["41", "17"]);
    assert.ok(t.includes(message(lang, "conviction.badge.refuted")) && t.includes(message(lang, "conviction.badge.confirmed")));
    assert.ok(t.includes(message(lang, "sheets.published.title")) && t.includes(message(lang, "sheets.published.intro")));
    assert.doesNotMatch(html, /<select\b|<input\b|<button\b|<ol\b|aria-sort|role="progressbar"/);
    // No rank number nor ranking shown: the sentence the design imposes says that the list does not rank, it is taken out before the search.
    const intro = lang === "en"
      ? "Each verdict is about one team, or the product, against thresholds set in advance. The list follows the dates; it does not rank the teams."
      : "Chaque verdict porte sur une seule équipe, ou sur le produit, face à des seuils fixés d'avance. La liste suit les dates ; elle ne classe pas les équipes.";
    assert.ok(t.includes(intro), "intro of the design");
    assert.doesNotMatch(t.replace(intro, ""), /\btotal\b|\brank|\brang\b|\bclassement\b|#\d/i);
    assert.ok(!t.includes(message(lang, "sheets.published.older")));
  });
}

test("Two sheets of one team: both lines at their date, not grouped", async () => {
  const html = await render(answer([{ id: "41", date: "2026-12-26", team: "Atelier Test" }, { id: "17", date: "2026-12-20", team: "Atelier Test" }]));
  assert.deepEqual(links(html), ["41", "17"]);
  assert.equal(texte(html).split("Atelier Test").length - 1, 2);
});

test("No published sheet: conviction.emptyNoSheet, no line and no verdict", async () => {
  const html = await render(answer([]));
  assert.ok(texte(html).includes(message("en", "conviction.emptyNoSheet")));
  assert.deepEqual(links(html), []);
  assert.doesNotMatch(html, /class="badge/);
});

test("Product sheet: the line reads Product, then Produit, in place of a team", async () => {
  for (const [lang, word] of [["en", /\bProduct\b/], ["fr", /\bProduit\b/]] as const) {
    const html = await render(answer([{ id: "17", scope: "product" }]), lang);
    assert.match(texte(html), word, lang);
    assert.doesNotMatch(texte(html), /\bTeam \d|Équipe \d/);
  }
});

test("Unreadable verdict: the line stays and reads fiche.verdict.unknown", async () => {
  const html = await render(answer([{ id: "17", verdict: "code_of_later", teamNumber: 1 }]));
  assert.deepEqual(links(html), ["17"]);
  assert.ok(texte(html).includes(message("en", "fiche.verdict.unknown")));
  assert.ok(!texte(html).includes("code_of_later"));
});

test("Older sheets left out: the sentence, without a number", async () => {
  for (const lang of ["en", "fr"] as const) {
    const html = await render(answer([{ id: "17", teamNumber: 1 }], true), lang);
    const sentence = message(lang, "sheets.published.older");
    assert.ok(texte(html).includes(sentence));
    assert.doesNotMatch(sentence, /\d/);
  }
});

test("List refused: the existing error and no line", async () => {
  const html = await render("refused");
  assert.match(html, /role="alert"/);
  assert.deepEqual(links(html), []);
  assert.doesNotMatch(html, /class="badge/);
});

test("Administrator after the dashboard: Team 1, neither the name in memory nor the identifier", async () => {
  for (const [lang, label] of [["en", "Team 1"], ["fr", "Équipe 1"]] as const) {
    const html = await render(answer([{ id: "17", teamNumber: 1 }]), lang, (c) => {
      c.setQueryData(["lead-cycle"], { teams: [{ team: "0123456789abcdef", id: "0123456789abcdef", name: "Atelier Test" }] });
    });
    assert.ok(texte(html).includes(label), lang);
    assert.ok(!html.includes("Atelier Test"), lang);
    assert.ok(!html.includes("0123456789abcdef"), lang);
    assert.ok(texte(html).includes(message(lang, "sheets.published.namesHidden")), lang);
  }
});

test("Name sent: the line shows it and the page does not say that names are hidden", async () => {
  const html = await render(answer([{ id: "17", team: "Atelier Test" }]));
  assert.ok(texte(html).includes("Atelier Test"));
  assert.ok(!texte(html).includes(message("en", "sheets.published.namesHidden")));
  assert.ok(!html.includes("0123456789abcdef"));
});
