// Acceptance tests of mothra-conviction-published-sheets (R-1112), mothra-front: "Home and navigation unchanged" and "Only the list of published
// sheets holds several teams". The answers of the list are in memory while each screen is drawn. Invented names only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { Application } from "../src/Application.ts";
import { optionsListeFiches } from "../src/api/cycleFiche.ts";
import type { ListeurFiches, ResumeFiche } from "../src/api/cycleFiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { PagePublishedSheets } from "../src/pages/PagePublishedSheets.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const GENRE = "lead_cycle_h1";
const NAMES = ["Atelier Test", "Atelier Bis"];
const entries: ResumeFiche[] = NAMES.map((team, i) => ({ id: String(41 - i), chart: GENRE, scope: "team.0123456789abcde" + i, dataDate: "2026-12-2" + (6 - i), state: "published", verdict: i === 0 ? "refuted" : "confirmed", team }));
const lister: ListeurFiches = async () => entries;

async function memory(): Promise<QueryClient> {
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  await client.prefetchQuery(optionsListeFiches(lister, "published", GENRE));
  await client.prefetchQuery(optionsFiche(async () => ficheH1("confirmed"), "41"));
  return client;
}
const draw = (client: QueryClient, element: Parameters<typeof rendre>[0]): string => rendre(h(QueryClientProvider, { client }, element), "en");

test("Home and navigation unchanged: neither shows a verdict or a team, neither links to the list", async () => {
  const cycle = { lister, relire: async () => ({ ok: true }), publier: async () => ({ ok: true }) } as never;
  const html = draw(await memory(), h(Application, { cycle, convictionsLivrees: [GENRE] }));
  assert.match(html, /<nav\b/);
  assert.doesNotMatch(html, /class="badge|data-etat=|href="#\/conviction-sheets/);
  for (const name of NAMES) assert.ok(!html.includes(name), name);
});

test("Only the list of published sheets holds several teams: it shows both, the conviction page shows no team of the list beside its sheet", async () => {
  const client = await memory();
  const list = texte(draw(client, h(PagePublishedSheets, { genre: GENRE, lister })));
  for (const name of NAMES) assert.ok(list.includes(name), name);
  const page = draw(client, h(PageConviction, { conviction: { genre: GENRE }, listerFiches: lister, lire: async () => ficheH1("confirmed") }));
  assert.match(page, /class="badge/);
  for (const name of NAMES) assert.ok(!texte(page).includes(name), name);
});
