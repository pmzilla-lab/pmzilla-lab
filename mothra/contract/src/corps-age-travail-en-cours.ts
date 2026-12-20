// The verdict and the body of the WIP-age conviction (conviction C, change mothra-conviction-wip-age, slice 0, tasks 6.1 and 6.2; design D3, D5, D6,
// D7, D8, D10, D11, H-1, H-8, H-9; R-20261219-08, R-20261219-13). Pure functions, no I/O, no clock: the server reads the weekly view
// v_wip_flow_weekly through its masked path and the threshold history, and hands them here. The verdict is computed here and nowhere else.
// The rank coefficient is Spearman's rho (H-1). The contract holds no threshold value (H-11): every threshold is an input.
// Reading 2 (the age of the work in progress at month ends) is not built in this slice (H-8): the month-end series of the body is empty, so
// the verdict of a body is `insufficient_data` with `insufficient_sample`, and the five competing explanations are all not measurable.
// No team, no person, no key: the view holds none and the body copies no column it does not name.
// Replaces: nothing. Removal: permanent while the kind `wip_age` is served.
import { GraphiqueInconnu, PorteeNonServie, lireSeuils } from "./corps-fiche.ts";
import type { EntreeHistorique } from "./corps-fiche.ts";
import { porteeDeScope } from "./equipe.ts";
import type { Seuil } from "./fiche.ts";
import { celluleDe, celluleOuMasquee, texteDe } from "./lecture-vue.ts";
import type { CelluleLue } from "./lecture-vue.ts";
import { ANNEE_GROUPEE, CODES_SEUILS } from "./listes-fiche.ts";
import type { ReponseVue } from "./reponse.ts";
import { arrondi } from "./verdict.ts";

export const KIND_AGE_TRAVAIL_EN_COURS = "wip_age";

// The seven threshold codes of the kind, held by this module: until task 7.2 the kind is outside the closed list of sheet kinds (design D11, exposure
// of the kind), so `codesRequis` does not know it. Replaces: `codesRequis("wip_age")`. Removal: falls at task 7.2, which exposes the kind.
const CODES_REQUIS_AGE: readonly string[] = [...CODES_SEUILS.wip, "sample_p85_min_items"];

export const CODES_VERDICT_AGE_TRAVAIL_EN_COURS = ["supported", "contradicted", "inconclusive", "insufficient_data"] as const;
export type VerdictAgeTravailEnCours = (typeof CODES_VERDICT_AGE_TRAVAIL_EN_COURS)[number];

export const CODES_MOTIFS_AGE_TRAVAIL_EN_COURS = [
  "masked_totals",
  "insufficient_sample",
  "start_coverage_too_low",
  "definition_changed_in_window",
  "inflow_ratio_neutral",
] as const;
export type MotifAgeTravailEnCours = (typeof CODES_MOTIFS_AGE_TRAVAIL_EN_COURS)[number];

export const EXPLICATIONS_AGE_TRAVAIL_EN_COURS = [
  "dormant_items_inflate_wip",
  "waiting_not_working",
  "larger_items_started",
  "capacity_change",
  "seasonal_dip",
] as const;

export type EtatExplicationAge = "ruled_out" | "not_ruled_out" | "not_measurable";

export interface ExplicationAge {
  name: string;
  state: EtatExplicationAge;
  reason?: string;
}

export interface FinDeMois {
  medianAge: CelluleLue | null;
  medianAgeWithoutAtypical: CelluleLue | null;
}

export interface SeuilsAgeTravailEnCours {
  inflowRatioMin: number;
  inflowRatioBalanceMax: number;
  ageRiseMin: number; // percent
  monthEndsMin: number;
  trendRankMin: number; // Spearman's rho
  p85MinItems: number;
  startCoverageMin: number; // percent
}

export interface EntreeVerdictAgeTravailEnCours {
  started: CelluleLue | null;
  finished: CelluleLue | null;
  monthEnds: readonly FinDeMois[];
  startCoverage: number;
  definitionChangedInWindow: boolean;
  explanations: readonly ExplicationAge[];
  thresholds: SeuilsAgeTravailEnCours;
}

export interface ResultatVerdictAgeTravailEnCours {
  verdict: VerdictAgeTravailEnCours;
  reasons: MotifAgeTravailEnCours[];
  explanationReasons: Array<{ explanation: string; state: EtatExplicationAge; reason: string }>;
  balance: "more_started" | "in_balance" | null;
  trend: { rises: boolean; risesWithoutAtypical: boolean } | null;
  limits: string[];
}

const LIMITES = ["correlation_not_causation"];

// Spearman's rho: Pearson's coefficient of the ranks (average ranks for ties); 0 when a series is constant.
function rangs(valeurs: readonly number[]): number[] {
  const ordre = valeurs.map((v, i) => ({ v, i })).sort((a, b) => a.v - b.v);
  const res: number[] = new Array(valeurs.length).fill(0);
  let debut = 0;
  while (debut < ordre.length) {
    let fin = debut;
    while (fin + 1 < ordre.length && ordre[fin + 1].v === ordre[debut].v) fin++;
    const moyen = (debut + fin) / 2 + 1;
    for (let k = debut; k <= fin; k++) res[ordre[k].i] = moyen;
    debut = fin + 1;
  }
  return res;
}

export function rhoDeSpearman(valeurs: readonly number[]): number {
  const n = valeurs.length;
  if (n < 2) return 0;
  const r = rangs(valeurs);
  const t = Array.from({ length: n }, (_, i) => i + 1);
  const mr = r.reduce((s, x) => s + x, 0) / n;
  const mt = (n + 1) / 2;
  let cov = 0;
  let vr = 0;
  let vt = 0;
  for (let i = 0; i < n; i++) {
    cov += (r[i] - mr) * (t[i] - mt);
    vr += (r[i] - mr) ** 2;
    vt += (t[i] - mt) ** 2;
  }
  return vr === 0 || vt === 0 ? 0 : cov / Math.sqrt(vr * vt);
}

// A series rises when both tests hold, at or above their thresholds: the relative rise from the first to the last visible month end, in
// percent, and the rank coefficient over the visible month ends.
function monte(serie: number[], s: SeuilsAgeTravailEnCours): boolean {
  if (serie.length < s.monthEndsMin) return false;
  const premier = serie[0];
  const dernier = serie[serie.length - 1];
  if (premier <= 0) return false;
  const hausse = (100 * (dernier - premier)) / premier;
  return arrondi(hausse) >= arrondi(s.ageRiseMin) && arrondi(rhoDeSpearman(serie)) >= arrondi(s.trendRankMin);
}

export function verdictAgeTravailEnCours(entree: EntreeVerdictAgeTravailEnCours): ResultatVerdictAgeTravailEnCours {
  const noms = entree.explanations.map((e) => e.name);
  if (noms.length !== EXPLICATIONS_AGE_TRAVAIL_EN_COURS.length || !EXPLICATIONS_AGE_TRAVAIL_EN_COURS.every((n) => noms.filter((x) => x === n).length === 1)) {
    throw new Error("explications concurrentes : les cinq de la conviction C sont exigées, chacune une fois");
  }
  const s = entree.thresholds;
  const rendre = (verdict: VerdictAgeTravailEnCours, extra: Partial<Omit<ResultatVerdictAgeTravailEnCours, "verdict" | "limits">> = {}): ResultatVerdictAgeTravailEnCours => ({
    verdict,
    reasons: [],
    explanationReasons: [],
    balance: null,
    trend: null,
    ...extra,
    limits: [...LIMITES],
  });
  const { started, finished } = entree;
  // Step 1: a masked or absent total.
  if (started === null || finished === null || started.state === "masked" || finished.state === "masked") {
    return rendre("insufficient_data", { reasons: ["masked_totals"] });
  }
  const rapport = finished.value === 0 ? Infinity : started.value / finished.value;
  const bilan: ResultatVerdictAgeTravailEnCours["balance"] =
    arrondi(rapport) >= arrondi(s.inflowRatioMin) ? "more_started" : arrondi(rapport) <= arrondi(s.inflowRatioBalanceMax) ? "in_balance" : null;

  // The common window (H-14, R-20261219-16): the month ends visible in BOTH series, in order; the count and both rises are read over it only.
  const medianes: number[] = [];
  const sansAtypiques: number[] = [];
  for (const m of entree.monthEnds) {
    const a = m.medianAge;
    const b = m.medianAgeWithoutAtypical;
    if (a !== null && b !== null && a.state === "value" && b.state === "value") {
      medianes.push(a.value);
      sansAtypiques.push(b.value);
    }
  }

  // Step 2: too few finished items for the reference, or too few month ends visible in both series (the common window, H-14): no trend at any
  // of these exits, never one computed then hidden, and never a conclusion drawn from masked cells.
  if (finished.value < s.p85MinItems || medianes.length < s.monthEndsMin) {
    return rendre("insufficient_data", { reasons: ["insufficient_sample"], balance: bilan });
  }
  const trend = { rises: monte(medianes, s), risesWithoutAtypical: monte(sansAtypiques, s) };
  // Step 3: start coverage.
  if (entree.startCoverage < s.startCoverageMin) {
    return rendre("insufficient_data", { reasons: ["start_coverage_too_low"], balance: bilan, trend });
  }
  // Step 4: a definition changed in the window.
  if (entree.definitionChangedInWindow) {
    return rendre("inconclusive", { reasons: ["definition_changed_in_window"], balance: bilan, trend });
  }
  const t = trend;
  // Step 5: contradicted, whatever the explanations: a flow in balance with no rise, or an age carried by atypical items.
  if ((bilan === "in_balance" && !t.rises) || (t.rises && !t.risesWithoutAtypical)) {
    return rendre("contradicted", { balance: bilan, trend });
  }
  // Neutral zone of the ratio: no statement on the balance.
  if (bilan === null) {
    return rendre("inconclusive", { reasons: ["inflow_ratio_neutral"], trend });
  }
  // Supported only when both series rise, more items are started, and every explanation is ruled out.
  if (bilan === "more_started" && t.rises && t.risesWithoutAtypical) {
    const raisons = entree.explanations
      .filter((e) => e.state !== "ruled_out")
      .map((e) => ({ explanation: e.name, state: e.state, reason: e.reason ?? e.name }));
    return raisons.length === 0 ? rendre("supported", { balance: bilan, trend }) : rendre("inconclusive", { explanationReasons: raisons, balance: bilan, trend });
  }
  return rendre("inconclusive", { balance: bilan, trend });
}

// ---- the body ----------------------------------------------------------------------------------------------------------------------------
export interface EntreeAgeTravailEnCours {
  chart: string;
  scope: string;
  dataDate: string;
  premiereLecture: string | null;
  historique: readonly EntreeHistorique[];
  vue: ReponseVue; // v_wip_flow_weekly, as the server serves it (masked)
  empreinte: string;
}

type CelluleCorps = { state: "value"; value: number } | { state: "masked"; threshold: number };

export interface SemaineAgeTravailEnCours {
  week: string;
  started: CelluleCorps;
  finished: CelluleCorps;
  abandoned: CelluleCorps;
  netFlow: CelluleCorps;
  runningSum: CelluleCorps;
}

export interface CorpsAgeTravailEnCours {
  verdict: VerdictAgeTravailEnCours;
  reasons: MotifAgeTravailEnCours[];
  explanationReasons: ResultatVerdictAgeTravailEnCours["explanationReasons"];
  balance: ResultatVerdictAgeTravailEnCours["balance"];
  trend: ResultatVerdictAgeTravailEnCours["trend"];
  inflowOutflow: {
    weeks: SemaineAgeTravailEnCours[];
    pooledYear: { started: CelluleCorps; finished: CelluleCorps; abandoned: CelluleCorps };
  };
  ageSnapshot: { monthEnds: Array<{ monthEnd: string; medianAge: CelluleCorps; medianAgeWithoutAtypical: CelluleCorps }> };
  explanations: Array<{ name: string; state: "not_measurable"; reason: string }>;
  thresholds: Seuil[];
  limits: string[];
  dataDate: string;
  fingerprint: string;
}

function valeurDe(seuils: readonly Seuil[], code: string): number {
  const x = seuils.find((y) => y.code === code);
  if (x === undefined) throw new Error(`seuil absent : ${code}`);
  return x.value;
}

export function corpsAgeTravailEnCours(entree: EntreeAgeTravailEnCours): CorpsAgeTravailEnCours {
  if (entree.chart !== KIND_AGE_TRAVAIL_EN_COURS) throw new GraphiqueInconnu();
  if (porteeDeScope(entree.scope)?.kind !== "product") throw new PorteeNonServie();
  const seuils = lireSeuils(entree.historique, CODES_REQUIS_AGE, entree.premiereLecture);
  const val = (code: string): number => valeurDe(seuils, code);
  const seuilVue = entree.vue.threshold;

  const cellule = (ligne: (typeof entree.vue.rows)[number] | undefined, colonne: string): CelluleCorps => celluleOuMasquee(celluleDe(ligne, colonne), seuilVue);
  const lignes = entree.vue.rows.filter((r) => texteDe(r, "week") !== ANNEE_GROUPEE);
  const total = entree.vue.rows.find((r) => texteDe(r, "week") === ANNEE_GROUPEE);

  // The running sum is masked from the first masked net flow on, never estimated.
  let cumul: CelluleCorps = { state: "value", value: 0 };
  const semaines: SemaineAgeTravailEnCours[] = lignes.map((l) => {
    const started = cellule(l, "started_n");
    const finished = cellule(l, "finished_n");
    const abandoned = cellule(l, "abandoned_n");
    const masquee = [started, finished, abandoned].find((c) => c.state === "masked");
    const net: CelluleCorps =
      masquee !== undefined && masquee.state === "masked"
        ? { state: "masked", threshold: masquee.threshold }
        : { state: "value", value: (started as { value: number }).value - (finished as { value: number }).value - (abandoned as { value: number }).value };
    cumul =
      cumul.state === "masked"
        ? cumul
        : net.state === "masked"
          ? { state: "masked", threshold: net.threshold }
          : { state: "value", value: cumul.value + net.value };
    return { week: texteDe(l, "week") ?? "", started, finished, abandoned, netFlow: net, runningSum: cumul };
  });

  const totalDemarre = total === undefined ? null : celluleDe(total, "started_n");
  const totalTermine = total === undefined ? null : celluleDe(total, "finished_n");

  // Reading 2 is not built (H-8): no month end, no reference, no coverage, no definition read.
  const explications = EXPLICATIONS_AGE_TRAVAIL_EN_COURS.map((name) => ({
    name,
    state: "not_measurable" as const,
    reason: name === "capacity_change" ? "no_person_data" : "no_measure_available",
  }));
  const resultat = verdictAgeTravailEnCours({
    started: totalDemarre,
    finished: totalTermine,
    monthEnds: [],
    startCoverage: 0,
    definitionChangedInWindow: false,
    explanations: explications,
    thresholds: {
      inflowRatioMin: val("wip_inflow_ratio_min"),
      inflowRatioBalanceMax: val("wip_inflow_ratio_balance_max"),
      ageRiseMin: val("wip_age_rise_min"),
      monthEndsMin: val("wip_age_month_ends_min"),
      trendRankMin: val("wip_age_trend_rank_min"),
      p85MinItems: val("sample_p85_min_items"),
      startCoverageMin: val("wip_start_coverage_min"),
    },
  });

  return {
    verdict: resultat.verdict,
    reasons: resultat.reasons,
    explanationReasons: resultat.explanationReasons,
    balance: resultat.balance,
    trend: resultat.trend,
    inflowOutflow: {
      weeks: semaines,
      pooledYear: { started: cellule(total, "started_n"), finished: cellule(total, "finished_n"), abandoned: cellule(total, "abandoned_n") },
    },
    ageSnapshot: { monthEnds: [] },
    explanations: explications,
    thresholds: seuils,
    limits: resultat.limits,
    dataDate: entree.dataDate,
    fingerprint: entree.empreinte,
  };
}
