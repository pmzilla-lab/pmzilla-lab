// Acceptance test of mothra-conviction-published-sheets (R-1112), "The list shows no team name or identifier to who may not read the name": the
// names read for one identifier are not shown to the next one, a list already on screen included (review of R-1112, finding 1). Invented name only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { QueryClient, QueryClientProvider, QueryObserver } from "@tanstack/react-query";
import { createElement as h } from "react";

import { dropPreviousCallerAnswers } from "../src/api/callerCache.ts";
import { optionsListeFiches } from "../src/api/cycleFiche.ts";
import type { ListeurFiches, ResumeFiche } from "../src/api/cycleFiche.ts";
import { PagePublishedSheets } from "../src/pages/PagePublishedSheets.ts";
import { rendre, texte } from "./rendu.ts";

const NAME = "Atelier Test";
const GENRE = "lead_cycle_h1";
const entry = (extra: Partial<ResumeFiche>): ResumeFiche => ({ id: "17", chart: GENRE, scope: "team.0123456789abcdef", dataDate: "2026-12-20", state: "published", verdict: "confirmed", ...extra });

test("Administrator after an Agile Lead in the same tab: the list on screen no longer shows the name, and is read again", async () => {
  let caller = "lead";
  let release: () => void = () => {};
  const lister: ListeurFiches = () =>
    caller === "lead" ? Promise.resolve([entry({ team: NAME })]) : new Promise((resolve) => (release = () => resolve([entry({ teamNumber: 1 })])));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const options = optionsListeFiches(lister, "published", GENRE);
  const observer = new QueryObserver(client, options);
  const leave = observer.subscribe(() => {});
  await client.fetchQuery(options);
  const screen = () => texte(rendre(h(QueryClientProvider, { client }, h(PagePublishedSheets, { genre: GENRE, lister })), "en"));
  assert.ok(screen().includes(NAME), "control: the Agile Lead reads the name");

  caller = "admin";
  dropPreviousCallerAnswers(client);
  assert.ok(!screen().includes(NAME), "the name is not drawn while the list is read again");
  assert.ok(!JSON.stringify(observer.getCurrentResult().data ?? null).includes(NAME), "the mounted page holds no name");

  release();
  await client.ensureQueryData(options);
  assert.ok(screen().includes("Team 1"));
  assert.ok(!screen().includes(NAME));
  leave();
  client.clear();
});

test("the application drops the answers of the previous caller when an identifier is saved", () => {
  const source = readFileSync(fileURLToPath(new URL("../src/Application.ts", import.meta.url)), "utf8");
  assert.match(source, /issue === "saved"\)\s*\{?\s*dropPreviousCallerAnswers\(client\)/);
});
