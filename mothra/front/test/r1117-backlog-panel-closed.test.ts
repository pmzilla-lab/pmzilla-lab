// R-1117, decision of the author, 27/12: the backlog panel closed on real data (404 NOT_FOUND) says it is not yet available, with no alert
// and no table; on synthetic data the panel is unchanged. Invented figures.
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

test("closed panel on real data: the notice in both languages, no alert, no table", async () => {
  const read: BacklogReader = async () => {
    throw new RefusPanneau("NOT_FOUND");
  };
  for (const locale of ["fr", "en"] as const) {
    const html = await render(read, locale);
    assert.ok(html.includes(NOTICE[locale]), html);
    assert.ok(!html.includes('role="alert"') && !html.includes("<table"), html);
  }
});

test("synthetic panel unchanged: the table, no notice", async () => {
  const row = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items: 7919, age_mean_days: 420, age_median_days: 400, items_over_year: 6007, share_percent: 75.86 };
  const cells = Object.fromEntries(Object.entries(row).map(([k, v]) => [k, typeof v === "number" ? { state: "value", value: v } : v]));
  const view = { view: "v_team_backlog_age", threshold: null, columns: [], rows: [cells], sources: ["flow"] } as unknown as ReponseVue;
  const answer = backlogAgeAnswer({ view, dataset: "synthetic", dataDate: "2026-10-05", showNames: false });
  for (const locale of ["fr", "en"] as const) {
    const html = await render(async () => answer, locale);
    assert.ok(html.includes("<table") && !html.includes(NOTICE[locale]), html);
  }
});
