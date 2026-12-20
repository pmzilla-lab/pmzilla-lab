// The convictions Jira of Mothra (#695), slice 0, task 4.1: the verdict and the body of conviction 2 (the governance wait, one sum per epic) from
// synthetic rows of the view v_epic_governance_wait written by hand in the form the masking gives (every count, statistic and share is a cell).
// Invented figures, no status name, no team. Starting values of the synthetic runs from ./depart.ts. Design D5, D6, D7, D7b, D9, D10, D11.
import assert from "node:assert/strict";
import { test } from "node:test";

import { corpsGouvernance, verdictGouvernance } from "../src/corps-gouvernance.ts";
import type { EntreeGouvernance, EntreeVerdictGouvernance } from "../src/corps-gouvernance.ts";
import { GraphiqueInconnu, PorteeNonServie, SeuilsNonFixes, corpsDepuisVues, verifierCreation } from "../src/corps-fiche.ts";
import type { EntreeHistorique } from "../src/corps-fiche.ts";
import { CODES_LIMITES, CODES_SEUILS, GRAPHIQUES_DE_FICHE, METHODES, codesRequis, estGraphiqueDeFiche } from "../src/listes-fiche.ts";
import { reduceToStatistics, servirCorps } from "../src/reduction.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";
import { DEPART_C2, DEPART_ECHANTILLON } from "./depart.ts";

const M = { state: "masked" as const, threshold: 5 };
type Entier = number | "m";
const c = (x: Entier) => (x === "m" ? M : { state: "value" as const, value: x });

const DATE = "2026-10-05"; // the window of the three closed quarters: 2026-Q1 to 2026-Q3
const KIND = "epic_governance_wait";

interface Opts {
  n?: Entier; // epics_n
  skipped?: Entier;
  trunc?: Entier;
  md?: Entier; // median_days
  pd?: Entier;
  ms?: Entier; // median_share_pct
  ps?: Entier;
}

// The default row is a refuting one on the days and the shares: medians at 12 days and 20 %, under the thresholds (30 days, 40 %).
function ligne(periode: string, o: Opts = {}): LigneReponse {
  return {
    period: periode,
    epics_n: c(o.n ?? 25),
    skipped_governance_n: c(o.skipped ?? 5),
    truncated_history_n: c(o.trunc ?? 10),
    median_days: c(o.md ?? 12),
    p85_days: c(o.pd ?? 20),
    median_share_pct: c(o.ms ?? 20),
    p85_share_pct: c(o.ps ?? 30),
  };
}

function vue(annee: Opts | null, trimestres: Array<[string, Opts]> = []): ReponseVue {
  const rows = trimestres.map(([periode, o]) => ligne(periode, o));
  if (annee !== null) rows.push(ligne("pooled_year", annee));
  return { view: "v_epic_governance_wait", threshold: 5, columns: [], rows, sources: ["flow"] };
}

const CONFIRME_JOURS: Opts = { md: 45, pd: 80 };
const CONFIRME_PARTS: Opts = { ms: 55, ps: 70 };

function historique(sans: string[] = []): EntreeHistorique[] {
  const base: Array<[string, number]> = [
    ["c2_governance_days_max", DEPART_C2.daysMax],
    ["c2_governance_share_max", DEPART_C2.shareMax],
    ["sample_median_min_items", DEPART_ECHANTILLON.medianMinItems],
    ["sample_p85_min_items", DEPART_ECHANTILLON.p85MinItems],
  ];
  return base.filter(([code]) => !sans.includes(code)).map(([code, value]) => ({ code, value, setOn: "2026-10-27" }));
}

function entree(annee: Opts | null, sur: Partial<EntreeGouvernance> = {}): EntreeGouvernance {
  return {
    chart: KIND,
    scope: "product",
    dataDate: DATE,
    premiereLecture: "2026-10-30",
    historique: historique(),
    vue: vue(annee),
    mappingValidatedOn: "2025-03-10",
    empreinte: "e".repeat(64),
    ...sur,
  };
}

const corps = (annee: Opts | null, sur: Partial<EntreeGouvernance> = {}) => corpsGouvernance(entree(annee, sur));

// ---- the pure verdict --------------------------------------------------------------------------------------------------------------------
const v = (x: number | "m" | null) => (x === null ? null : x === "m" ? M : { state: "value" as const, value: x });

function verdict(o: Partial<{ n: number | "m" | null; md: number | "m"; pd: number | "m"; ms: number | "m"; ps: number | "m"; changed: boolean; sansDate: boolean; etats: Array<[string, string]> }> = {}) {
  const etats = o.etats ?? [
    ["external_wait", "not_measurable"],
    ["parking_status", "not_measurable"],
    ["downstream_capacity", "not_measurable"],
  ];
  const entreeVerdict = {
    epics: v(o.n === undefined ? 40 : o.n),
    medianDays: v(o.md ?? 12),
    p85Days: v(o.pd ?? 20),
    medianShare: v(o.ms ?? 20),
    p85Share: v(o.ps ?? 30),
    daysMax: DEPART_C2.daysMax,
    shareMax: DEPART_C2.shareMax,
    medianMinItems: DEPART_ECHANTILLON.medianMinItems,
    p85MinItems: DEPART_ECHANTILLON.p85MinItems,
    mappingChangedInWindow: o.changed ?? false,
    mappingNotValidated: o.sansDate ?? false,
    explanations: etats.map(([name, state]) => ({ name, state, ...(state === "not_measurable" ? { reason: "no_measure_available" } : {}) })),
  } as EntreeVerdictGouvernance;
  return verdictGouvernance(entreeVerdict);
}

const RUED = [
  ["external_wait", "ruled_out"],
  ["parking_status", "ruled_out"],
  ["downstream_capacity", "ruled_out"],
] as Array<[string, string]>;

test("confirming data on days with the three explanations not measurable give not settled, with the three codes as reasons", () => {
  const r = verdict({ md: 45, pd: 80 });
  assert.equal(r.verdict, "not_settled");
  assert.deepEqual(r.reasons.map((x) => x.explanation).sort(), ["downstream_capacity", "external_wait", "parking_status"]);
  assert.ok(r.reasons.every((x) => x.state === "not_measurable" && x.reason === "no_measure_available"));
});

test("confirming data on shares with the three explanations not measurable give not settled, with the three codes as reasons", () => {
  const r = verdict({ ms: 55, ps: 70 });
  assert.equal(r.verdict, "not_settled");
  assert.equal(r.reasons.length, 3);
});

test("confirming data with the three explanations ruled out give confirmed, with no reason", () => {
  for (const donnees of [{ md: 45, pd: 80 }, { ms: 55, ps: 70 }]) {
    const r = verdict({ ...donnees, etats: RUED });
    assert.equal(r.verdict, "confirmed");
    assert.deepEqual(r.reasons, []);
  }
});

test("one explanation not ruled out forbids confirmed and is given as the reason", () => {
  const r = verdict({
    md: 45,
    pd: 80,
    etats: [
      ["external_wait", "ruled_out"],
      ["parking_status", "not_ruled_out"],
      ["downstream_capacity", "ruled_out"],
    ],
  });
  assert.equal(r.verdict, "not_settled");
  assert.deepEqual(r.reasons.map((x) => [x.explanation, x.state, x.reason]), [["parking_status", "not_ruled_out", "parking_status"]]);
});

test("refuting data give refuted whatever the states of the explanations", () => {
  assert.equal(verdict().verdict, "refuted");
  assert.equal(verdict({ etats: RUED }).verdict, "refuted");
  assert.equal(
    verdict({
      etats: [
        ["external_wait", "not_ruled_out"],
        ["parking_status", "not_measurable"],
        ["downstream_capacity", "ruled_out"],
      ],
    }).verdict,
    "refuted",
  );
});

test("a median at its threshold is not above it: refuted needs both medians at or under, confirmed needs both statistics strictly above", () => {
  assert.equal(verdict({ md: DEPART_C2.daysMax, ms: DEPART_C2.shareMax }).verdict, "refuted");
  assert.equal(verdict({ md: DEPART_C2.daysMax + 5, pd: DEPART_C2.daysMax, etats: RUED }).verdict, "not_settled");
});

test("P85 in disagreement with the median: not settled, whatever the explanations", () => {
  assert.equal(verdict({ md: 45, pd: 25, etats: RUED }).verdict, "not_settled");
  assert.equal(verdict({ ms: 55, ps: 30, etats: RUED }).verdict, "not_settled");
});

test("the median above on days and the P85 above on shares only do not confirm", () => {
  assert.equal(verdict({ md: 45, pd: 25, ms: 20, ps: 70, etats: RUED }).verdict, "not_settled");
});

test("the pooled-year epics_n masked gives masked, whatever the statistics", () => {
  for (const n of ["m", null] as const) {
    const r = verdict({ n, md: 45, pd: 80 });
    assert.equal(r.verdict, "masked");
    assert.deepEqual(r.reasons, []);
  }
});

test("a median masked gives masked; a P85 masked caps the confirmation at not settled", () => {
  assert.equal(verdict({ md: "m" }).verdict, "masked");
  assert.equal(verdict({ ms: "m" }).verdict, "masked");
  const r = verdict({ md: 45, pd: "m", etats: RUED });
  assert.equal(r.verdict, "not_settled");
  assert.deepEqual(r.h1Reasons, ["p85_masked"]);
});

test("under the reliability size of the median: insufficient sample; under that of the P85: capped at not settled, the refutation kept", () => {
  const faible = verdict({ n: DEPART_ECHANTILLON.medianMinItems - 1, md: 45, pd: 80, etats: RUED });
  assert.equal(faible.verdict, "insufficient_sample");
  assert.deepEqual(faible.h1Reasons, ["median_insufficient_sample"]);
  const plafond = verdict({ n: DEPART_ECHANTILLON.p85MinItems - 1, md: 45, pd: 80, etats: RUED });
  assert.equal(plafond.verdict, "not_settled");
  assert.deepEqual(plafond.h1Reasons, ["p85_insufficient_sample"]);
  assert.equal(verdict({ n: DEPART_ECHANTILLON.p85MinItems - 1 }).verdict, "refuted");
  assert.equal(verdict({ n: DEPART_ECHANTILLON.p85MinItems }).verdict, "refuted");
});

test("a mapping validated inside the window gives not comparable with its reason, after the masked and the insufficient cases", () => {
  const r = verdict({ changed: true, md: 45, pd: 80, etats: RUED });
  assert.equal(r.verdict, "not_comparable");
  assert.deepEqual(r.governanceReasons, ["mapping_changed_in_window"]);
  assert.equal(verdict({ changed: true, n: "m" }).verdict, "masked");
  assert.equal(verdict({ changed: true, n: DEPART_ECHANTILLON.medianMinItems - 1 }).verdict, "insufficient_sample");
});

// R-20261125-02 B1 (a): no validation date is a state without a verdict, tested before every other case (before the masked one: no date is not too few epics).
test("no validation date gives not measurable with the reason mapping_not_validated, before every other case", () => {
  for (const o of [{}, { n: "m" as const }, { n: null }, { n: DEPART_ECHANTILLON.medianMinItems - 1 }, { md: "m" as const }, { changed: true }, { md: 45, pd: 80, etats: RUED }]) {
    const r = verdict({ ...o, sansDate: true });
    assert.equal(r.verdict, "not_measurable", JSON.stringify(o));
    assert.deepEqual(r.governanceReasons, ["mapping_not_validated"], JSON.stringify(o));
    assert.deepEqual(r.h1Reasons, [], JSON.stringify(o));
    assert.deepEqual(r.reasons, [], JSON.stringify(o));
  }
});

test("the three explanations are required, each once", () => {
  assert.throws(() => verdict({ etats: RUED.slice(0, 2) }), /explications/);
  assert.throws(() => verdict({ etats: [RUED[0], RUED[0], RUED[1]] }), /explications/);
  assert.throws(() => verdict({ etats: [["unplanned_work", "ruled_out"], RUED[1], RUED[2]] }), /explications/);
});

// ---- the body ----------------------------------------------------------------------------------------------------------------------------
test("the body builds the three explanations not measurable with the reason no_measure_available, whatever the data", () => {
  for (const annee of [CONFIRME_JOURS, CONFIRME_PARTS, {}, { n: "m" as const }]) {
    const b = corps(annee);
    assert.deepEqual(b.explanations.map((e) => e.name), ["external_wait", "parking_status", "downstream_capacity"]);
    assert.ok(b.explanations.every((e) => e.state === "not_measurable" && e.reason === "no_measure_available" && !("measure" in e)));
  }
});

test("never confirmed in this change: confirming data give not settled with the three codes as reasons, in the body", () => {
  for (const annee of [CONFIRME_JOURS, CONFIRME_PARTS]) {
    const b = corps(annee);
    assert.equal(b.verdict, "not_settled");
    assert.deepEqual(b.verdictReasons.map((r) => r.explanation), ["external_wait", "parking_status", "downstream_capacity"]);
  }
  assert.equal(corps({}).verdict, "refuted");
});

test("the limits of the sheet: the sum only, the entry date, the thresholds set after the real values, the truncated histories", () => {
  const b = corps({});
  for (const limite of ["governance_sum_only", "entry_date_not_decision_date", "thresholds_set_after_reading_real_values", "truncated_history_left_out"]) {
    assert.ok(b.method.limits.includes(limite), limite);
    assert.ok((CODES_LIMITES as readonly string[]).includes(limite), `liste fermée : ${limite}`);
  }
  assert.ok(!b.method.limits.includes("reduced_form"));
});

test("the entry date is a limit only: it never changes or caps the verdict", () => {
  for (const [annee, attendu] of [[{}, "refuted"], [CONFIRME_JOURS, "not_settled"]] as const) {
    const b = corps(annee);
    assert.ok(b.method.limits.includes("entry_date_not_decision_date"));
    assert.equal(b.verdict, attendu);
    assert.ok(b.explanations.every((e) => e.name !== ("entry_date_not_decision_date" as string)));
  }
});

test("a threshold missing from the history gives THRESHOLDS_NOT_SET naming the code, and no body", () => {
  for (const code of ["c2_governance_days_max", "c2_governance_share_max"]) {
    assert.throws(
      () => corps({}, { historique: historique([code]) }),
      (e: unknown) => e instanceof SeuilsNonFixes && e.codes.includes(code),
    );
  }
  assert.throws(() => corps({}, { historique: [] }), SeuilsNonFixes);
});

test("a threshold set after the first reading is flagged on the sheet, as for every sheet", () => {
  const tard: EntreeHistorique[] = [...historique(), { code: "c2_governance_days_max", value: 35, setOn: "2026-11-02" }];
  const b = corps({}, { historique: tard, premiereLecture: "2026-10-30" });
  const seuil = b.method.thresholds.find((s) => s.code === "c2_governance_days_max");
  assert.equal(seuil?.value, 35);
  assert.deepEqual(seuil?.modifiedAfterReading, { formerValue: DEPART_C2.daysMax, formerDate: "2026-10-27" });
  assert.equal(b.method.thresholds.find((s) => s.code === "c2_governance_share_max")?.modifiedAfterReading, undefined);
});

test("the skipped and the truncated counts are context: changing them never changes the verdict", () => {
  for (const base of [{}, CONFIRME_JOURS, { n: "m" as const }]) {
    const reference = corps(base).verdict;
    for (const [skipped, trunc] of [[5, 5], [60, 7], ["m", "m"], [999, 5]] as Array<[Entier, Entier]>) {
      assert.equal(corps({ ...base, skipped, trunc }).verdict, reference, `${JSON.stringify(base)} ${String(skipped)} ${String(trunc)}`);
    }
  }
});

test("the share of the truncated histories is computed from visible cells: 10 of 40 committed epics give 25 percent", () => {
  const b = corps({ n: 25, skipped: 5, trunc: 10 });
  assert.deepEqual(b.governance?.truncatedShare, { state: "value", value: 25 });
  assert.ok(b.method.limits.includes("truncated_history_left_out"));
});

test("the share is a masked cell with its reason when a count it needs is masked, never a value, the limit still shown", () => {
  for (const o of [{ trunc: "m" }, { n: "m" }, { skipped: "m" }] as Opts[]) {
    const b = corps(o);
    assert.deepEqual(b.governance?.truncatedShare, { state: "masked", threshold: 5, reason: "masked" }, JSON.stringify(o));
    assert.ok(b.method.limits.includes("truncated_history_left_out"));
  }
  // No pooled-year row at all: the share is masked too, at the threshold of the view.
  const sans = corps(null);
  assert.deepEqual(sans.governance?.truncatedShare, { state: "masked", threshold: 5, reason: "masked" });
  assert.equal(sans.verdict, "masked");
});

test("the statistics of the pooled year carry their states: masked, insufficient sample, value", () => {
  const b = corps({ n: 12, md: 45, pd: 80 });
  const annee = b.governance?.pooledYear;
  assert.deepEqual(annee?.medianDays, { state: "value", value: 45 });
  assert.deepEqual(annee?.p85Days, { state: "insufficient_sample" });
  assert.deepEqual(corps({ n: "m", md: "m", pd: "m", ms: "m", ps: "m" }).governance?.pooledYear?.medianDays, { state: "masked", threshold: 5 });
});

test("the masked cells and the insufficient samples are listed by measure code, at the pooled year", () => {
  const b = corps({ n: 12, trunc: "m" });
  assert.ok(b.method.maskedCells.some((m) => m.measure === "truncated_history@pooled_year"));
  assert.ok(b.method.insufficientSamples.includes("governance_p85_days@pooled_year"));
  assert.deepEqual(b.method.coverage, { state: "value", value: 12 });
  assert.deepEqual(corps({ n: "m" }).method.coverage, { state: "masked", threshold: 5 });
});

test("the mapping validated inside the window gives not comparable and the reason on the sheet; outside it, it changes nothing", () => {
  const dedans = corps(CONFIRME_JOURS, { mappingValidatedOn: "2026-02-10" });
  assert.equal(dedans.verdict, "not_comparable");
  assert.deepEqual(dedans.governance?.reasons, ["mapping_changed_in_window"]);
  for (const mappingValidatedOn of ["2025-09-30", "2025-10-01", "2025-12-31", "2026-10-01"]) {
    const b = corps(CONFIRME_JOURS, { mappingValidatedOn });
    assert.equal(b.verdict, "not_settled", String(mappingValidatedOn));
    assert.deepEqual(b.governance?.reasons, []);
  }
  assert.equal(corps({}, { mappingValidatedOn: "2026-01-01" }).verdict, "not_comparable");
  assert.equal(corps({}, { mappingValidatedOn: "2026-09-30" }).verdict, "not_comparable");
});

test("a null validation date gives not measurable and the reason on the sheet, even with an absent or masked row, and the three explanations stay", () => {
  for (const annee of [CONFIRME_JOURS, {}, { n: "m" as const }, null]) {
    const b = corps(annee, { mappingValidatedOn: null });
    assert.equal(b.verdict, "not_measurable", JSON.stringify(annee));
    assert.deepEqual(b.governance?.reasons, ["mapping_not_validated"], JSON.stringify(annee));
    assert.deepEqual(b.h1Reasons, [], JSON.stringify(annee));
    assert.equal(b.explanations.length, 3, JSON.stringify(annee));
  }
});

test("the sheet is product level: the scope, the hypothesis, the method and the period", () => {
  const b = corps({});
  assert.deepEqual(b.method.scope, { level: "product", id: "product" });
  assert.equal(b.method.hypothesis, "h1_first_half");
  assert.ok((METHODES as readonly string[]).includes(b.method.method));
  assert.deepEqual(b.method.period.quarters, [
    { year: 2026, quarter: 1 },
    { year: 2026, quarter: 2 },
    { year: 2026, quarter: 3 },
  ]);
  assert.equal(b.method.authorRole, "agile_lead");
  assert.equal(b.attachmentSignalShown, false);
});

test("a team scope or another kind is refused by the body of conviction 2", () => {
  assert.throws(() => corps({}, { scope: "team.0123456789abcdef" }), PorteeNonServie);
  assert.throws(() => corps({}, { scope: "a team name" }), PorteeNonServie);
  assert.throws(() => corps({}, { chart: "lead_cycle_h1" }), GraphiqueInconnu);
  assert.throws(() => corps({}, { chart: "nope" }), GraphiqueInconnu);
});

test("no status name, no status column, no team and no person anywhere in the body, whatever the view carries", () => {
  const SENTINELLES = ["SENTINELLE_STATUT_A", "SENTINELLE_STATUT_B", "SENTINELLE_EQUIPE"];
  const avecColonnes = vue({});
  avecColonnes.rows = avecColonnes.rows.map((r) => ({ ...r, status_name: SENTINELLES[0], status: SENTINELLES[1], team: SENTINELLES[2], days_status_a: c(77) }));
  const b = corps({}, { vue: avecColonnes });
  const json = JSON.stringify(b);
  for (const s of SENTINELLES) assert.ok(!json.includes(s), s);
  const cles = new Set<string>();
  const parcourir = (x: unknown): void => {
    if (Array.isArray(x)) x.forEach(parcourir);
    else if (x !== null && typeof x === "object") {
      for (const [k, e] of Object.entries(x)) {
        cles.add(k);
        parcourir(e);
      }
    }
  };
  parcourir(b);
  for (const k of cles) assert.doesNotMatch(k, /^(status|statuses|status_name|status_code|team|teams|person|approver)/i, k);
  assert.ok(!/(?<![0-9.])77(?![0-9])/.test(json));
});

test("the kind is in the closed list of the sheet kinds, and its codes are those of the history", () => {
  assert.ok((GRAPHIQUES_DE_FICHE as readonly string[]).includes(KIND));
  assert.ok(estGraphiqueDeFiche(KIND));
  assert.deepEqual([...CODES_SEUILS.c2], ["c2_governance_days_max", "c2_governance_share_max"]);
  assert.deepEqual(codesRequis(KIND), [...CODES_SEUILS.c2, ...CODES_SEUILS.sample]);
});

test("the creation check: product scope only, the thresholds required, the kind of the other body untouched", () => {
  assert.doesNotThrow(() => verifierCreation(KIND, historique(), "product"));
  assert.throws(() => verifierCreation(KIND, historique(), "team.0123456789abcdef"), PorteeNonServie);
  assert.throws(() => verifierCreation(KIND, historique(["c2_governance_share_max"]), "product"), SeuilsNonFixes);
  // The sheets of the lead time dashboard stay team sheets.
  assert.throws(() => verifierCreation("lead_cycle_h1", historique(), "product"), PorteeNonServie);
});

test("the body of the lead time dashboard refuses the kind of conviction 2: it has its own body function", () => {
  assert.throws(
    () =>
      corpsDepuisVues({
        chart: KIND,
        scope: "product",
        dataDate: DATE,
        premiereLecture: null,
        historique: historique(),
        vues: {} as never,
        identifiantEquipe: () => "x",
        empreinte: "f".repeat(64),
      }),
    GraphiqueInconnu,
  );
});

// ---- the reduced form (design D9, D11) ---------------------------------------------------------------------------------------------------
const S1 = 7919;
const S2 = 6007;
const S3 = 9973;
const reelSansCompte = { jeu: "real" as const, comptesAutorises: false };

test("the reduced form removes the counts and the share of the truncated histories, keeps the limit, the verdict and the statistics", () => {
  const plein = corps({ n: S1, skipped: S2, trunc: S3, md: 45, pd: 80 });
  assert.ok(JSON.stringify(plein).includes(String(S1)));
  assert.equal(plein.governance?.truncatedShare?.state, "value");
  const reduit = reduceToStatistics(plein);
  const json = JSON.stringify(reduit);
  for (const s of [S1, S2, S3]) assert.ok(!new RegExp(`(?<![0-9.])${String(s)}(?![0-9])`).test(json), String(s));
  assert.equal(reduit.governance?.truncatedShare, undefined);
  assert.equal(reduit.governance?.pooledYear?.epics, undefined);
  assert.equal(reduit.governance?.pooledYear?.skipped, undefined);
  assert.equal(reduit.governance?.pooledYear?.truncated, undefined);
  assert.equal(reduit.method.coverage, undefined);
  assert.equal(reduit.method.coverageState, "coverage_sufficient");
  assert.ok(reduit.method.limits.includes("truncated_history_left_out"));
  assert.ok(reduit.method.limits.includes("reduced_form"));
  assert.equal(reduit.verdict, plein.verdict);
  assert.deepEqual(reduit.verdictReasons, plein.verdictReasons);
  assert.deepEqual(reduit.explanations.map((e) => [e.name, e.state, e.reason]), plein.explanations.map((e) => [e.name, e.state, e.reason]));
  assert.deepEqual(reduit.governance?.pooledYear?.medianDays, plein.governance?.pooledYear?.medianDays);
  assert.deepEqual(reduit.governance?.pooledYear?.p85Days, plein.governance?.pooledYear?.p85Days);
  assert.deepEqual(reduit.governance?.reasons, plein.governance?.reasons);
});

test("the reduced form keeps a masked share as no share at all: no cell and no reason either", () => {
  const reduit = reduceToStatistics(corps({ trunc: "m" }));
  assert.equal(reduit.governance?.truncatedShare, undefined);
  assert.ok(reduit.method.limits.includes("truncated_history_left_out"));
});

test("the switch of the service: real data without counts allowed is reduced, synthetic data and allowed counts are complete", () => {
  const plein = corps({ n: S1, skipped: S2, trunc: S3 });
  const reduit = servirCorps(plein, reelSansCompte);
  assert.equal(reduit.governance?.truncatedShare, undefined);
  assert.ok(reduit.method.limits.includes("reduced_form"));
  assert.equal(reduit.dataset, "real");
  for (const mode of [{ jeu: "synthetic" as const, comptesAutorises: false }, { jeu: "real" as const, comptesAutorises: true }]) {
    const complet = servirCorps(plein, mode);
    assert.equal(complet.governance?.truncatedShare?.state, "value");
    assert.ok(!complet.method.limits.includes("reduced_form"));
  }
});

test("a full body the reduction is applied twice to is unchanged the second time", () => {
  const une = reduceToStatistics(corps({ n: S1, skipped: S2, trunc: S3 }));
  const deux = reduceToStatistics(une);
  assert.deepEqual(deux, une);
});
