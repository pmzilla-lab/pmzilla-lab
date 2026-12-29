import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { IntlProvider } from "react-intl";

import type { BacklogFigures as Figures, ReponseVue } from "@mothra/contract";
import { backlogAgeAnswer } from "@mothra/contract";

import { BacklogFigures } from "../src/composants/BacklogFigures.ts";
import { ExplicationsConcurrentes } from "../src/composants/ExplicationsConcurrentes.ts";
import { catalogues } from "../src/i18n/langue.ts";

// Decision of the author (22/12) and spec 1ee188945: a zero or full share and a masked one read alike; the screens compare no value with zero.
const render = (figures: Figures, locale: "en" | "fr"): string =>
  renderToStaticMarkup(h(IntlProvider, { locale, messages: catalogues[locale] }, h(BacklogFigures, { figures })));

test("a zero or full share arrives masked from the contract and renders the same neutral text as a masked one, in both languages", () => {
  const texts = { en: "share not shown (count too small or zero share)", fr: "part non affichée (effectif trop petit ou part nulle)" } as const;
  const served = (over: number | null, share: number | null): Figures => {
    const row = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items: 80, age_mean_days: 40, age_median_days: 35, items_over_year: over, share_percent: share };
    const cells = Object.fromEntries(Object.entries(row).map(([k, v]) => [k, v === null ? { state: "masked", threshold: 5 } : typeof v === "number" ? { state: "value", value: v } : v]));
    const view = { view: "v_team_backlog_age", threshold: 5, columns: [], rows: [cells], sources: ["flow"] } as unknown as ReponseVue;
    return backlogAgeAnswer({ view, dataset: "synthetic", dataDate: "2026-10-05", showNames: false }).teams[0].points[0].backlog as unknown as Figures;
  };
  const masked = served(null, null);
  for (const [over, share] of [[0, 0], [80, 100]] as const) {
    const got = served(over, share);
    assert.deepEqual([got.itemsOverYear?.state, got.sharePercent?.state], ["masked", "masked"], String(share));
    for (const locale of ["en", "fr"] as const) {
      const html = render({ ...got, quarter: "2026-07-01" }, locale);
      assert.equal(html, render({ ...masked, quarter: "2026-07-01" }, locale));
      assert.equal(html.split(texts[locale]).length - 1, 2);
    }
  }
});

test("no backlog screen compares a value with zero (static)", () => {
  const folder = new URL("../src/composants/", import.meta.url);
  const screens = readdirSync(folder).filter((f) => f.startsWith("Backlog"));
  assert.ok(screens.includes("BacklogFigures.ts") && screens.includes("BacklogPanel.ts"), screens.join());
  const comparing = screens.filter((f) => /\.value\s*(?:[=!]==?|[<>]=?)\s*0\b/.test(readFileSync(new URL(f, folder), "utf8")));
  assert.deepEqual(comparing, []);
});

// Spec 1ee188945: a team share masked, zero or full reads "not measurable" (reason `masked`) with the text of `share_not_shown`.
test("the unplanned work explanation with the reason masked shows the neutral text of share_not_shown, in both languages", () => {
  const texts = { en: "share not shown (count too small or zero share)", fr: "part non affichée (effectif trop petit ou part nulle)" } as const;
  for (const locale of ["en", "fr"] as const) {
    const html = renderToStaticMarkup(h(IntlProvider, { locale, messages: catalogues[locale] }, h(ExplicationsConcurrentes, { explications: [{ name: "unplanned_work", state: "not_measurable", reason: "masked" }], signalMontre: false, motifsSignal: [], avecSignal: false })));
    assert.ok(html.includes(texts[locale]), html);
  }
});
