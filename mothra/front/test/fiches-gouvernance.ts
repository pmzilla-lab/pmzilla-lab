// The sheet answers of conviction 2 (the governance wait) that the tests of its page, and the catalogue, hand to the screen (the convictions Jira of
// Mothra, #695, slice 0, task 5.1): each one is produced by `corpsGouvernance` of the contract on synthetic rows of the view, reduced by
// `reduceToStatistics` for the real-data case, never written by hand. One case per display state, and the case the mapping makes not comparable.
// Invented figures, round or sentinel counts, no status name, no team. Free component inputs are not made here.
import { corpsGouvernance, reduceToStatistics } from "@mothra/contract";
import type { LigneReponse, ReponseVue } from "@mothra/contract";

import type { ReponseFiche } from "../src/api/fiche.ts";

export type CasGouvernance = "confirmed" | "refuted" | "not_settled" | "insufficient_sample" | "masked";
export const CAS_GOUVERNANCE: readonly CasGouvernance[] = ["confirmed", "refuted", "not_settled", "insufficient_sample", "masked"];

// The names of the statuses the view never holds: the test puts them in the rows as extra columns and checks that no page shows them.
export const SENTINELLES_STATUT = ["SENTINELLE_STATUT_A", "SENTINELLE_STATUT_B"] as const;

export const S_EPICS = 7919;
export const S_PASSES = 6007;
export const S_TRONQUES = 9973;

const M = { state: "masked" as const, threshold: 5 };
const v = (x: number) => ({ state: "value" as const, value: x });

const SEUILS: Array<[string, number]> = [
  ["c2_governance_days_max", 30],
  ["c2_governance_share_max", 40],
  ["sample_median_min_items", 10],
  ["sample_p85_min_items", 20],
];

interface Annee {
  n: ReturnType<typeof v> | typeof M;
  md: number;
  pd: number;
  ms: number;
  ps: number;
}

// The pooled year of each case. `confirmed` rows give "not settled" with the three explanations not measurable: the display state is exercised
// by setting the verdict on those rows (as the fixtures of hypothesis 1 do), nothing else of the answer is touched.
const ANNEES: Record<CasGouvernance, Annee> = {
  confirmed: { n: v(S_EPICS), md: 45, pd: 80, ms: 20, ps: 30 },
  refuted: { n: v(S_EPICS), md: 12, pd: 20, ms: 20, ps: 30 },
  not_settled: { n: v(S_EPICS), md: 45, pd: 80, ms: 20, ps: 30 },
  insufficient_sample: { n: v(6), md: 45, pd: 80, ms: 20, ps: 30 },
  masked: { n: M, md: 45, pd: 80, ms: 20, ps: 30 },
};

export interface OptionsFicheGouvernance {
  jeu?: "synthetic" | "real";
  etat?: "draft" | "reviewed" | "published";
  // A validation date inside the window gives the state "not comparable" with its reason.
  mappingValidatedOn?: string | null;
  // The three counts of the relation: the default holds the sentinels, so that a reduced page can be searched for them.
  comptes?: { passes?: ReturnType<typeof v> | typeof M; tronques?: ReturnType<typeof v> | typeof M };
}

function vue(cas: CasGouvernance, options: OptionsFicheGouvernance): ReponseVue {
  const a = ANNEES[cas];
  const masquee = a.n.state === "masked";
  const ligne: LigneReponse = {
    period: "pooled_year",
    epics_n: a.n,
    skipped_governance_n: options.comptes?.passes ?? v(S_PASSES),
    truncated_history_n: options.comptes?.tronques ?? v(S_TRONQUES),
    median_days: masquee ? M : v(a.md),
    p85_days: masquee ? M : v(a.pd),
    median_share_pct: masquee ? M : v(a.ms),
    p85_share_pct: masquee ? M : v(a.ps),
    // Columns the view does not hold: the body must copy none of them.
    status_name: SENTINELLES_STATUT[0],
    status: SENTINELLES_STATUT[1],
  };
  return { view: "v_epic_governance_wait", threshold: 5, columns: [], rows: [ligne], sources: ["flow"] };
}

export function ficheGouvernance(cas: CasGouvernance, options: OptionsFicheGouvernance = {}): ReponseFiche {
  const { jeu = "synthetic", etat = "published", mappingValidatedOn = "2025-03-10" } = options;
  const corpsNeuf = corpsGouvernance({
    chart: "epic_governance_wait",
    scope: "product",
    dataDate: "2026-10-05",
    premiereLecture: null,
    historique: SEUILS.map(([code, value]) => ({ code, value, setOn: "2026-10-27" })),
    vue: vue(cas, options),
    mappingValidatedOn,
    empreinte: "f".repeat(64),
  });
  const confirme = cas === "confirmed" && mappingValidatedOn === "2025-03-10";
  const avecJeu = { ...corpsNeuf, dataset: jeu, ...(confirme ? { verdict: "confirmed" as const, verdictReasons: [] } : {}) };
  const base = jeu === "real" ? reduceToStatistics(avecJeu) : avecJeu;
  return {
    ...base,
    id: "fiche-gouvernance-1",
    state: etat,
    ...(etat === "published" ? { publishedOn: "2026-11-02" } : {}),
  } as ReponseFiche;
}
