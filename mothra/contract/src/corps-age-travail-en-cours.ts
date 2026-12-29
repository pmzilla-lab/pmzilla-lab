// The verdict and the body of the WIP-age conviction (conviction C, change mothra-conviction-wip-age, slice 0, tasks 6.1 and 6.2; design D3, D5, D6,
// D7, D8, D10, D11, H-1, H-8, H-9; R-20261219-08, R-20261219-13). Pure functions, no I/O, no clock: the server reads the weekly view
// v_wip_flow_weekly through its masked path and the threshold history, and hands them here. The verdict is computed here and nowhere else.
// The rank coefficient is Spearman's rho (H-1). The contract holds no threshold value (H-11): every threshold is an input.
// Reading 2 (the age of the work in progress at month ends, slice 1) comes from the views v_wip_age_monthly and v_wip_cycle_time_reference;
// without them the month-end series is empty and the verdict is `insufficient_data`. The five competing explanations are all not measurable.
// No team, no person, no key: the views hold none and the body copies no column it does not name.
// Replaces: nothing. Removal: permanent while the kind `wip_age` is served.
import { GraphiqueInconnu, PorteeNonServie, lireSeuils } from "./corps-fiche.ts";
import type { EntreeHistorique } from "./corps-fiche.ts";
import { porteeDeScope } from "./equipe.ts";
import type { Seuil } from "./fiche.ts";
import { celluleDe, celluleOuMasquee, texteDe } from "./lecture-vue.ts";
import type { CelluleLue } from "./lecture-vue.ts";
import { ANNEE_GROUPEE, codesRequis } from "./listes-fiche.ts";
import type { ReponseVue } from "./reponse.ts";
import { rhoDeSpearman } from "./spearman.ts";
import { arrondi } from "./verdict.ts";

export const KIND_AGE_TRAVAIL_EN_COURS = "wip_age";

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
  startCoverage: number | null | "no_item"; // null: a term of the share is masked; "no_item": both terms are 0 (H-21)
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

// A series rises when both tests hold, at or above their thresholds: the relative rise from the first to the last visible month end, in
// percent, and the rank coefficient over the visible month ends.
function monte(serie: number[], s: SeuilsAgeTravailEnCours): boolean {
  if (serie.length < s.monthEndsMin) return false;
  const premier = serie[0];
  const dernier = serie[serie.length - 1];
  if (premier <= 0) return false;
  const hausse = (100 * (dernier - premier)) / premier;
  return arrondi(hausse) >= arrondi(s.ageRiseMin) && arrondi(rhoDeSpearman(serie, serie.map((_, i) => i + 1))) >= arrondi(s.trendRankMin);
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
  // Step 1: a masked total, or an absent one.
  if (started === null || finished === null || started.state === "masked" || finished.state === "masked") {
    return rendre("insufficient_data", { reasons: ["masked_totals"] });
  }
  if (started.state === "no_data" || finished.state === "no_data") {
    return rendre("insufficient_data", { reasons: ["insufficient_sample"] });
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
  // Step 3: start coverage. A masked term gives no share, and nothing is deduced from the mask.
  if (entree.startCoverage === "no_item") {
    return rendre("insufficient_data", { reasons: ["insufficient_sample"], balance: bilan, trend });
  }
  if (entree.startCoverage === null) {
    return rendre("insufficient_data", { reasons: ["masked_totals"], balance: bilan, trend });
  }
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
  vueMensuelle?: ReponseVue; // v_wip_age_monthly, masked
  vueReference?: ReponseVue; // v_wip_cycle_time_reference, masked
  empreinte: string;
}

type CelluleCorps = CelluleLue;

export interface SemaineAgeTravailEnCours {
  week: string;
  started: CelluleCorps;
  finished: CelluleCorps;
  abandoned: CelluleCorps;
  netFlow: CelluleCorps;
  runningSum: CelluleCorps;
}

export interface MonthEndAge {
  monthEnd: string;
  wip: CelluleCorps;
  atypical: CelluleCorps;
  dormant: CelluleCorps;
  startUnknown: CelluleCorps;
  defectsWip: CelluleCorps;
  medianAge: CelluleCorps;
  p85Age: CelluleCorps;
  medianAgeWithoutAtypical: CelluleCorps;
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
  ageSnapshot: { monthEnds: MonthEndAge[]; referenceP85?: CelluleCorps };
  explanations: Array<{ name: string; state: "not_measurable"; reason: string }>;
  thresholds: Seuil[];
  limits: string[];
  dataDate: string;
  fingerprint: string;
}

// The share of the work in progress whose start is known, in percent, at the last month end (H-17); null when a term is masked or absent,
// "no_item" when there is no item to share (H-21).
function startCoverageOf(last: MonthEndAge | undefined): EntreeVerdictAgeTravailEnCours["startCoverage"] {
  if (last === undefined || last.wip.state !== "value" || last.startUnknown.state !== "value") return null;
  const items = last.wip.value + last.startUnknown.value;
  return items === 0 ? "no_item" : (100 * last.wip.value) / items;
}

function valeurDe(seuils: readonly Seuil[], code: string): number {
  const x = seuils.find((y) => y.code === code);
  if (x === undefined) throw new Error(`seuil absent : ${code}`);
  return x.value;
}

export function corpsAgeTravailEnCours(entree: EntreeAgeTravailEnCours): CorpsAgeTravailEnCours {
  if (entree.chart !== KIND_AGE_TRAVAIL_EN_COURS) throw new GraphiqueInconnu();
  if (porteeDeScope(entree.scope)?.kind !== "product") throw new PorteeNonServie();
  const seuils = lireSeuils(entree.historique, codesRequis("wip_age"), entree.premiereLecture);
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
        : started.state === "value" && finished.state === "value" && abandoned.state === "value"
          ? { state: "value", value: started.value - finished.value - abandoned.value }
          : { state: "no_data" };
    cumul = cumul.state !== "value" ? cumul : net.state !== "value" ? net : { state: "value", value: cumul.value + net.value };
    return { week: texteDe(l, "week") ?? "", started, finished, abandoned, netFlow: net, runningSum: cumul };
  });

  const totalDemarre = total === undefined ? null : celluleDe(total, "started_n");
  const totalTermine = total === undefined ? null : celluleDe(total, "finished_n");

  const monthEnds: MonthEndAge[] = (entree.vueMensuelle?.rows ?? [])
    .map((row) => {
      const cell = (column: string): CelluleCorps => celluleOuMasquee(celluleDe(row, column), entree.vueMensuelle?.threshold ?? seuilVue);
      return {
        monthEnd: texteDe(row, "month_end") ?? "",
        wip: cell("wip_n"),
        atypical: cell("atypical_n"),
        dormant: cell("dormant_n"),
        startUnknown: cell("start_unknown_n"),
        defectsWip: cell("defects_wip_n"),
        medianAge: cell("median_age_days"),
        p85Age: cell("p85_age_days"),
        medianAgeWithoutAtypical: cell("median_age_without_atypical_days"),
      };
    })
    .sort((a, b) => a.monthEnd.localeCompare(b.monthEnd));
  const reference = entree.vueReference?.rows[0];
  // No definition change is detected in this slice (declared limit of design D6): "no change" is handed over.
  const explications = EXPLICATIONS_AGE_TRAVAIL_EN_COURS.map((name) => ({
    name,
    state: "not_measurable" as const,
    reason: name === "capacity_change" ? "no_person_data" : "no_measure_available",
  }));
  const resultat = verdictAgeTravailEnCours({
    started: totalDemarre,
    finished: totalTermine,
    monthEnds,
    startCoverage: startCoverageOf(monthEnds[monthEnds.length - 1]),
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
    ageSnapshot:
      reference === undefined
        ? { monthEnds }
        : { monthEnds, referenceP85: celluleOuMasquee(celluleDe(reference, "p85_cycle_days"), entree.vueReference?.threshold ?? seuilVue) },
    explanations: explications,
    thresholds: seuils,
    // The limits of D8 that go with reading 2, served only when it is read.
    limits: monthEnds.length === 0 ? resultat.limits : [...resultat.limits, "start_unknown_left_out", "dormant_shown_apart"],
    dataDate: entree.dataDate,
    fingerprint: entree.empreinte,
  };
}
