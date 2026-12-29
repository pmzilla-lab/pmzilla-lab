// Acceptance tests of mothra-bigroom-team-labels (R-1114), the organisation page (requirement of mothra-bigroom-preparation), written before the code by the
// tester agent. The answer goes through the real client (a fake fetch), then a server rendering. Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { optionsOrganisation, sourceOrganisationHttp } from "../src/api/organisation.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageOrganisation } from "../src/pages/PageOrganisation.ts";
import { rendre, texte } from "./rendu.ts";

const ID_1 = "0123456789abcdef";
const ID_2 = "fedcba9876543210";
const KEY = "bigRoom.admin.teams.namesHidden";
const SENTENCE = {
  fr: "Les noms d'équipe sont réservés aux Agile Leads, quand leur affichage est activé. Le numéro est tiré au hasard : il ne dit rien du nom.",
  en: "Team names are shown to Agile Leads only, when their display is turned on. The number is drawn at random: it says nothing about the name.",
};
type Lang = "en" | "fr";

function source(teams: unknown[]) {
  const fetchFake = (async () =>
    new Response(JSON.stringify({ products: [], teams }), { status: 200, headers: { "content-type": "application/json" } })) as typeof fetch;
  return sourceOrganisationHttp(() => "admin-a", fetchFake);
}

async function render(teams: unknown[], lang: Lang): Promise<string> {
  const s = source(teams);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  await client.prefetchQuery(optionsOrganisation(s.lire));
  return rendre(h(QueryClientProvider, { client }, h(PageOrganisation, { source: s })), lang).replaceAll("&#x27;", "'");
}

const message = (lang: Lang, key: string): string => (catalogues[lang] as Record<string, string>)[key] ?? "missing " + key;
const count = (text: string, part: string): number => text.split(part).length - 1;
const numbered = [
  { id: ID_1, teamNumber: 1, valueStreamId: null },
  { id: ID_2, teamNumber: 2, valueStreamId: null },
];

test("the sentence of the catalogue is the one of the design, in both languages", () => {
  for (const lang of ["en", "fr"] as const) assert.equal(message(lang, KEY), SENTENCE[lang], lang);
});

test("Label and reason on screen: Team 1 and Team 2 in each field and button name, the reason once between heading and list, no identifier", async () => {
  for (const [lang, word] of [["en", "Team"], ["fr", "Équipe"]] as const) {
    const html = await render(numbered, lang);
    const t = texte(html);
    for (const n of [1, 2]) {
      const team = word + " " + n;
      assert.ok(t.includes(message(lang, "bigRoom.admin.team.valueStream").replace("{team}", team)), lang + " field " + team);
      assert.ok(html.includes('aria-label="' + message(lang, "bigRoom.admin.team.attach.label").replace("{team}", team) + '"'), lang + " button " + team);
    }
    assert.equal(count(t, SENTENCE[lang]), 1, lang);
    assert.ok(t.indexOf(message(lang, "bigRoom.admin.teams.heading")) < t.indexOf(SENTENCE[lang]), lang + " after the heading");
    assert.ok(t.indexOf(SENTENCE[lang]) < t.indexOf(word + " 1"), lang + " before the list");
    for (const id of [ID_1, ID_2]) assert.ok(!html.includes(id), lang + " " + id);
  }
});

test("Name missing with names on: one team by its number, the other by name, the reason on the page", async () => {
  const t = texte(await render([{ id: ID_1, name: "Atelier Test", valueStreamId: null }, numbered[1]], "en"));
  assert.ok(t.includes("Team 2") && t.includes("Atelier Test"));
  assert.equal(count(t, SENTENCE.en), 1);
});

test("Names shown: every team has a name, the reason is absent", async () => {
  const html = await render([{ id: ID_1, name: "Atelier Test", valueStreamId: null }], "en");
  assert.ok(texte(html).includes("Atelier Test"));
  assert.ok(!texte(html).includes(SENTENCE.en));
  assert.ok(!html.includes(ID_1));
});

test("No team seen: the empty text, not the reason", async () => {
  const t = texte(await render([], "en"));
  assert.ok(t.includes(message("en", "bigRoom.admin.teams.empty")));
  assert.ok(!t.includes(SENTENCE.en));
});

test("Entry with neither name nor number: the answer is unreadable, the page shows INTERNAL and no identifier", async () => {
  const neither = [{ id: ID_1, valueStreamId: null }];
  await assert.rejects(source(neither).lire(), (error: { code?: string }) => error.code === "INTERNAL");
  const html = await render(neither, "en");
  assert.ok(texte(html).includes(message("en", "error.INTERNAL")));
  assert.ok(!html.includes(ID_1));
});
