// R-1117: the front's copy of the kinds closed on real data whose published sheets stay readable, and what the conviction page shows for them.
import assert from "node:assert/strict";
import { test } from "node:test";

import { REAL_DATA_PUBLISHED_ONLY_KINDS, REAL_DATA_SHEET_KINDS } from "@mothra/contract";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { convictionsServies } from "../src/Application.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import { CLE_LEAD_CYCLE } from "../src/api/leadCycle.ts";
import { ErreurApi } from "../src/api/vue.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { graphiquesOfferts, PUBLISHED_ONLY_ON_REAL_DATA } from "../src/pages/PageTableau.ts";
import { rendre } from "./rendu.ts";

const NOTICE = catalogues.en["tableau.backlog.unavailable"];

async function page(genre: "backlog_h2" | "lead_cycle_h1", dataset: "real" | "synthetic", id?: string): Promise<string> {
  const read = () => Promise.reject(new ErreurApi("NOT_FOUND"));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } });
  client.setQueryData(CLE_LEAD_CYCLE, { teams: [], dataset });
  if (id !== undefined) await client.prefetchQuery({ ...optionsFiche(read, id), retry: false });
  return rendre(h(QueryClientProvider, { client }, h(PageConviction, { conviction: { genre, ...(id === undefined ? {} : { id }) }, lire: read } as never)), "en");
}

test("the published-only kinds are the contract's closed list, apart from the open one", () => {
  assert.deepEqual([...PUBLISHED_ONLY_ON_REAL_DATA], [...REAL_DATA_PUBLISHED_ONLY_KINDS]);
  assert.ok(Object.isFrozen(REAL_DATA_PUBLISHED_ONLY_KINDS));
  assert.ok(REAL_DATA_PUBLISHED_ONLY_KINDS.every((kind) => !REAL_DATA_SHEET_KINDS.includes(kind)));
});

test("a published-only kind keeps its page on real data and is not offered in the form", () => {
  for (const kind of PUBLISHED_ONLY_ON_REAL_DATA) {
    assert.ok(convictionsServies(true).includes(kind), kind);
    assert.ok(!graphiquesOfferts(true).includes(kind), kind);
    assert.ok(graphiquesOfferts(false).includes(kind), kind);
  }
});

test("the page of a published-only kind on real data without a sheet shows the notice and invites to no creation; the synthetic one is unchanged", async () => {
  const real = await page("backlog_h2", "real");
  assert.ok(real.includes(NOTICE));
  assert.ok(!real.includes(catalogues.en["conviction.empty"]));
  const synthetic = await page("backlog_h2", "synthetic");
  assert.ok(!synthetic.includes(NOTICE));
  assert.ok(synthetic.includes(catalogues.en["conviction.empty"]));
  assert.ok(!(await page("lead_cycle_h1", "real")).includes(NOTICE));
});

test("a sheet in progress of a published-only kind, refused by the service, reads as the notice, never as an error", async () => {
  const html = await page("backlog_h2", "real", "7");
  assert.ok(html.includes(NOTICE), html);
  assert.doesNotMatch(html, /role="alert"/);
  assert.match(await page("lead_cycle_h1", "real", "7"), /role="alert"/);
});
