// The page "Reach by release" adds where masking is set under the reason of a trend that masking alone removes (masking-optional D15).
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { reachByRelease } from "@mothra/contract/reach";

import { CLE_REACH } from "../src/api/reach.ts";
import type { SourceReach } from "../src/api/reach.ts";
import { droitsDe } from "../src/api/comptes.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageReach } from "../src/pages/PageReach.ts";
import { rendre } from "./rendu.ts";

const release = (i: number, solution: number) => ({
  release: "r" + i,
  releaseDate: "2027-0" + i + "-01",
  declaration: { solution, need: 8, outcome: 7, declaredAt: "2026-12-01" },
});

function page(solutions: number[]): string {
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  client.setQueryData([...CLE_REACH, "products"], [{ id: "p", name: "Product" }]);
  client.setQueryData([...CLE_REACH, "reading", "p"], reachByRelease({ threshold: 5, releases: solutions.map((s, i) => release(i + 1, s)) }));
  const droits = droitsDe({ id: "admin-a", roles: ["admin"], admin: true });
  return rendre(h(QueryClientProvider, { client }, h(PageReach, { source: {} as SourceReach, droits })), "en");
}

const reason = catalogues.en["reach.reason.too_few_releases"]!;

test("trend removed by masking: the setting follows the reason", () => {
  const html = page([9, 2, 6]);
  assert.ok(html.indexOf('data-note="masking-setting"') > html.indexOf(reason));
  assert.match(html, /href="#\/reglages\/petits-nombres"/);
});

test("too few declared releases: the reason alone", () => {
  const html = page([2, 2]);
  assert.ok(html.includes(reason));
  assert.ok(!html.includes('data-note="masking-setting"'));
});
