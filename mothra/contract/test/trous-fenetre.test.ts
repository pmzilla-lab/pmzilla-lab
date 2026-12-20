// Change mothra-curve-gaps, slice 2, task 3.1 (rows C1 to C4 of "Tests"; design D1, D2): the completion of the window of a team series, the schema of the gap
// point and its reduced form. Written before the code by the tester, without reading the code. Invented team and figures, no real data.
// Hypotheses of the tester, to confirm and never to weaken (the design names the function and the schema, not the rest):
//   - `completerFenetre(reponse, dataDate)` and `SchemaPointSansDonnees` are exported by the index of the contract package;
//   - the function takes and gives a dashboard answer (ReponseLeadCycle) and leaves its argument untouched;
//   - a gap point is `{ quarter, state: "no_data" }` and nothing else; a point of a quarter outside the window stays in the series as it is.
import assert from "node:assert/strict";
import { test } from "node:test";
import Value from "typebox/value";

import { identifiantEquipe } from "../src/equipe.ts";
import { SchemaPointSansDonnees, SchemaReponseLeadCycle, SchemaReponseLeadCycleReduite, completerFenetre, servirTableau, tableauLeadCycle } from "../src/index.ts";
import type { ReponseLeadCycle } from "../src/index.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";

const v = (x: number) => ({ state: "value" as const, value: x });
const DATE = "2027-05-10"; // the window of this date: the quarters starting 2026-07-01, 2026-10-01 and 2027-01-01
const FENETRE = ["2026-Q3", "2026-Q4", "2027-Q1"];
const CONFIG = { medianMinItems: 10, p85MinItems: 20 };

function ligne(equipe: string, debut: string | null, effectif = 40): LigneReponse {
  return {
    team: equipe,
    period: debut === null ? "pooled_year" : "quarter",
    quarter_start: debut,
    throughput: v(effectif),
    items_lt: v(effectif),
    items_ct: v(effectif),
    items_old: v(3),
    items_without_commitment: v(3),
    lead_median_days: v(40),
    lead_p85_days: v(80),
    cycle_median_days: v(10),
    cycle_p85_days: v(20),
    lead_median_days_excl_old: v(40),
    lead_p85_days_excl_old: v(80),
    cycle_median_days_excl_old: v(10),
    cycle_p85_days_excl_old: v(20),
  };
}

function reponse(rows: LigneReponse[]): ReponseVue {
  return { view: "v_team_lead_time_throughput", threshold: 5, columns: [], rows, sources: ["flow"] };
}

// The dashboard of the contract on a view double: the debuts of "team-a", and optionally the debuts of "team-b".
function tableau(debuts: Array<string | null>, autres: Array<string | null> = []): ReponseLeadCycle {
  const rows = [...debuts.map((d) => ligne("team-a", d)), ...autres.map((d) => ligne("team-b", d))];
  return tableauLeadCycle(reponse(rows), CONFIG, DATE, identifiantEquipe);
}

const quartiers = (r: ReponseLeadCycle, rang = 0): string[] => r.teams[rang].points.map((p) => p.quarter);
const copie = <T>(x: T): T => JSON.parse(JSON.stringify(x)) as T;

function cles(x: unknown, sortie = new Set<string>()): Set<string> {
  if (Array.isArray(x)) x.forEach((e) => cles(e, sortie));
  else if (x !== null && typeof x === "object") {
    for (const [k, e] of Object.entries(x)) {
      sortie.add(k);
      cles(e, sortie);
    }
  }
  return sortie;
}

// ---- C1: the middle quarter without a row ------------------------------------------------------------------------------------

test("C1 a middle quarter without a row becomes the gap point, in window order, the pooled year last", () => {
  const base = tableau(["2026-07-01", "2027-01-01", null]);
  assert.deepEqual(quartiers(base), ["2026-Q3", "2027-Q1", "pooled_year"], "the view alone gives three points: the quarter vanishes");
  const complete = completerFenetre(base, DATE);
  assert.deepEqual(quartiers(complete), [...FENETRE, "pooled_year"]);
  const points = complete.teams[0].points;
  assert.deepEqual(points[1], { quarter: "2026-Q4", state: "no_data" });
  assert.deepEqual(Object.keys(points[1]).sort(), ["quarter", "state"], "no median, no count, no bound on a gap point");
  assert.deepEqual(points[0], base.teams[0].points[0], "a quarter the view gave is unchanged");
  assert.deepEqual(points[2], base.teams[0].points[1]);
  assert.deepEqual(points[3], base.teams[0].points[2]);
});

test("C1 two quarters missing give two gap points, oldest first; the other fields of the answer are the same", () => {
  const base = tableau(["2027-01-01", null]);
  const complete = completerFenetre(base, DATE);
  assert.deepEqual(quartiers(complete), [...FENETRE, "pooled_year"]);
  assert.deepEqual(complete.teams[0].points.slice(0, 2), [
    { quarter: "2026-Q3", state: "no_data" },
    { quarter: "2026-Q4", state: "no_data" },
  ]);
  assert.equal(complete.threshold, base.threshold);
  assert.equal(complete.dataDate, base.dataDate);
  assert.deepEqual(complete.product, []);
  assert.equal(complete.teams[0].teamId, base.teams[0].teamId);
  assert.equal(complete.teams[0].team, base.teams[0].team);
});

test("C1 every team series is completed on its own: a team that has all its quarters keeps its points", () => {
  const base = tableau(["2026-07-01", "2027-01-01", null], ["2026-07-01", "2026-10-01", "2027-01-01", null]);
  const complete = completerFenetre(base, DATE);
  assert.deepEqual(quartiers(complete, 0), [...FENETRE, "pooled_year"]);
  assert.deepEqual(quartiers(complete, 1), [...FENETRE, "pooled_year"]);
  assert.deepEqual(complete.teams[1].points, base.teams[1].points);
});

test("C1 the argument is left untouched, and completing again gives the same answer", () => {
  const base = tableau(["2026-07-01", "2027-01-01", null]);
  const avant = copie(base);
  const complete = completerFenetre(base, DATE);
  assert.deepEqual(base, avant);
  assert.deepEqual(completerFenetre(complete, DATE), complete);
});

// ---- C2: complete series, no pooled year ---------------------------------------------------------------------------------------

test("C2 a complete series is the one tableauLeadCycle gives, with no gap point", () => {
  const base = tableau(["2026-07-01", "2026-10-01", "2027-01-01", null]);
  const complete = completerFenetre(base, DATE);
  assert.deepEqual(complete, base);
  assert.ok(!JSON.stringify(complete).includes("no_data"));
});

test("C2 no pooled-year point is created when the view gave none", () => {
  const base = tableau(["2026-07-01", "2027-01-01"]);
  const complete = completerFenetre(base, DATE);
  assert.deepEqual(quartiers(complete), FENETRE);
  assert.deepEqual(complete.teams[0].points[1], { quarter: "2026-Q4", state: "no_data" });
  assert.ok(!quartiers(complete).includes("pooled_year"));
});

test("C2 a point of a quarter outside the window is left as it is, and no gap point is made for it", () => {
  const base = tableau(["2026-04-01", "2026-07-01", "2027-01-01", null]);
  const complete = completerFenetre(base, DATE);
  const horsFenetre = complete.teams[0].points.find((p) => p.quarter === "2026-Q2");
  assert.deepEqual(horsFenetre, base.teams[0].points[0]);
  assert.equal(complete.teams[0].points.filter((p) => "state" in p && p.state === "no_data").length, 1, "one gap: the quarter of the window that lacked");
});

// ---- C3: the schemas -------------------------------------------------------------------------------------------------------------

function avecPoint(point: unknown): unknown {
  const r = copie(completerFenetre(tableau(["2026-07-01", "2027-01-01", null]), DATE));
  (r.teams[0].points as unknown[])[1] = point;
  return r;
}

test("C3 the completed answer and its gap point are valid, in the complete and in the reduced schema", () => {
  const complete = completerFenetre(tableau(["2026-07-01", "2027-01-01", null]), DATE);
  assert.equal(Value.Check(SchemaReponseLeadCycle, complete), true);
  assert.equal(Value.Check(SchemaPointSansDonnees, { quarter: "2026-Q4", state: "no_data" }), true);
  const reduite = servirTableau(complete, { jeu: "real", comptesAutorises: false });
  assert.equal(Value.Check(SchemaReponseLeadCycleReduite, reduite), true);
});

test("C3 a gap point that holds a count, a measure or a value is refused, in both schemas", () => {
  const mauvais = [
    { quarter: "2026-Q4", state: "no_data", items: { state: "value", value: 0 } },
    { quarter: "2026-Q4", state: "no_data", lead: { state: "value", value: 0 }, cycle: { state: "value", value: 0 } },
    { quarter: "2026-Q4", state: "no_data", value: 0 },
    { quarter: "2026-Q4", state: "no_data", threshold: 5 },
  ];
  for (const point of mauvais) {
    const r = avecPoint(point);
    assert.equal(Value.Check(SchemaReponseLeadCycle, r), false, JSON.stringify(point));
    assert.equal(Value.Check(SchemaReponseLeadCycleReduite, r), false, JSON.stringify(point));
    assert.equal(Value.Check(SchemaPointSansDonnees, point), false, JSON.stringify(point));
  }
});

test("C3 a point state outside the closed list is refused, in both schemas", () => {
  for (const etat of ["team_absent", "zero", "unknown", "masked", "insufficient_sample"]) {
    const point = { quarter: "2026-Q4", state: etat };
    const r = avecPoint(point);
    assert.equal(Value.Check(SchemaReponseLeadCycle, r), false, etat);
    assert.equal(Value.Check(SchemaReponseLeadCycleReduite, r), false, etat);
    assert.equal(Value.Check(SchemaPointSansDonnees, point), false, etat);
  }
});

// ---- C4: the reduced answer ------------------------------------------------------------------------------------------------------

test("C4 the answer reduced for real data keeps the gap point unchanged, and no point holds items", () => {
  const complete = completerFenetre(tableau(["2026-07-01", "2027-01-01", null]), DATE);
  assert.ok(cles(complete).has("items"), "the complete answer holds counts: the test sees what it removes");
  const reduite = servirTableau(complete, { jeu: "real", comptesAutorises: false });
  assert.ok(!cles(reduite).has("items"));
  assert.deepEqual(reduite.teams[0].points.map((p) => p.quarter), [...FENETRE, "pooled_year"]);
  assert.deepEqual(reduite.teams[0].points[1], { quarter: "2026-Q4", state: "no_data" });
});

test("C4 the answer served complete on the synthetic dataset keeps the gap point as well", () => {
  const complete = completerFenetre(tableau(["2026-07-01", "2027-01-01", null]), DATE);
  const servie = servirTableau(complete, { jeu: "synthetic", comptesAutorises: false });
  assert.deepEqual(servie.teams[0].points[1], { quarter: "2026-Q4", state: "no_data" });
});
