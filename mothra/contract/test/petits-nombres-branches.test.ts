// Branches of the optional masking and of the backlog panel that no other test reached (change masking-optional, coverage floor). Synthetic only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer, shareState } from "../src/backlog.ts";
import { chargerContrat } from "../src/chargeur.ts";
import { appliquerRegle, masquerCorps } from "../src/regle-petits-nombres.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";
import { partsDAttente } from "../src/parts-attente.ts";
import { servirTableau, servirVue } from "../src/servir.ts";
import { fiche, TROIS } from "./fiche-de-vues.ts";

const CONTRAT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));
const vue = (nom: string) => CONTRAT.views.find((v) => v.name === nom)!;
const value = (n: number) => ({ state: "value" as const, value: n });
const masked = { state: "masked" as const, threshold: 5 };
const noData = { state: "no_data" as const };

test("masking on: a share of 0 or 100 hides the share and its count, masking off shows them", () => {
  const view = vue("v_team_unplanned_share");
  const row = { unplanned: 30, done: 30, share_percent: 100 };
  const [on] = appliquerRegle(view, [row], 5);
  assert.deepEqual(on.share_percent, masked);
  assert.deepEqual(on.unplanned, masked);
  assert.deepEqual(appliquerRegle(view, [row], null)[0].share_percent, value(100));
});

test("a view value that is not a finite number is refused", () => {
  const view = vue("v_team_unplanned_share");
  assert.throws(() => appliquerRegle(view, [{ unplanned: "12" }], 5), TypeError);
  assert.throws(() => appliquerRegle(view, [{ unplanned: Number.NaN }], 5), TypeError);
});

test("frozen body: a rare count of epics masks the governance statistics, the small cells and the truncated share", () => {
  const measure = { state: "value" as const, value: 12, items: 40 };
  const governance = (epics: number, skipped: number) => ({
    pooledYear: { epics: value(epics), skipped: value(skipped), medianDays: measure, p85Days: noData, medianShare: measure, p85Share: measure },
    truncatedShare: value(10),
  });
  const read = (epics: number, skipped: number) =>
    masquerCorps({ ...fiche("lead_cycle_h1", TROIS), governance: governance(epics, skipped) } as never, 5) as unknown as {
      governance: { pooledYear: Record<string, unknown>; truncatedShare: { state: string } };
    };
  const rare = read(4, 30);
  for (const key of ["epics", "medianDays", "medianShare", "p85Share"]) assert.deepEqual(rare.governance.pooledYear[key], masked, key);
  assert.deepEqual(rare.governance.pooledYear.p85Days, noData);
  assert.equal(rare.governance.truncatedShare.state, "masked");
  const large = read(40, 30);
  assert.deepEqual(large.governance.pooledYear.medianDays, measure);
  assert.equal(large.governance.truncatedShare.state, "value");
});

test("frozen backlog figures: ages rest on the items, a full or zero share hides its count and the ages", () => {
  const read = (backlog: Record<string, unknown>) =>
    (masquerCorps({ ...fiche("lead_cycle_h1", TROIS), backlog } as never, 5) as unknown as { backlog: Record<string, unknown> }).backlog;
  const ages = { ageMeanDays: value(100), ageMedianDays: value(90) };
  const plain = { ...ages, items: value(40), itemsOverYear: value(10), sharePercent: value(25) };
  assert.deepEqual(read(plain), plain);
  const full = read({ ...plain, sharePercent: value(100) });
  for (const key of ["ageMeanDays", "ageMedianDays", "itemsOverYear", "sharePercent"]) assert.deepEqual(full[key], masked, key);
  assert.deepEqual(read({ ...plain, items: value(4) }).ageMeanDays, masked);
  const bare = read({ ageMeanDays: noData, ageMedianDays: noData });
  assert.deepEqual(bare, { ageMeanDays: noData, ageMedianDays: noData });
  assert.deepEqual(read({ ...plain, sharePercent: noData }).sharePercent, noData);
});

test("names shown: dashboard teams are ordered by name, a view keeps them with the kind of each row", () => {
  const teams = [{ teamId: "a", team: "team-b", points: [] }, { teamId: "b", team: "team-a", points: [] }, { teamId: "c", points: [] }];
  const served = servirTableau({ teams } as never, { jeu: "synthetic", afficherNoms: true });
  assert.deepEqual(served.teams.map((t) => t.team), [undefined, "team-a", "team-b"]);
  const view: ReponseVue = { view: "v", threshold: null, columns: ["team"], rows: [{ team: "team-a" }, { team: null }], sources: ["flow"] };
  assert.deepEqual(servirVue(view, { afficherNoms: true }).rows.map((r) => r.kind), ["team", "no_team"]);
});

test("backlog panel: a share with no threshold is not shown, and the answer follows the team and quarters asked", () => {
  assert.equal(shareState(value(50), undefined), "share_not_shown");
  const row = (team: string, quarter_start: string): LigneReponse => ({
    kind: "backlog", team, quarter_start, items: value(40), age_mean_days: value(10), age_median_days: value(9),
    items_over_year: value(10), share_percent: value(25),
  });
  const view: ReponseVue = { view: "v_team_backlog_age", threshold: null, columns: [], sources: ["flow"],
    rows: [row("team-b", "2026-04-01"), row("team-b", "2026-07-01"), row("team-a", "2026-07-01")] };
  const input = { view, dataset: "synthetic" as const, dataDate: "2026-10-05", showNames: true };
  assert.deepEqual(backlogAgeAnswer(input).teams.map((t) => t.team), ["team-a", "team-b"]);
  const one = backlogAgeAnswer({ ...input, showNames: false, identifiantEquipe: (n) => n, team: "team-b", quarters: ["2026-Q3"] });
  assert.deepEqual(one.teams.map((t) => [t.team, t.teamId, t.points.map((p) => p.quarter)]), [[undefined, "team-b", ["2026-Q3"]]]);
});

test("an unknown view masks nothing it does not list and refuses by default any measure, masking on", () => {
  const view = { name: "v_not_declared", plainColumns: ["team"], countColumns: [], maskableColumns: ["median_days"] };
  const [row] = appliquerRegle(view as never, [{ median_days: 3 }], 5);
  assert.equal(row.team, null);
  assert.deepEqual(row.median_days, masked);
});

test("waiting bars: an absent ratio is insufficient, a ratio without data has no number, a missing threshold is an error", () => {
  const sheet = fiche("lead_cycle_h1", TROIS);
  const ratios = { quarters: [], pooledYear: { quarter: "pooled_year", median: noData } };
  const bars = partsDAttente({ ...sheet, ratios } as never)!;
  assert.deepEqual(bars.median, { state: "no_data" });
  assert.deepEqual(bars.p85, { state: "insufficient_sample" });
  assert.throws(() => partsDAttente({ ...sheet, method: { ...sheet.method, thresholds: [] } }), /seuil absent/);
});
