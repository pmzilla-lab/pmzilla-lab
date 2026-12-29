// Unit test: the backlog screens tell "no data" from "masked" (decision of the author, 23/12). Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer } from "@mothra/contract";
import type { BacklogFigures as Figures, ReponseVue } from "@mothra/contract";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import { backlogQuery } from "../src/api/backlog.ts";
import type { BacklogReader } from "../src/api/backlog.ts";
import { SANS_FILTRES } from "../src/api/filtres.ts";
import { BacklogFigures } from "../src/composants/BacklogFigures.ts";
import { BacklogPanel } from "../src/composants/BacklogPanel.ts";
import { catalogues } from "../src/i18n/langue.ts";

const COLUMNS = ["items", "age_mean_days", "age_median_days", "items_over_year", "share_percent"];

// Every figure of one row in the same state, through the contract: NULL with masking off, a masked cell with masking on.
function answer(cell: { state: "masked"; threshold: number } | { state: "no_data" }, threshold: number | null) {
  const row = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", ...Object.fromEntries(COLUMNS.map((c) => [c, cell])) };
  const view = { view: "v_team_backlog_age", threshold, columns: [], rows: [row], sources: ["flow"] } as unknown as ReponseVue;
  return backlogAgeAnswer({ view, dataset: "synthetic", dataDate: "2026-10-05", showNames: false });
}

async function screens(served: ReturnType<typeof answer>): Promise<{ panel: string; sheet: string }> {
  const read: BacklogReader = async () => served;
  const client = new QueryClient();
  await client.prefetchQuery(backlogQuery(SANS_FILTRES, read));
  const wrap = (child: ReturnType<typeof h>) =>
    renderToStaticMarkup(h(QueryClientProvider, { client }, h(IntlProvider, { locale: "en", messages: catalogues.en }, child)));
  const figures = { ...served.teams[0].points[0].backlog, quarter: "2026-07-01" } as unknown as Figures;
  return { panel: wrap(h(BacklogPanel, { read, filters: SANS_FILTRES })), sheet: wrap(h(BacklogFigures, { figures })) };
}

const count = (html: string, text: string): number => html.split(`>${text}<`).length - 1;

test("nothing there reads \"no data\" on the panel and on the sheet, never masked", async () => {
  const { panel, sheet } = await screens(answer({ state: "no_data" }, null));
  for (const html of [panel, sheet]) {
    assert.equal(count(html, "no data"), COLUMNS.length, html);
    assert.ok(!html.includes("masked") && !html.includes("share not shown"), html);
  }
});

test("a value hidden by masking reads masked, never \"no data\" and never in clear", async () => {
  const { panel, sheet } = await screens(answer({ state: "masked", threshold: 5 }, 5));
  for (const html of [panel, sheet]) {
    assert.equal(count(html, "masked"), 3, html);
    assert.equal(count(html, "share not shown (count too small or zero share)"), 2, html);
    assert.ok(!html.includes("no data"), html);
  }
});
