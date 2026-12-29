// Acceptance tests of mothra-conviction-published-sheets (R-1112), the opening of the conviction page: the newest settled sheet, else the newest;
// no browser memory; the link to the list. Written before the code by the tester agent. Invented values only.
// Assumption (single place to correct): the lister is called (state, kind) and its options are optionsListeFiches(lister, state, kind).
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import type { SheetChart } from "@mothra/contract/listes-fiche";

import { optionsListeFiches } from "../src/api/cycleFiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import type { LecteurFiche } from "../src/api/ficheLecture.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre } from "./rendu.ts";

const GENRE: SheetChart = "lead_cycle_h1";

async function open(verdicts: Array<[string, string]>, read: string | undefined, extra: Record<string, unknown> = {}) {
  const calls: unknown[][] = [];
  const entries = verdicts.map(([id, verdict]) => ({ id, chart: GENRE, scope: "team.0123456789abcdef", dataDate: "2026-12-20", state: "published", verdict, teamNumber: 1 }));
  const reply = Object.assign([...entries], { sheets: entries, more: false });
  const lister = async (...args: unknown[]) => {
    calls.push(args);
    return reply;
  };
  const readIds: string[] = [];
  const lire: LecteurFiche = async (id) => {
    readIds.push(id);
    return ficheH1("confirmed");
  };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  await client.prefetchQuery((optionsListeFiches as (...a: unknown[]) => never)(lister, "published", GENRE));
  if (read !== undefined) await client.prefetchQuery(optionsFiche(lire, read));
  const props = { conviction: { genre: GENRE }, lire, listerFiches: lister, ...extra } as never;
  const html = rendre(h(QueryClientProvider, { client }, h(PageConviction, props)), "en");
  return { html, calls, readIds };
}

test("Settled sheet first: A not settled, B refuted, C confirmed opens B, lister asked for the kind", async () => {
  const { html, calls, readIds } = await open([["1", "not_settled"], ["2", "refuted"], ["3", "confirmed"]], "2");
  assert.deepEqual(calls, [["published", GENRE]]);
  assert.match(html, /class="badge/);
  assert.deepEqual(readIds, ["2"]);
});

test("Settled means for or against alike: inconclusive then contradicted opens the second, supported the same", async () => {
  for (const verdict of ["contradicted", "supported"]) {
    const { html } = await open([["1", "inconclusive"], ["2", verdict]], "2");
    assert.match(html, /class="badge/, verdict);
  }
});

test("None settled: the newest is opened", async () => {
  const { html, calls } = await open([["1", "insufficient_sample"], ["2", "not_settled"]], "1");
  assert.deepEqual(calls, [["published", GENRE]]);
  assert.match(html, /class="badge/);
});

test("Masked sheet is not opened first: A masked, B confirmed opens B", async () => {
  const { html } = await open([["1", "masked"], ["2", "confirmed"]], "2");
  assert.match(html, /class="badge/);
});

test("Remembered sheet: a memory given by an earlier caller is not used, the page follows the list", async () => {
  const { html, calls } = await open([["2", "confirmed"]], "2", { fichePrecedente: () => "9" });
  assert.deepEqual(calls, [["published", GENRE]]);
  assert.match(html, /class="badge/);
});

test("No sheet known: the empty state holds the link to the list, and no sheet is read", async () => {
  const { html, readIds } = await open([], undefined);
  assert.match(html, /href="#\/conviction-sheets\/lead_cycle_h1"/);
  assert.doesNotMatch(html, /class="badge/);
  assert.deepEqual(readIds, []);
});

test("A sheet shown keeps the link to the list", async () => {
  const { html } = await open([["2", "confirmed"]], "2");
  assert.match(html, /href="#\/conviction-sheets\/lead_cycle_h1"/);
});
