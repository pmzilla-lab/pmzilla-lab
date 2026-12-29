// Author's trial of 28/12 (audit R-912): with the team-names setting on, a caller without the account role agile_lead gets screens that
// work: the dashboard page (lead and cycle time, team filter, backlog panel) and the table of a view show no error. The answers are the
// ones the service layer gives such a caller (the contract's functions with the names left out; the server tests of R-912 prove that this
// is what it sends), read by the readers of the front. Server-side rendering, no browser. Invented team names only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer } from "@mothra/contract";
import type { ReponseVue } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import { backlogQuery } from "../src/api/backlog.ts";
import { plageEffective, trimestresDisponibles } from "../src/api/filtres.ts";
import { lireLeadCycleHttp, readBacklogHttp } from "../src/api/http.ts";
import { CLE_IDENTIFIANT } from "../src/api/identifiant.ts";
import { optionsLeadCycle } from "../src/api/leadCycle.ts";
import { lireVue } from "../src/api/vue.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ContenuVue } from "../src/pages/PageSquelette.ts";
import { PageTableau } from "../src/pages/PageTableau.ts";
import { reponseCompleteDesEquipes, reponseVueServie, specComplete } from "./reponses-contrat.ts";

const NAMES = ["Équipe Exemple", "Atelier Test"];
const IDS = NAMES.map((name) => identifiantEquipe(name));
const DATE = "2026-10-27";

const stored = new Map<string, string>();
(globalThis as { window?: unknown }).window = { localStorage: { getItem: (key: string) => stored.get(key) ?? null } };

// The three readings as served to a caller without the role: no `team` anywhere.
const lead = reponseCompleteDesEquipes(NAMES.map((name) => specComplete(name, { lm: 29, lp: 60, cm: 7, cp: 15 })), false, DATE);
const backlogRows = NAMES.map((team) => ({
  team, kind: "backlog", quarter_start: "2026-07-01",
  items: { state: "value", value: 40 }, age_mean_days: { state: "value", value: 20 }, age_median_days: { state: "value", value: 18 },
  items_over_year: { state: "value", value: 0 }, share_percent: { state: "value", value: 0 },
}));
const backlog = backlogAgeAnswer({ view: { view: "v_team_backlog_age", threshold: null, columns: [], rows: backlogRows, sources: ["flow"] } as unknown as ReponseVue, dataset: "synthetic", dataDate: DATE, showNames: false });
const view = reponseVueServie("v_team_status", NAMES.map((team) => ({ team, type: "story", status_category: "done", status: "closed", tickets: 41 })), { afficherNoms: false });

const asked: string[] = [];
const answers = (async (url: string) => {
  asked.push(url);
  const body = url.startsWith("/api/views/") ? view : url.startsWith("/api/dashboards/backlog_age") ? backlog : lead;
  return new Response(JSON.stringify(body), { status: 200 });
}) as unknown as typeof fetch;

const errors = Object.entries(catalogues.en).filter(([key]) => key.startsWith("error.")).map(([, text]) => text as string);

function usable(html: string, what: string): void {
  assert.ok(!html.includes('role="alert"'), what + ": no alert");
  for (const text of errors) assert.ok(!html.includes(text), what + ": no error text");
  assert.ok(!/\bundefined\b|\bNaN\b|\[object /.test(html), what + ": nothing broken on screen");
  for (const name of NAMES) assert.ok(!html.includes(name), what + ": no team name");
}

for (const [who, caller] of [["no identifier", undefined], ["author without agile_lead", "author-a"]] as Array<[string, string | undefined]>) {
  test(`setting on, ${who}: the dashboard and the view are usable, teams by opaque identifier, no error`, async () => {
    stored.clear();
    if (caller !== undefined) stored.set(CLE_IDENTIFIANT, caller);
    asked.length = 0;
    const team = IDS[1]!;
    const read = () => lireLeadCycleHttp(answers);
    const readBacklog = (filters: Parameters<typeof readBacklogHttp>[0]) => readBacklogHttp(filters, answers);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const answer = await client.fetchQuery(optionsLeadCycle(read));
    const range = plageEffective(undefined, undefined, trimestresDisponibles(answer));
    await client.fetchQuery(backlogQuery({ team, from: range.from, to: range.to }, readBacklog));
    const served = await lireVue("v_team_status", answers);
    const wrap = (child: ReturnType<typeof h>) =>
      renderToStaticMarkup(h(QueryClientProvider, { client }, h(IntlProvider, { locale: "en", messages: catalogues.en }, child)));
    // The four count panels hold no team name: left loading here.
    const props = { source: { lire: read, creer: async () => ({ id: "d-1", state: "draft" }), simulee: false }, panneaux: { lire: () => new Promise<never>(() => {}), readBacklog }, filtres: { team, from: undefined, to: undefined }, surFiltres: () => {} };
    const dashboard = wrap(h(PageTableau, props as never));
    const table = wrap(h(ContenuVue, { etat: { genre: "donnees", reponse: served } }));
    client.clear();

    assert.equal(asked.length, 3, "the two dashboards and the view are read");
    usable(dashboard, "dashboard");
    usable(table, "view");
    for (const id of IDS) assert.ok(new RegExp(`<option value="${id}"[^>]*>${id}</option>`).test(dashboard), "the filter offers the identifier");
    assert.ok(dashboard.includes(`<option value="${team}" selected="">`), "the team asked is selected");
    assert.ok(dashboard.includes(">29<"), "the figures of the team are shown");
    const panel = /<section class="panneau" data-panel="backlog_h2">.*?<\/section>/s.exec(dashboard)?.[0] ?? "";
    assert.ok(panel.includes(`>${team}</th>`), "the backlog table names its row by identifier");
    assert.equal(table.split(">41<").length - 1, 2, "both rows of the view are drawn");
  });
}
