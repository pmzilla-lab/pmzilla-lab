// Unit test: the backlog panel is closed on real data and says so (R-1117, decision of the author, 27/12, until R-1123); filled, on the
// synthetic dataset, it shows its figures. Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer } from "@mothra/contract";
import type { ReponseVue } from "@mothra/contract";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import { backlogQuery } from "../src/api/backlog.ts";
import type { BacklogReader } from "../src/api/backlog.ts";
import { SANS_FILTRES } from "../src/api/filtres.ts";
import { RefusPanneau } from "../src/api/panneaux.ts";
import { BacklogPanel } from "../src/composants/BacklogPanel.ts";
import { catalogues } from "../src/i18n/langue.ts";

const NOTICE = { fr: "Pas encore disponible sur les données réelles", en: "Not yet available on real data" } as const;

async function render(read: BacklogReader, locale: "en" | "fr"): Promise<string> {
  const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } });
  await client.prefetchQuery(backlogQuery(SANS_FILTRES, read));
  return renderToStaticMarkup(
    h(QueryClientProvider, { client }, h(IntlProvider, { locale, messages: catalogues[locale] }, h(BacklogPanel, { read, filters: SANS_FILTRES }))),
  );
}

test("filled panel on synthetic data: the five figures, no masked cell, no alert, no unavailable notice", async () => {
  const row = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items: 7919, age_mean_days: 420, age_median_days: 400, items_over_year: 6007, share_percent: 75.86 };
  const cells = Object.fromEntries(Object.entries(row).map(([k, v]) => [k, typeof v === "number" ? { state: "value", value: v } : v]));
  const view = { view: "v_team_backlog_age", threshold: null, columns: [], rows: [cells], sources: ["flow"] } as unknown as ReponseVue;
  const answer = backlogAgeAnswer({ view, dataset: "synthetic", dataDate: "2026-10-05", showNames: false });
  for (const locale of ["en", "fr"] as const) {
    const format = (n: number) => new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(n);
    const html = await render(async () => answer, locale);
    for (const figure of [7919, 420, 400, 6007, 75.86].map(format)) assert.ok(html.includes(`>${figure}<`), `${locale} ${figure}: ${html}`);
    assert.ok(!html.includes('data-state="masked"'), html);
    assert.ok(!html.includes('role="alert"'), html);
    assert.ok(!html.includes(locale === "en" ? "Unavailable on real data." : "Indisponible sur données réelles."), html);
    assert.ok(!html.includes(NOTICE[locale]), html);
  }
});

test("closed panel: NOT_FOUND reads as the notice, any other refusal stays an error", async () => {
  const refused = (code: "NOT_FOUND" | "INTERNAL"): BacklogReader => async () => {
    throw new RefusPanneau(code);
  };
  for (const locale of ["en", "fr"] as const) {
    const closed = await render(refused("NOT_FOUND"), locale);
    assert.ok(closed.includes(NOTICE[locale]), closed);
    assert.ok(!closed.includes('role="alert"') && !closed.includes("<table"), closed);
    const failed = await render(refused("INTERNAL"), locale);
    assert.ok(failed.includes('role="alert"') && !failed.includes(NOTICE[locale]), failed);
  }
});
