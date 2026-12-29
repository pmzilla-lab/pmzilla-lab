// Replaces: nothing (new lists). Removal condition: permanent, they are the closed lists of D29 for the computed body.
// The closed lists of the computed body of a sheet (mothra-slices D29, D30, task 18.4). Codes only: the front translates them, the server
// refuses anything outside them. Each list is the single source of its kind; a test (contract/test/corps-fiche.test.ts) plays every code.
// None of them holds a threshold value: the adopted values come from the threshold history (D21), never from this package.
import type { ConstatDeVerdict, EtatCouverture, Explication, LienId, MotifH1, MotifH5, MotifSignal, PositionDebit, VerdictOuEchantillon } from "./verdict.ts";

// The charts a sheet can be made from (author's decision R-20261030-58, Q3): a chart carries one hypothesis, so the lead time against
// cycle time dashboard gives two sheet kinds, one per verdict. Any other chart is refused at creation (400 INVALID_REQUEST, D29).
// `epic_governance_wait` (the convictions Jira of Mothra, #695, slice 0, task 4.1): conviction 2, a product-level sheet with its own body function
// (corps-gouvernance.ts), never the body of the lead time dashboard. Replaces: nothing. Removal: permanent while conviction 2 is served.
// `wip_age` (the WIP-age conviction C, change mothra-conviction-wip-age, task 7.2, design D11): a product-level sheet with its own body function
// (corps-age-travail-en-cours.ts), exposed with its page; never served on the real dataset (D9, 404). Replaces: the hidden kind of tasks 6.3 to 6.5.
// Removal: permanent while conviction C is served.
// `backlog_h2` (mothra-slice-2, design D5): the sheet of hypothesis 2, one team, built from v_team_backlog_age.
// `wip_cycle_time` (mothra-conviction-wip-cycle-time, task 5.2): a product-level sheet with its own body (wip-cycle-time.ts), never served on the real dataset.
// Removal: permanent while the conviction is served.
export const SHEET_CHARTS = ["lead_cycle_h5", "lead_cycle_h1", "epic_governance_wait", "wip_age", "backlog_h2", "wip_cycle_time"] as const;
export type SheetChart = (typeof SHEET_CHARTS)[number];

// The panel codes, hypotheses and mentions of the product-scope dashboard (task 37.2), re-exported so that the front takes them through this
// browser-safe subpath (it admits no other); their source is `codes-panneaux.ts`, which imports nothing.
export { CODES_PANNEAUX, HYPOTHESES_PANNEAUX, MENTIONS_PANNEAUX } from "./codes-panneaux.ts";
export type { CodePanneau } from "./codes-panneaux.ts";

// The hypothesis a conviction tests and its validation criterion (mothra-conviction-hypothesis-criterion, design D1, D2, D4). Declarations of catalogue
// keys and threshold codes only, here so that the front takes them through this browser-safe subpath; `criterion.ts` re-exports them and holds the
// function that reads the values. Replaces: nothing. Removal: `CRITERION_KINDS` and the `Partial` fall once `wip_age` and `backlog_h2` declare their rules.
export const CRITERION_RULES = ["holds", "fails", "sample"] as const;
export type CriterionRule = (typeof CRITERION_RULES)[number];

export interface HypothesisDeclaration {
  statement: string; // catalogue key `conviction.statement.<kind>`
  counterHypothesis: string; // catalogue key `conviction.counterHypothesis.<kind>`
}

export interface RuleDeclaration {
  key: string; // catalogue key `conviction.criterion.<kind>.<rule>`, its placeholders are the threshold codes
  codes: string[];
}

export type CriterionDeclaration = Record<CriterionRule, RuleDeclaration>;

// Transition list: the kinds whose declarations are checked and whose sheets carry a criterion. `wip_age` and `backlog_h2` declare no rule yet.
export const CRITERION_KINDS = ["lead_cycle_h1", "lead_cycle_h5", "epic_governance_wait", "wip_cycle_time"] as const;

export const CONVICTION_HYPOTHESES: Partial<Record<SheetChart, HypothesisDeclaration>> = {
  lead_cycle_h1: {
    statement: "conviction.statement.lead_cycle_h1",
    counterHypothesis: "conviction.counterHypothesis.lead_cycle_h1",
  },
  lead_cycle_h5: {
    statement: "conviction.statement.lead_cycle_h5",
    counterHypothesis: "conviction.counterHypothesis.lead_cycle_h5",
  },
  epic_governance_wait: {
    statement: "conviction.statement.epic_governance_wait",
    counterHypothesis: "conviction.counterHypothesis.epic_governance_wait",
  },
  wip_cycle_time: {
    statement: "conviction.statement.wip_cycle_time",
    counterHypothesis: "conviction.counterHypothesis.wip_cycle_time",
  },
};

// Read in the verdict functions of the contract (design D2, H-14): the codes of each rule, in the order the rules are read.
export const CONVICTION_CRITERIA: Partial<Record<SheetChart, CriterionDeclaration>> = {
  lead_cycle_h1: {
    holds: { key: "conviction.criterion.lead_cycle_h1.holds", codes: ["h1_upper"] },
    fails: { key: "conviction.criterion.lead_cycle_h1.fails", codes: ["h1_lower"] },
    sample: { key: "conviction.criterion.lead_cycle_h1.sample", codes: ["sample_median_min_items", "sample_p85_min_items"] },
  },
  lead_cycle_h5: {
    holds: { key: "conviction.criterion.lead_cycle_h5.holds", codes: ["h5_band", "h5_floor", "attachment_threshold_points"] },
    fails: { key: "conviction.criterion.lead_cycle_h5.fails", codes: ["h5_double_band", "h5_run_rises", "h5_run_min_cumulative_rise", "h5_low_floor"] },
    sample: { key: "conviction.criterion.lead_cycle_h5.sample", codes: ["sample_median_min_items", "sample_p85_min_items"] },
  },
  epic_governance_wait: {
    holds: { key: "conviction.criterion.epic_governance_wait.holds", codes: ["c2_governance_days_max", "c2_governance_share_max"] },
    fails: { key: "conviction.criterion.epic_governance_wait.fails", codes: ["c2_governance_days_max", "c2_governance_share_max"] },
    sample: { key: "conviction.criterion.epic_governance_wait.sample", codes: ["sample_median_min_items", "sample_p85_min_items"] },
  },
  wip_cycle_time: {
    holds: { key: "conviction.criterion.wip_cycle_time.holds", codes: ["wip_cycle_rank_min", "wip_level_spread_min"] },
    fails: { key: "conviction.criterion.wip_cycle_time.fails", codes: ["wip_cycle_rank_null_max", "wip_level_spread_min"] },
    sample: { key: "conviction.criterion.wip_cycle_time.sample", codes: ["wip_cycle_pairs_min", "wip_start_coverage_min"] },
  },
};

// The rule a verdict meets (design D4): a closed table; every other verdict code meets none.
export const VERDICT_RULE: Record<string, "holds" | "fails" | null> = {
  confirmed: "holds",
  supported: "holds",
  refuted: "fails",
  contradicted: "fails",
  not_settled: null,
  inconclusive: null,
  insufficient_sample: null,
  insufficient_data: null,
  masked: null,
  not_comparable: null,
  not_measurable: null,
};

export function isSheetChart(valeur: string): valeur is SheetChart {
  return (SHEET_CHARTS as readonly string[]).includes(valeur);
}

// The codes of the threshold history that the sheet reads (author's decision R-20261030-58, Q5). A code missing from the history gives
// no verdict (THRESHOLDS_NOT_SET); a missing threshold of an explanation (`explanations`) refuses nothing: that explanation stays
// "not ruled out" (Q2). They are read for hypotheses 1, 2 and 5 (R-1109).
const CODES_SEUILS_EXPOSES = {
  h5: ["h5_band", "h5_double_band", "h5_run_rises", "h5_run_min_cumulative_rise", "h5_floor", "h5_low_floor"],
  h1: ["h1_lower", "h1_upper"],
  attachment: ["attachment_threshold_points"],
  sample: ["sample_median_min_items", "sample_p85_min_items"],
  // Conviction 2 (design D10): set by the author alone, provisional.
  c2: ["c2_governance_days_max", "c2_governance_share_max"],
  // mothra-slice-2 (design D3, D6, D8): hypothesis 2 (a threshold and its lower bound for size and for the share over a year), the coverage of the
  // defects' team field and the admitted freshness; all set and frozen by the author alone.
  h2: ["h2_size", "h2_size_lower", "h2_age", "h2_age_lower"],
  coverage: ["defects_team_coverage_min"],
  freshness: ["freshness_days"],
  // R-1109: the thresholds of the competing explanations, in this order: capacity (weeks), dependencies and unplanned work (percent).
  explanations: ["capacity_ready_weeks_max", "dependencies_blocked_share_max", "unplanned_share_max"],
  // Conviction WIP-cycle-time (design D5, "Exposure of the codes"), served with its kind since task 5.2; wip_start_coverage_min is shared with C.
  wipCycle: ["wip_cycle_rank_min", "wip_cycle_rank_null_max", "wip_level_spread_min", "wip_cycle_pairs_min", "wip_start_coverage_min"],
} as const;

// Conviction C (design D6, R-20261219-08): the six thresholds of the WIP age; the seventh, sample_p85_min_items, is the one of `sample`. The key stays not
// enumerable (H-17, strictest reading: nothing more is shown); `wip_start_coverage_min` is served by the WIP-cycle-time list above. The threshold form of
// the administration is task 10.2 (slice 1). Replaces: the enumerable key `wip`. Removal: falls with task 10.2.
const CODES_SEUILS_WIP = ["wip_inflow_ratio_min", "wip_inflow_ratio_balance_max", "wip_age_rise_min", "wip_age_month_ends_min", "wip_age_trend_rank_min", "wip_start_coverage_min"] as const;
export const CODES_SEUILS = Object.defineProperty({ ...CODES_SEUILS_EXPOSES }, "wip", { value: CODES_SEUILS_WIP, enumerable: false }) as typeof CODES_SEUILS_EXPOSES & {
  readonly wip: typeof CODES_SEUILS_WIP;
};

export function codesRequis(graphique: SheetChart): string[] {
  if (graphique === "epic_governance_wait") {
    return [...CODES_SEUILS.c2, ...CODES_SEUILS.sample];
  }
  // Conviction C (design D6): the six thresholds of the kind and the sample size of the P85 (seven codes; the median floor is not one of them).
  if (graphique === "wip_age") {
    return [...CODES_SEUILS.wip, "sample_p85_min_items"];
  }
  if (graphique === "wip_cycle_time") {
    return [...CODES_SEUILS.wipCycle];
  }
  if (graphique === "backlog_h2") {
    return [...CODES_SEUILS.h2, ...CODES_SEUILS.sample];
  }
  const propres = graphique === "lead_cycle_h5" ? CODES_SEUILS.h5 : CODES_SEUILS.h1;
  const rattachement = graphique === "lead_cycle_h5" ? CODES_SEUILS.attachment : [];
  return [...propres, ...rattachement, ...CODES_SEUILS.sample];
}

// The limits a sheet states on its method face (codes, translated by the front).
export const CODES_LIMITES = [
  "no_per_team_unplanned_measure", // a team sheet: defects carry no team, the unplanned share is a product measure
  "capacity_dependencies_no_adopted_threshold", // the Ready queue and the blocked share are measured, no adopted threshold rules them out
  "views_last_four_quarters", // FROZEN SHEETS ONLY (R-20261114-49, design D6, D8): the views held the last four closed quarters; never written on a new sheet. Replaces: nothing. Removal: permanent (frozen sheets are kept beyond one year)
  "views_last_three_closed_quarters", // the views hold the last three closed quarters as of the reading, not as of the data date (every new sheet)
  "attachment_signal_product_level", // the share of tasks without a team is a product measure, attributed to no team
  "throughput_own_past_only", // D33 point 2: the throughput of a team is compared with its own past, never with other teams
  // Conviction 2 (design D7b, D10, D11):
  "governance_sum_only", // measured as one sum over the governance path, never status by status
  "entry_date_not_decision_date", // a limit of the precision of a stay, never a competing explanation, never caps the verdict
  "truncated_history_left_out", // committed epics left out for lack of the start of their history; the share is `governance.truncatedShare`
  "thresholds_set_after_reading_real_values", // the real values were seen before the thresholds were set
  "correlation_not_causation", // conviction C (design D10): the sheet reads a correlation, never a cause
] as const;
export type CodeLimite = (typeof CODES_LIMITES)[number];

// The position codes of a quarter's throughput and the coverage states (D29, D34), and the dataset code of every
// answer. Source of the types: verdict.ts (a type test keeps both in step); the front takes the lists from here to label them.
export const POSITIONS_DEBIT = ["throughput_within_band", "throughput_under_floor", "throughput_under_low_floor", "masked"] as const satisfies readonly PositionDebit[];
export const ETATS_COUVERTURE = ["coverage_sufficient", "coverage_insufficient", "coverage_masked"] as const satisfies readonly EtatCouverture[];
export const CODES_JEU_DE_DONNEES = ["synthetic", "real"] as const;
export type CodeJeuDeDonnees = (typeof CODES_JEU_DE_DONNEES)[number];

export const METHODES = ["lead_time_against_cycle_time", "governance_wait_before_commitment", "backlog_size_and_age"] as const;

// The states of the reduced form of the backlog (mothra-slice-2, design D4, D5): the size against its threshold, the share over a year against
// the age threshold. A share that is masked and a share that is zero read the same, never told apart (decision of the author, 22/12).
export const BACKLOG_SIZE_STATES = ["backlog_size_above_threshold", "backlog_size_not_above_threshold", "backlog_size_masked"] as const;
export type BacklogSizeState = (typeof BACKLOG_SIZE_STATES)[number];
export const BACKLOG_SHARE_STATES = ["share_over_year_above_age_threshold", "share_over_year_not_above_age_threshold", "share_not_shown"] as const;
export type BacklogShareState = (typeof BACKLOG_SHARE_STATES)[number];

// The reason codes of a contest (design D7) and the causes of its closing.
export const CONTEST_REASONS = ["data_error", "method_error", "scope_error", "other"] as const;
export type ContestReason = (typeof CONTEST_REASONS)[number];
export const CONTEST_CLOSING_CAUSES = ["corrected", "withdrawn"] as const;
export type ContestClosingCause = (typeof CONTEST_CLOSING_CAUSES)[number];
export const CONTEST_TEXT_MAX_LENGTH = 500;
export type CodeMethode = (typeof METHODES)[number];

// The reasons of the capacity and dependencies explanations (Q2): a measured explanation is not ruled out for lack of an adopted
// threshold, a masked or absent one is not measurable.
export const RAISONS_EXPLICATION = ["no_adopted_threshold", "masked", "no_data", "no_measure_available", "at_or_above_threshold"] as const;

// The three competing explanations of conviction 2 (design D7b), as the sheet lists them; a list of their own, so that the three of the lead time
// dashboard (EXPLICATIONS_DE_FICHE) stay what they are.
export const EXPLICATIONS_DE_GOUVERNANCE = ["external_wait", "parking_status", "downstream_capacity"] as const;
export type CodeExplicationGouvernance = (typeof EXPLICATIONS_DE_GOUVERNANCE)[number];

// The measure code of a masked cell or an insufficient sample of a body: `<column>@<quarter start>` or `<column>@pooled_year`. One
// builder and one reader, so that the front (task 19.3) never parses the text by hand.
export const ANNEE_GROUPEE = "pooled_year";

export function codeMesure(colonne: string, quand: string): string {
  return `${colonne}@${quand}`;
}

export function lireCodeMesure(code: string): { column: string; when: string } | null {
  const m = /^([a-z0-9_]+)@(\d{4}-\d{2}-\d{2}|pooled_year)$/.exec(code);
  return m === null ? null : { column: m[1], when: m[2] };
}

// The roles written on a sheet are role codes, never names.
export const ROLE_AUTEUR = "agile_lead";

// ---- lists the front reads (task 19.3, review B1) ----------------------------------------------------------------------------------
// This module is the browser-safe subpath `@mothra/contract/listes-fiche`: it imports nothing at run time (the imports above the lists are
// types, erased), so the front can take these lists without the package entry's node-only loaders. A static test checks it.
// Replaces: the lists the front copied (GRAPHIQUES_FICHE, EXPLICATIONS, LIENS, VERDICTS_AFFICHES). Removal condition: permanent.

// The four management questions of design D19 (the table of that design): the codes of the column `mothra.sheets.management_question`.
export const QUESTIONS_DE_DIRECTION = ["scope_growth", "scope_reachability", "predictability", "next_version_quality"] as const;
export type QuestionDeDirection = (typeof QUESTIONS_DE_DIRECTION)[number];

// The codes of the thresholds the exposed sheets read: `wip` (conviction C) is held back with its kind until task 7.2 (design D11, exposure of the kind),
// so the front tables typed on this list carry no entry for it. Replaces: the whole list. Removal: falls at task 7.2.
export type CodeSeuil = (typeof CODES_SEUILS_EXPOSES)[keyof typeof CODES_SEUILS_EXPOSES][number];

// The columns of the measure codes `<column>@<quarter start>` that the body notes (masked cells, insufficient samples).
export const COLONNES_MESURE = [
  "backlog_items",
  "unplanned_share",
  "ready",
  "blocked_share",
  "cycle_median_days",
  "cycle_p85_days",
  "throughput",
  "tasks_without_team_share",
  "lead_median_days",
  "lead_p85_days",
  "median_ratio",
  "p85_ratio",
  // Conviction 2 (pooled year): the statistics and the three counts of the view.
  "governance_median_days",
  "governance_p85_days",
  "governance_median_share",
  "governance_p85_share",
  "epics",
  "skipped_governance",
  "truncated_history",
] as const;
export type ColonneMesure = (typeof COLONNES_MESURE)[number];

export const EXPLICATIONS_DE_FICHE = ["unplanned_work", "capacity", "dependencies"] as const satisfies readonly Explication["name"][];

export const LIENS_DE_FICHE = ["h1_first_half", "h1_second_half", "h2", "h3", "h4", "h5"] as const satisfies readonly LienId[];

export const VERDICTS_DE_FICHE = ["confirmed", "refuted", "not_settled", "insufficient_sample"] as const satisfies readonly VerdictOuEchantillon[];

// The reason codes of a body: the reasons of the competing explanations (D33 and Q2), of hypothesis 1, of hypothesis 5 and of the signal.
export const MOTIFS_DE_FICHE = [
  "defects_without_team", // frozen sheets only: never written again (mothra-slice-2 D6)
  "defects_team_coverage_insufficient",
  ...RAISONS_EXPLICATION,
  "median_masked",
  "median_insufficient_sample",
  "p85_masked",
  "p85_insufficient_sample",
  "throughput_masked",
  "tasks_without_team_share_masked",
  "mapping_changed_in_window", // conviction 2 (design D7): the block was validated inside the window read
  "mapping_not_validated", // conviction 2 (design D3, D7): no validation date of the mapping
] as const satisfies readonly (
  | MotifH1
  | MotifH5
  | MotifSignal
  | "defects_without_team"
  | "defects_team_coverage_insufficient"
  | "mapping_changed_in_window"
  | "mapping_not_validated"
  | (typeof RAISONS_EXPLICATION)[number]
)[];
export type MotifDeFiche = (typeof MOTIFS_DE_FICHE)[number];

// The findings of a verdict (audit #629, A-01, Q6): the codes of the sentence under the badge that says why the verdict is what it is. The
// source of the type is verdict.ts (the functions that give them); the front takes the list from here to label them.
// Replaces: nothing. Removal: permanent while the badge tells its reason.
export const CONSTATS_DE_VERDICT = [
  "h1_above_upper",
  "h1_median_under_lower",
  "h1_median_in_grey_zone",
  "h1_p85_not_above_upper",
  "h1_p85_not_readable",
  "h5_within_band",
  "h5_double_band",
  "h5_rising_run",
  "h5_under_low_floor",
  "h5_out_of_band",
  "h5_under_floor",
  "confirmation_barred",
] as const satisfies readonly ConstatDeVerdict[];
export type CodeConstatDeVerdict = (typeof CONSTATS_DE_VERDICT)[number];
