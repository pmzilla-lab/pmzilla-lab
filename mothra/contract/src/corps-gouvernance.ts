// The verdict and the body of conviction 2, the governance wait, one sum per epic (the convictions Jira of Mothra, #695, slice 0, task 4.1;
// design D1, D5, D6, D7, D7b, D9, D10, D11). Pure functions, no I/O, no clock: the server reads the view v_epic_governance_wait through its masked
// path, the threshold history and the validation date of the block, and hands them here. The verdict is computed here and nowhere else.
// Decisions applied: R-20261122-09 (priority and masking of the view), R-20261124-23 (1) (truncated histories left out and counted, their share a
// limit), R-20261124-14. The three competing explanations have no measure in this change: all three are `not_measurable` with the reason
// `no_measure_available`, so the verdict is never `confirmed` here; `verdictGouvernance` still takes their states as input (D7b).
// No status name, no per-status figure, no team and no person: the view holds none and the body copies no column it does not name.
// Replaces: nothing. Removal: permanent while conviction 2 is served.
import type { Cellule } from "./cellule.ts";
import { GraphiqueInconnu, PorteeNonServie, lireSeuils } from "./corps-fiche.ts";
import type { CorpsDepuisVues, EntreeHistorique } from "./corps-fiche.ts";
import { porteeDeScope } from "./equipe.ts";
import type { ExplicationGouvernanceFiche, PartEcartee, PointGouvernance, Seuil } from "./fiche.ts";
import type { Mesure } from "./lead-cycle.ts";
import { celluleDe, celluleOuMasquee, mesureDeStatistique, texteDe } from "./lecture-vue.ts";
import type { CelluleLue } from "./lecture-vue.ts";
import { ANNEE_GROUPEE, EXPLICATIONS_DE_GOUVERNANCE, METHODES, ROLE_AUTEUR, codeMesure, codesRequis } from "./listes-fiche.ts";
import type { CodeExplicationGouvernance } from "./listes-fiche.ts";
import type { ReponseVue } from "./reponse.ts";
import { decalerTrimestres, fenetreTroisTrimestres, trimestreDe } from "./trimestres.ts";
import { arrondi } from "./verdict.ts";
import type { EtatExplication, MotifH1, RaisonVerdict, VerdictOuEchantillon } from "./verdict.ts";

export const KIND_GOUVERNANCE = "epic_governance_wait";

export type VerdictGouvernance = VerdictOuEchantillon | "masked" | "not_comparable" | "not_measurable";

export interface EntreeVerdictGouvernance {
  // The pooled-year row of the view: a cell, or null when the row is absent.
  epics: CelluleLue | null;
  medianDays: CelluleLue | null;
  p85Days: CelluleLue | null;
  medianShare: CelluleLue | null;
  p85Share: CelluleLue | null;
  daysMax: number;
  shareMax: number;
  medianMinItems: number;
  p85MinItems: number;
  mappingChangedInWindow: boolean;
  // No validation date of the mapping: a state without a verdict, tested before every other case (R-20261125-02 B1 (a)).
  mappingNotValidated: boolean;
  // The three competing explanations of design D7b, each once.
  explanations: ReadonlyArray<{ name: string; state: EtatExplication; reason?: string }>;
}

export interface ResultatVerdictGouvernance {
  verdict: VerdictGouvernance;
  // The explanations that forbid `confirmed`, as the verdict of the lead time sheets gives them (reason: the one of the explanation, else its code).
  reasons: RaisonVerdict[];
  // The reasons of a median or a P85 that is masked or on a sample too short, as the sheets of hypothesis 1 give them.
  h1Reasons: MotifH1[];
  governanceReasons: Array<"mapping_changed_in_window" | "mapping_not_validated">;
}

const au_dessus = (x: number, seuil: number): boolean => arrondi(x) > arrondi(seuil);

// Design D7. Masked, then insufficient sample, then not comparable, then the verdict of the figures. "Confirmed" only when the three explanations are
// ruled out; "refuted" whatever their states; the P85 reliability size caps a confirmation at "not settled".
export function verdictGouvernance(entree: EntreeVerdictGouvernance): ResultatVerdictGouvernance {
  const noms = entree.explanations.map((e) => e.name);
  if (noms.length !== EXPLICATIONS_DE_GOUVERNANCE.length || !EXPLICATIONS_DE_GOUVERNANCE.every((n) => noms.filter((x) => x === n).length === 1)) {
    throw new Error("explications concurrentes : les trois de la conviction 2 sont exigées, chacune une fois");
  }
  const rendre = (verdict: VerdictGouvernance, extra: Partial<Omit<ResultatVerdictGouvernance, "verdict">> = {}): ResultatVerdictGouvernance => ({
    verdict,
    reasons: [],
    h1Reasons: [],
    governanceReasons: [],
    ...extra,
  });
  const { epics, medianDays, medianShare } = entree;
  // No date: no epic is counted, so "masked" would wrongly read as too few epics (R-20261125-02 B1 (a)).
  if (entree.mappingNotValidated) {
    return rendre("not_measurable", { governanceReasons: ["mapping_not_validated"] });
  }
  if (epics === null || epics.state === "masked") {
    return rendre("masked", { h1Reasons: ["median_masked"] });
  }
  if (epics.state === "no_data") {
    return rendre("insufficient_sample", { h1Reasons: ["median_insufficient_sample"] });
  }
  if (epics.value < entree.medianMinItems) {
    return rendre("insufficient_sample", { h1Reasons: ["median_insufficient_sample"] });
  }
  if (entree.mappingChangedInWindow) {
    return rendre("not_comparable", { governanceReasons: ["mapping_changed_in_window"] });
  }
  if (medianDays === null || medianDays.state === "masked" || medianShare === null || medianShare.state === "masked") {
    return rendre("masked", { h1Reasons: ["median_masked"] });
  }
  if (medianDays.state === "no_data" || medianShare.state === "no_data") {
    return rendre("insufficient_sample", { h1Reasons: ["median_insufficient_sample"] });
  }
  const medianeJours = au_dessus(medianDays.value, entree.daysMax);
  const medianeParts = au_dessus(medianShare.value, entree.shareMax);
  if (!medianeJours && !medianeParts) {
    return rendre("refuted");
  }
  // Confirming data: on days or on shares, the median and the P85 both above the threshold. A P85 masked or in disagreement does not confirm.
  let confirme = false;
  let p85Masque = false;
  for (const [mediane, p85, seuil] of [
    [medianeJours, entree.p85Days, entree.daysMax],
    [medianeParts, entree.p85Share, entree.shareMax],
  ] as const) {
    if (!mediane) continue;
    if (p85 === null || p85.state === "masked") p85Masque = true;
    else if (p85.state === "value" && au_dessus(p85.value, seuil)) confirme = true;
  }
  if (!confirme) {
    return rendre("not_settled", { h1Reasons: p85Masque ? ["p85_masked"] : [] });
  }
  if (epics.value < entree.p85MinItems) {
    return rendre("not_settled", { h1Reasons: ["p85_insufficient_sample"] });
  }
  const raisons: RaisonVerdict[] = [];
  for (const e of entree.explanations) {
    if (e.state !== "ruled_out") raisons.push({ explanation: e.name, state: e.state, reason: e.reason ?? e.name });
  }
  return raisons.length > 0 ? rendre("not_settled", { reasons: raisons }) : rendre("confirmed");
}

// ---- the body ----------------------------------------------------------------------------------------------------------------------------
export interface EntreeGouvernance {
  chart: string;
  scope: string;
  dataDate: string;
  premiereLecture: string | null; // the day the sheet was created
  historique: readonly EntreeHistorique[];
  vue: ReponseVue; // v_epic_governance_wait, as the server serves it (masked)
  // The single validation date of the cycle referential, `mapping_validated_on` (design D3, R-20261124-58 D4 (a)), given by the caller: it is a
  // column of the view `v_epic_governance_wait` from task 3.1 (R-20261124-61 F2 (a)). Null: no validated mapping, the verdict is `not_measurable`
  // with the reason `mapping_not_validated` (D3), before every other case (R-20261125-02 B1 (a)).
  mappingValidatedOn: string | null;
  empreinte: string; // the fingerprint of the answer read, computed by the server
}

function valeurDe(seuils: readonly Seuil[], code: string): number {
  const s = seuils.find((x) => x.code === code);
  if (s === undefined) {
    throw new Error(`seuil absent : ${code}`);
  }
  return s.value;
}

export function corpsGouvernance(entree: EntreeGouvernance): CorpsDepuisVues {
  if (entree.chart !== KIND_GOUVERNANCE) {
    throw new GraphiqueInconnu();
  }
  if (porteeDeScope(entree.scope)?.kind !== "product") {
    throw new PorteeNonServie();
  }
  const seuils = lireSeuils(entree.historique, codesRequis(KIND_GOUVERNANCE), entree.premiereLecture);
  const val = (code: string): number => valeurDe(seuils, code);
  const medianMin = val("sample_median_min_items");
  const p85Min = val("sample_p85_min_items");
  const seuilVue = entree.vue.threshold;

  // The window of the pooled year: the three closed quarters as of the data date, the most recent first (D25 of the slices, R-20261114-49).
  const fenetre = fenetreTroisTrimestres(entree.dataDate);
  const [recent, , ancien] = fenetre;
  const debuts = [...fenetre].reverse();
  const changee = entree.mappingValidatedOn !== null && entree.mappingValidatedOn >= ancien && entree.mappingValidatedOn < decalerTrimestres(recent, 1);

  const ligne = entree.vue.rows.find((r) => texteDe(r, "period") === ANNEE_GROUPEE);
  // With masking off, an absent row is an absent measure, never a masked one.
  const lire = (colonne: string): CelluleLue | null => celluleDe(ligne, colonne) ?? (seuilVue === null ? { state: "no_data" } : null);
  const epics = lire("epics_n");
  const passes = lire("skipped_governance_n");
  const tronques = lire("truncated_history_n");
  const mediane = lire("median_days");
  const p85Jours = lire("p85_days");
  const partMediane = lire("median_share_pct");
  const partP85 = lire("p85_share_pct");

  const masquees: Array<{ measure: string; cell: Extract<Cellule, { state: "masked" }> }> = [];
  const insuffisants: string[] = [];
  const noter = (colonne: string, cellule: CelluleLue | null): void => {
    if (ligne !== undefined && cellule !== null && cellule.state === "masked") {
      masquees.push({ measure: codeMesure(colonne, ANNEE_GROUPEE), cell: { state: "masked", threshold: cellule.threshold } });
    }
  };
  noter("epics", epics);
  noter("skipped_governance", passes);
  noter("truncated_history", tronques);
  noter("governance_median_days", mediane);
  noter("governance_p85_days", p85Jours);
  noter("governance_median_share", partMediane);
  noter("governance_p85_share", partP85);

  const mesure = (colonne: string, statistique: CelluleLue | null, taille: number): Mesure => {
    const m = mesureDeStatistique(statistique, epics, taille, seuilVue);
    if (m.state === "insufficient_sample") insuffisants.push(codeMesure(colonne, ANNEE_GROUPEE));
    return m;
  };
  const point: PointGouvernance = {
    quarter: ANNEE_GROUPEE,
    medianDays: mesure("governance_median_days", mediane, medianMin),
    p85Days: mesure("governance_p85_days", p85Jours, p85Min),
    medianShare: mesure("governance_median_share", partMediane, medianMin),
    p85Share: mesure("governance_p85_share", partP85, p85Min),
    epics: celluleOuMasquee(epics, seuilVue),
    skipped: celluleOuMasquee(passes, seuilVue),
    truncated: celluleOuMasquee(tronques, seuilVue),
  };

  // The three explanations have no measure in this change (design D7b): none is given a state it does not hold.
  const explications: ExplicationGouvernanceFiche[] = EXPLICATIONS_DE_GOUVERNANCE.map((name: CodeExplicationGouvernance) => ({
    name,
    state: "not_measurable",
    reason: "no_measure_available",
  }));

  const resultat = verdictGouvernance({
    epics,
    medianDays: mediane,
    p85Days: p85Jours,
    medianShare: partMediane,
    p85Share: partP85,
    daysMax: val("c2_governance_days_max"),
    shareMax: val("c2_governance_share_max"),
    medianMinItems: medianMin,
    p85MinItems: p85Min,
    mappingChangedInWindow: changee,
    mappingNotValidated: entree.mappingValidatedOn === null,
    explanations: explications,
  });

  // The share of the committed epics left out for a truncated history (design D5, D11): from visible cells only, never estimated.
  let part: PartEcartee;
  if (tronques !== null && epics !== null && passes !== null && tronques.state === "value" && epics.state === "value" && passes.state === "value") {
    const total = tronques.value + epics.value + passes.value;
    part = total === 0 ? { state: "no_data" } : { state: "value", value: (100 * tronques.value) / total };
  } else {
    const masquee = [tronques, epics, passes].find((x) => x !== null && x.state === "masked");
    const seuilMasque = masquee !== undefined && masquee !== null && masquee.state === "masked" ? masquee.threshold : seuilVue;
    part = seuilMasque === null ? { state: "no_data" } : { state: "masked", threshold: seuilMasque, reason: "masked" };
  }

  const couverture = celluleOuMasquee(epics, seuilVue);
  const maxDate = seuils.map((s) => s.fixedOn).reduce((a, b) => (a > b ? a : b));
  // The exclusions of the other sheets list quarters; this sheet reads one pooled year, so none is left out.
  return {
    verdict: resultat.verdict,
    verdictReasons: resultat.reasons,
    h1Reasons: resultat.h1Reasons,
    h5Reasons: [],
    explanations: explications,
    governance: {
      pooledYear: point,
      truncatedShare: part,
      reasons: resultat.governanceReasons,
    },
    attachmentSignal: "not_raised",
    attachmentSignalReasons: [],
    attachmentSignalShown: false,
    method: {
      method: METHODES[1],
      scope: { level: "product", id: "product" },
      period: { quarters: debuts.map(trimestreDe) },
      thresholds: seuils,
      thresholdsFixedOn: maxDate,
      dataDate: entree.dataDate,
      fingerprint: entree.empreinte,
      coverage: couverture,
      maskedCells: masquees,
      insufficientSamples: insuffisants,
      excluded: { median: [], p85: [], throughput: [] },
      limits: ["governance_sum_only", "entry_date_not_decision_date", "truncated_history_left_out", "thresholds_set_after_reading_real_values"],
      authorRole: ROLE_AUTEUR,
      version: 1,
      hypothesis: "h1_first_half",
    },
  };
}
