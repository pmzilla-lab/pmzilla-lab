// The defaults of the thresholds that the administration offers for the kind `wip_age` (change mothra-conviction-wip-age, task 10.2; design D6, H-5, H-11;
// R-20261219-08). An offer only: a threshold applies once its entry is recorded, dated, in the history. The verdict never reads this list.
// Replaces: nothing. Removal: permanent while the kind `wip_age` is served.
export const SEUILS_PAR_DEFAUT: ReadonlyArray<{ readonly code: string; readonly value: number }> = [
  { code: "wip_inflow_ratio_min", value: 1.2 },
  { code: "wip_inflow_ratio_balance_max", value: 1.1 },
  { code: "wip_age_rise_min", value: 20 },
  { code: "wip_age_month_ends_min", value: 6 },
  { code: "wip_age_trend_rank_min", value: 0.5 },
  { code: "sample_p85_min_items", value: 20 },
  { code: "wip_start_coverage_min", value: 80 },
];

// The same offer for the thresholds of the competing explanations (R-1109), dated with the day of the decision of the author. Never read by the
// verdict. Replaces: nothing. Removal: permanent while these explanations are judged.
export const EXPLANATION_DEFAULTS_DATE = "2026-12-26";
export const EXPLANATION_DEFAULT_THRESHOLDS: ReadonlyArray<{ readonly code: string; readonly value: number }> = [
  { code: "capacity_ready_weeks_max", value: 4 },
  { code: "dependencies_blocked_share_max", value: 10 },
  { code: "unplanned_share_max", value: 25 },
];

// The same offer for the kind `wip_cycle_time` (change mothra-conviction-wip-cycle-time, task 5.3; design D5). Its route and form come with the threshold
// administration screen (R-1047). Never read by the verdict. Replaces: nothing. Removal: permanent while the kind `wip_cycle_time` is served.
export const WIP_CYCLE_TIME_DEFAULT_THRESHOLDS: ReadonlyArray<{ readonly code: string; readonly value: number }> = [
  { code: "wip_cycle_rank_min", value: 0.5 },
  { code: "wip_cycle_rank_null_max", value: 0.1 },
  { code: "wip_level_spread_min", value: 20 },
  { code: "wip_cycle_pairs_min", value: 6 },
  { code: "wip_start_coverage_min", value: 80 },
];
