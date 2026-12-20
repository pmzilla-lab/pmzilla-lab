// R-20261031-61 (Q113, rule 2 of the testing practice): the answers of the server used by the front tests come out of the contract's
// functions, applied to synthetic rows of the views. This file checks the helper itself (reponses-contrat.ts) and the move of the "dataset,
// then reduction" gesture into the contract: the front and the server call the same `servirTableau`, there is no copy of it.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { SchemaReponseVue, corpsDepuisVues, reduitEnMode, servirTableau } from "@mothra/contract";
import type { PanneauReduit, PanneauStoriesInout, ReponseLeadCycle } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";
import Value from "typebox/value";

import {
  DEBUTS,
  EQUIPES,
  MODE_REEL,
  MODE_REEL_NOMS,
  MODE_SYNTHETIQUE,
  MODE_SYNTHETIQUE_NOMS,
  corpsReel,
  entreeCorps,
  lignesEquipes,
  panneauServi,
  reponseComplete,
  reponseCompleteDesEquipes,
  reponseDesEquipes,
  reponseServie,
  reponseVueLeadCycle,
  reponseVueServie,
  specComplete,
  specMasquee,
} from "./reponses-contrat.ts";

const RACINE = new URL("../../", import.meta.url).pathname;

test("the helper serves three generic teams, three closed quarters and a pooled-year point each, product line empty", () => {
  const reponse = reponseComplete();
  // R-20261104-36 N1 (a), task 45.1: the service layer, setting off, leaves `team` out; the identifiers stay (one per generic team).
  const ids = reponse.teams.map((t) => t.teamId);
  assert.deepEqual([...ids].sort(), EQUIPES.map((nom) => identifiantEquipe(nom)).sort());
  assert.deepEqual(ids, [...ids].sort(), "names off: the series come in the order of the identifiers (Q238)");
  assert.ok(reponse.teams.every((t) => !("team" in t)), "no team name in the series");
  assert.deepEqual(reponse.product, []);
  assert.equal(reponse.dataset, "synthetic");
  assert.equal(reponse.threshold, 5);
  assert.equal(DEBUTS.length, 3);
  for (const equipe of reponse.teams) {
    assert.deepEqual(equipe.points.map((p) => p.quarter), ["2026-Q1", "2026-Q2", "2026-Q3", "pooled_year"]);
  }
});

test("the helper holds a masked cell and an insufficient sample, produced by the masking and by tableauLeadCycle", () => {
  const equipes = reponseComplete().teams;
  const parNom = (nom: string) => {
    const serie = equipes.find((t) => t.teamId === identifiantEquipe(nom));
    assert.ok(serie !== undefined, nom);
    return serie;
  };
  const [a, b, c] = [parNom("team-a"), parNom("team-b"), parNom("team-c")];
  assert.ok(a.points.every((p) => p.lead.state === "value" && p.cycle.state === "value" && p.items.state === "value"));
  // team-b: the quarter under the floor is masked, and so is its pooled year (the series rule of the contract)
  assert.equal(b.points[0].lead.state, "masked");
  assert.equal(b.points[0].items.state, "masked");
  assert.equal(b.points[3].lead.state, "masked");
  // team-c: eight items are shown but under the reliability size: an insufficient sample, with its count shown
  assert.equal(c.points[1].lead.state, "insufficient_sample");
  assert.equal(c.points[1].cycle.state, "insufficient_sample");
  assert.deepEqual(c.points[1].items, { state: "value", value: 8 });
});

test("a masked cell of the served answer holds no value: nothing of the masked count is kept", () => {
  const masquee = reponseComplete().teams[1].points[0];
  assert.deepEqual(masquee.items, { state: "masked", threshold: 5 });
  assert.doesNotMatch(JSON.stringify(masquee), /"value"/);
});

test("on real data the contract's servirTableau gives the reduced form: dataset code, medians and states kept, no count", () => {
  assert.equal(reduitEnMode(MODE_REEL), true);
  assert.equal(reduitEnMode(MODE_SYNTHETIQUE), false);
  const complete = reponseComplete();
  const reduite = reponseServie(MODE_REEL);
  assert.equal(reduite.dataset, "real");
  assert.equal(reduite.teams.length, complete.teams.length);
  const equipes: ReadonlyArray<{ points: ReadonlyArray<{ quarter: string; lead: unknown; cycle: unknown }> }> = reduite.teams;
  equipes.forEach((equipe, i) => {
    assert.deepEqual(equipe.points.map((p) => [p.quarter, p.lead, p.cycle]), complete.teams[i].points.map((p) => [p.quarter, p.lead, p.cycle]));
    for (const point of equipe.points) assert.equal("items" in point, false);
  });
  assert.doesNotMatch(JSON.stringify(reduite), /"items"/);
});

test("the day the counts are allowed on real data, the answer is complete again, with the dataset code", () => {
  const autorise = { jeu: "real" as const, comptesAutorises: true };
  assert.equal(reduitEnMode(autorise), false);
  const complete: ReponseLeadCycle = reponseComplete();
  assert.deepEqual(reponseServie(autorise), { ...complete, dataset: "real" });
});

test("servirTableau, reduitEnMode, servirCorps and servirPanneau are defined in the contract only: the server re-exports them, no copy", () => {
  const contrat = readFileSync(`${RACINE}contract/src/reduction.ts`, "utf8");
  for (const nom of ["reduitEnMode", "servirCorps", "servirTableau", "servirPanneau"]) {
    assert.match(contrat, new RegExp(`export function ${nom}\\(`), nom);
    assert.doesNotMatch(readFileSync(`${RACINE}server/src/service.ts`, "utf8"), new RegExp(`function ${nom}\\b`), nom);
  }
  assert.equal(typeof servirTableau, "function");
});

// ---- the constructors added for the migration of the front tests (task 19.9, lot 0; R-20261115-63) ----------------------------------

test("a team entirely masked: every cell of its three quarters and of its pooled year is the masked cell, whatever its statistics", () => {
  const reponse = reponseCompleteDesEquipes([specMasquee("team-x"), specComplete("team-y", { lm: 33, lp: 70, cm: 8, cp: 18 })]);
  const parId = (nom: string) => reponse.teams.find((t) => t.teamId === identifiantEquipe(nom));
  const masquee = parId("team-x");
  assert.ok(masquee !== undefined);
  assert.deepEqual(masquee.points.map((p) => p.quarter), ["2026-Q1", "2026-Q2", "2026-Q3", "pooled_year"]);
  for (const point of masquee.points) {
    assert.deepEqual([point.lead, point.cycle, point.items], Array(3).fill({ state: "masked", threshold: 5 }), point.quarter);
  }
  // the other team is not touched by the masked one: its cells are values (40 items a quarter, 120 the pooled year)
  const lisible = parId("team-y");
  assert.ok(lisible !== undefined);
  assert.deepEqual(lisible.points.map((p) => p.lead), Array(4).fill({ state: "value", value: 33 }));
  assert.deepEqual(lisible.points.map((p) => p.items), [40, 40, 40, 120].map((value) => ({ state: "value", value })));
  assert.deepEqual(lisible.points.map((p) => p.cycle), Array(4).fill({ state: "value", value: 8 }));
});

test("the rows of a team come from its counts per quarter: the pooled year is their sum, and each quarter has its own state", () => {
  const lignes = lignesEquipes([{ nom: "team-z", effectifs: [12, 3, 25], statistiques: { lm: 10, lp: 30, cm: 4, cp: 9 } }]);
  assert.deepEqual(lignes.map((l) => [l.period, l.quarter_start, l.throughput]), [
    ["quarter", DEBUTS[0], 12],
    ["quarter", DEBUTS[1], 3],
    ["quarter", DEBUTS[2], 25],
    ["pooled_year", null, 40],
  ]);
  const [t1, t2, t3, annee] = (reponseCompleteDesEquipes([{ nom: "team-z", effectifs: [12, 3, 25], statistiques: { lm: 10, lp: 30, cm: 4, cp: 9 } }]).teams[0]).points;
  // 12 items: above the floor and above the reliability size of the median (10), so the median is a value
  assert.deepEqual(t1.lead, { state: "value", value: 10 });
  assert.deepEqual(t1.items, { state: "value", value: 12 });
  assert.deepEqual(t2.items, { state: "masked", threshold: 5 });
  assert.deepEqual(t3.items, { state: "value", value: 25 });
  // the series rule of the contract: a masked quarter masks the pooled year
  assert.deepEqual(annee.items, { state: "masked", threshold: 5 });
});

test("the data date of the served answer is the one given, and the default one otherwise", () => {
  assert.equal(reponseComplete().dataDate, "2026-10-05");
  assert.equal(reponseComplete(undefined, "2026-10-27").dataDate, "2026-10-27");
  assert.equal(reponseCompleteDesEquipes([specComplete("team-a", { lm: 1, lp: 2, cm: 1, cp: 2 })], false, "2026-10-27").dataDate, "2026-10-27");
  assert.equal(reponseDesEquipes([specComplete("team-a", { lm: 1, lp: 2, cm: 1, cp: 2 })], MODE_REEL, "2026-10-27").dataDate, "2026-10-27");
});

test("the setting of the team names: off, the series carry only the identifier in the order of the identifiers; on, the name and the alphabetical order", () => {
  const stats = { lm: 29, lp: 60, cm: 7, cp: 15 };
  const specs = ["Équipe Zeta", "Équipe Alpha", "Équipe Mille", "Équipe Nord", "Équipe Sud", "Équipe Omega"].map((nom) => specComplete(nom, stats));
  const sans = reponseCompleteDesEquipes(specs, false);
  const ids = sans.teams.map((t) => t.teamId);
  assert.deepEqual(ids, [...ids].sort());
  assert.ok(sans.teams.every((t) => !("team" in t)));
  assert.ok(!JSON.stringify(sans).includes("Équipe"), "no name in the answer");
  const avec = reponseCompleteDesEquipes(specs, true);
  assert.deepEqual(avec.teams.map((t) => t.team), ["Équipe Alpha", "Équipe Mille", "Équipe Nord", "Équipe Omega", "Équipe Sud", "Équipe Zeta"]);
  // the choice of these six invented names: the order of the identifiers is not the alphabetical order of the names, so one test tells them apart
  assert.notDeepEqual(sans.teams.map((t) => t.teamId), avec.teams.map((t) => t.teamId));
  assert.deepEqual(avec.teams.map((t) => t.teamId), avec.teams.map((t) => identifiantEquipe(String(t.team))));
});

test("real data with the names on: the reduced form keeps the name and the medians, and no count", () => {
  const reduite = reponseDesEquipes([specComplete("team-a", { lm: 41, lp: 80, cm: 9, cp: 20 })], MODE_REEL_NOMS);
  assert.equal(reduite.dataset, "real");
  assert.equal(reduite.teams[0].team, "team-a");
  assert.deepEqual(reduite.teams[0].points[0].lead, { state: "value", value: 41 });
  assert.doesNotMatch(JSON.stringify(reduite), /"items"/);
  assert.equal(reponseDesEquipes([specComplete("team-a", { lm: 1, lp: 2, cm: 1, cp: 2 })], MODE_SYNTHETIQUE_NOMS).teams[0].team, "team-a");
});

test("a view served as the route does: names on, the rows keep `team` and carry `kind`; names off, `team` is dropped; a count under the floor is masked", () => {
  const avec = reponseVueServie();
  assert.equal(avec.view, "v_team_status");
  assert.equal(avec.threshold, 5);
  assert.equal(Value.Check(SchemaReponseVue, avec), true);
  assert.deepEqual(avec.rows.map((r) => [r.team, r.kind, r.tickets]), [
    ["team-a", "team", { state: "value", value: 14 }],
    ["team-a", "team", { state: "masked", threshold: 5 }],
    ["team-b", "team", { state: "value", value: 5 }],
  ]);
  const sans = reponseVueServie("v_team_status", undefined, { afficherNoms: false });
  assert.equal(Value.Check(SchemaReponseVue, sans), true);
  assert.ok(!sans.columns.includes("team"));
  assert.ok(sans.rows.every((r) => !("team" in r) && r.kind === "team"));
  assert.ok(!JSON.stringify(sans).includes("team-"), "no name in the rows");
});

// ---- the body of a sheet with options (task 19.9, lot 0 bis): the sentinels of the sheet tests go through the contract to the body ----

const SENTINELLE = 7919; // the count of the items of a quarter in the sheet tests
const FILE_SENTINELLE = 6007; // the count of the ready queue

test("entreeCorps without options is the default rows: the options only replace what they name", () => {
  for (const chart of ["lead_cycle_h5", "lead_cycle_h1"] as const) {
    assert.deepEqual(entreeCorps(chart, {}), entreeCorps(chart), chart);
    assert.deepEqual(entreeCorps(chart).vues.leadCycle, reponseVueLeadCycle(), chart);
  }
  const vues = entreeCorps("lead_cycle_h5").vues;
  assert.deepEqual(vues.fileEnAttente.rows.map((l) => l.ready), [{ state: "value", value: 12 }]);
  assert.deepEqual(vues.bloque.rows.map((l) => [l.blocked_n, l.blocked, l.share_percent]), [[{ state: "value", value: 40 }, { state: "value", value: 8 }, { state: "value", value: 20 }]]);
  assert.deepEqual(corpsReel("lead_cycle_h5", {}), corpsReel("lead_cycle_h5"));
});

test("the counts per quarter of the sheet's team: the rows of the view hold them, the pooled year is their sum, the coverage of the body is the judged quarter's", () => {
  const entree = entreeCorps("lead_cycle_h5", { effectifs: [SENTINELLE, SENTINELLE, SENTINELLE] });
  const equipeA = entree.vues.leadCycle.rows.filter((l) => l.team === "team-a");
  assert.deepEqual(equipeA.map((l) => l.items_ct), [SENTINELLE, SENTINELLE, SENTINELLE, SENTINELLE * 3].map((value) => ({ state: "value", value })));
  // the two other teams keep their default counts (team-b: the quarter under the floor stays masked)
  assert.deepEqual(entree.vues.leadCycle.rows.filter((l) => l.team === "team-b")[0].items_ct, { state: "masked", threshold: 5 });
  const corps = corpsDepuisVues(entree);
  assert.deepEqual(corps.method.coverage, { state: "value", value: SENTINELLE });
  assert.deepEqual(corpsReel("lead_cycle_h1", { effectifs: [SENTINELLE, SENTINELLE, SENTINELLE] }).method.coverage, { state: "value", value: SENTINELLE * 3 });
});

test("the throughput of the judged quarter: only that row changes, and the position of that quarter in the body follows it", () => {
  const sans = entreeCorps("lead_cycle_h5", { effectifs: [SENTINELLE, SENTINELLE, SENTINELLE] });
  const avec = entreeCorps("lead_cycle_h5", { effectifs: [SENTINELLE, SENTINELLE, SENTINELLE], debitJuge: 1000 });
  const debits = (e: typeof sans) => e.vues.leadCycle.rows.filter((l) => l.team === "team-a").map((l) => [(l.throughput as { value: number }).value, (l.items_ct as { value: number }).value]);
  assert.deepEqual(debits(sans), [[SENTINELLE, SENTINELLE], [SENTINELLE, SENTINELLE], [SENTINELLE, SENTINELLE], [SENTINELLE * 3, SENTINELLE * 3]]);
  assert.deepEqual(debits(avec), [[SENTINELLE, SENTINELLE], [SENTINELLE, SENTINELLE], [1000, SENTINELLE], [SENTINELLE * 3, SENTINELLE * 3]]);
  const positions = (corps: ReturnType<typeof corpsReel>) => corps.throughputPositions?.map((p) => p.position);
  assert.deepEqual(positions(corpsDepuisVues(sans)), Array(3).fill("throughput_within_band"));
  assert.deepEqual(positions(corpsDepuisVues(avec)), ["throughput_within_band", "throughput_within_band", "throughput_under_low_floor"]);
});

test("the ready queue and the blocked share of the judged quarter reach the explanations of the body, and the sentinels with them", () => {
  const corps = corpsReel("lead_cycle_h5", {
    effectifs: [SENTINELLE, SENTINELLE, SENTINELLE],
    filePrete: FILE_SENTINELLE,
    blocage: { effectif: SENTINELLE, bloques: FILE_SENTINELLE, partPourcent: 30 },
  });
  const explication = (nom: string) => corps.explanations.find((e) => e.name === nom);
  assert.deepEqual(explication("capacity")?.measure, { state: "value", value: FILE_SENTINELLE });
  assert.deepEqual(explication("dependencies")?.measure, { state: "value", value: 30 });
  assert.match(JSON.stringify(corps), new RegExp(`${SENTINELLE}`));
  // the defaults answer 12 and 20 (40 items, 8 blocked)
  assert.deepEqual(corpsReel("lead_cycle_h5").explanations.find((e) => e.name === "capacity")?.measure, { state: "value", value: 12 });
  assert.deepEqual(corpsReel("lead_cycle_h5").explanations.find((e) => e.name === "dependencies")?.measure, { state: "value", value: 20 });
  // a blocked count under the floor is masked by the contract, not kept
  const masque = corpsReel("lead_cycle_h5", { blocage: { effectif: 3, bloques: 2, partPourcent: 66 } });
  assert.deepEqual(masque.explanations.find((e) => e.name === "dependencies")?.measure, { state: "masked", threshold: 5 });
});

test("a panel served as the route does: complete on the synthetic dataset, reduced to its header and its code on real data", async () => {
  const complet = (await panneauServi("stories-inout")) as PanneauStoriesInout;
  assert.equal(complet.panel, "stories-inout");
  assert.equal(complet.scope, "product");
  assert.equal(complet.dataset, "synthetic");
  assert.deepEqual(complet.points.map((p) => p.quarter), ["2026-Q1", "2026-Q2", "2026-Q3"]);
  // the product row of 2026-Q1 is masked with team-b's quarter (3 items created), its done count is the sum of three teams (84)
  assert.deepEqual(complet.points[0].created, { state: "masked", threshold: 5 });
  assert.deepEqual(complet.points[0].done, { state: "value", value: 84 });
  assert.deepEqual(complet.points[1].created, { state: "value", value: 90 });
  const reduit = (await panneauServi("stories-inout", MODE_REEL)) as PanneauReduit;
  assert.equal(reduit.dataset, "real");
  assert.deepEqual(reduit.limits, ["reduced_form"]);
  assert.equal(reduit.scope, "product");
  assert.ok(!("points" in reduit) && !("total" in reduit));
  assert.doesNotMatch(JSON.stringify(reduit), /"created"|"done"/);
});
