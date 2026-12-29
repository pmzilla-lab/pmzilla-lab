// The reading face of a WIP-age sheet (conviction C, change mothra-conviction-wip-age, task 7.2; design D8, D10, D11): the statement, the verdict badge in
// its four states with the limit `correlation_not_causation` next to it, the reasons, reading 1 (started, finished and abandoned items per week, the net flow
// and its running total, as the contract served them), reading 2 when the body carries it, the five competing explanations with their state and reason, the
// limits and the method face. It shows the body the service answered, masked cells included: it computes no count, no age, no statistic, no state and no
// verdict, and it holds no team, person, key or name (the body holds none).
// Replaces: nothing. Removal: permanent while the kind `wip_age` is served.
import { createElement as h, Fragment, useId, useState } from "react";
import type { ReactElement, ReactNode } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import type { Cellule, CorpsAgeTravailEnCours } from "@mothra/contract";

import type { Droits } from "../api/comptes.ts";
import type { EtatFiche, TexteLibre } from "../api/fiche.ts";
import { CLES_CONVICTION } from "../convictions.ts";
import { GabaritFiche } from "../gabarits/GabaritFiche.ts";
import { longDate, shortDate } from "../i18n/dates.ts";
import { TokenBadge } from "./BadgeVerdict.ts";
import { explanationStateKey } from "./Fiche.ts";
import { WrittenConclusion } from "./FicheConviction.ts";
import { MaskedVerdictNote } from "./MaskedVerdictNote.ts";
import { StatutFiche } from "./StatutFiche.ts";
import { TableRegion } from "./TableRegion.ts";
import { ThresholdMention } from "./ThresholdMention.ts";
import { TitreSection } from "./TitreSection.ts";

// The body as it is served: the body of the contract, the identity and the state of the sheet, the dataset code.
// The verdict may also be `masked`, set by the service when masking alone keeps one from being given (masking-optional D16).
export type FicheAgeTravailServie = Omit<CorpsAgeTravailEnCours, "verdict"> & { verdict: CorpsAgeTravailEnCours["verdict"] | "masked"; id: string; state: EtatFiche; publishedOn?: string; dataset?: string; effect?: TexteLibre };

export interface PropsFicheAgeTravail {
  fiche: FicheAgeTravailServie;
  // The method face starts closed; the argument is for tests and for a screen that opens it directly.
  methodeOuverte?: boolean;
  // The right function of the caller: it decides the link to the masking setting.
  droits?: Droits;
}

// Every catalogue key is written in full, so that the catalogue test finds it; a code with no entry has the fallback key, never the raw code.
export const VERDICTS: Record<string, { key: string; className: string; token: string }> = {
  supported: { key: "fiche.wip.verdict.supported", className: "badge badge-confirmee", token: "verdict-confirmed" },
  contradicted: { key: "fiche.wip.verdict.contradicted", className: "badge badge-refutee", token: "verdict-refuted" },
  inconclusive: { key: "fiche.wip.verdict.inconclusive", className: "badge badge-non-tranchee", token: "verdict-not-settled" },
  insufficient_data: { key: "fiche.wip.verdict.insufficient_data", className: "badge badge-insuffisante", token: "state-insufficient" },
  masked: { key: "conviction.badge.masked", className: "badge badge-masquee", token: "state-masked" },
};
const MOTIFS: Record<string, string> = {
  masked_totals: "fiche.wip.reason.masked_totals",
  insufficient_sample: "fiche.wip.reason.insufficient_sample",
  start_coverage_too_low: "fiche.wip.reason.start_coverage_too_low",
  definition_changed_in_window: "fiche.wip.reason.definition_changed_in_window",
  inflow_ratio_neutral: "fiche.wip.reason.inflow_ratio_neutral",
  statistic_under_floor: "fiche.wip.reason.statistic_under_floor",
  no_measure_available: "fiche.wip.reason.no_measure_available",
  no_person_data: "fiche.wip.reason.no_person_data",
};
const EXPLICATIONS: Record<string, string> = {
  dormant_items_inflate_wip: "fiche.wip.explanation.dormant_items_inflate_wip",
  waiting_not_working: "fiche.wip.explanation.waiting_not_working",
  larger_items_started: "fiche.wip.explanation.larger_items_started",
  capacity_change: "fiche.wip.explanation.capacity_change",
  seasonal_dip: "fiche.wip.explanation.seasonal_dip",
};
const STATE_PILLS: Record<string, string> = {
  ruled_out: "pastille pastille-ecartee",
  not_ruled_out: "pastille pastille-non-ecartee",
  not_measurable: "pastille pastille-non-mesurable",
};
const LIMITES: Record<string, string> = {
  correlation_not_causation: "fiche.limit.correlation_not_causation",
  start_unknown_left_out: "fiche.wip.limit.start_unknown_left_out",
  dormant_shown_apart: "fiche.wip.limit.dormant_shown_apart",
  history_truncated: "fiche.wip.limit.history_truncated",
};
const SEUILS: Record<string, string> = {
  wip_inflow_ratio_min: "fiche.wip.threshold.wip_inflow_ratio_min",
  wip_inflow_ratio_balance_max: "fiche.wip.threshold.wip_inflow_ratio_balance_max",
  wip_age_rise_min: "fiche.wip.threshold.wip_age_rise_min",
  wip_age_month_ends_min: "fiche.wip.threshold.wip_age_month_ends_min",
  wip_age_trend_rank_min: "fiche.wip.threshold.wip_age_trend_rank_min",
  sample_p85_min_items: "fiche.wip.threshold.sample_p85_min_items",
  wip_start_coverage_min: "fiche.wip.threshold.wip_start_coverage_min",
};

function libelle(intl: IntlShape, table: Record<string, string>, code: string, repli: string): string {
  return intl.formatMessage({ id: Object.hasOwn(table, code) ? table[code] : repli });
}

// A cell of the body: its value, the masked word or "no data"; nothing is estimated.
function Valeur({ cellule }: { cellule: Cellule }): ReactElement {
  const intl = useIntl();
  if (cellule.state === "no_data") return h("span", { className: "mesure-non-comparable", "data-state": "no_data" }, intl.formatMessage({ id: "cellState.noData" }));
  return cellule.state === "value"
    ? h("span", { className: "mesure-valeur", "data-state": "value" }, intl.formatNumber(cellule.value))
    : h("span", { className: "mesure-masquee", "data-state": "masked" }, intl.formatMessage({ id: "cellState.masked" }));
}

function Lecture1({ fiche }: { fiche: FicheAgeTravailServie }): ReactElement {
  const intl = useIntl();
  const colonne = (cle: string): ReactElement => h("th", { scope: "col" }, cle);
  const annee = fiche.inflowOutflow.pooledYear;
  return h(
    TableRegion,
    { label: intl.formatMessage({ id: "fiche.wip.reading.wip_inflow_outflow" }) },
    h(
    "table",
    { className: "tableau-lecture", "data-lecture": "wip_inflow_outflow" },
    h("caption", null, intl.formatMessage({ id: "fiche.wip.reading.wip_inflow_outflow" })),
    h(
      "thead",
      null,
      h(
        "tr",
        null,
        colonne(intl.formatMessage({ id: "fiche.wip.col.week" })),
        colonne(intl.formatMessage({ id: "fiche.wip.col.started" })),
        colonne(intl.formatMessage({ id: "fiche.wip.col.finished" })),
        colonne(intl.formatMessage({ id: "fiche.wip.col.abandoned" })),
        colonne(intl.formatMessage({ id: "fiche.wip.col.net_flow" })),
        colonne(intl.formatMessage({ id: "fiche.wip.col.running_sum" })),
      ),
    ),
    h(
      "tbody",
      null,
      fiche.inflowOutflow.weeks.map((semaine) =>
        h(
          "tr",
          { key: semaine.week, "data-semaine": semaine.week },
          h("th", { scope: "row" }, semaine.week),
          h("td", null, h(Valeur, { cellule: semaine.started })),
          h("td", null, h(Valeur, { cellule: semaine.finished })),
          h("td", null, h(Valeur, { cellule: semaine.abandoned })),
          h("td", null, h(Valeur, { cellule: semaine.netFlow })),
          h("td", null, h(Valeur, { cellule: semaine.runningSum })),
        ),
      ),
      h(
        "tr",
        { key: "pooled_year", "data-semaine": "pooled_year" },
        h("th", { scope: "row" }, intl.formatMessage({ id: "fiche.wip.pooled_year" })),
        h("td", null, h(Valeur, { cellule: annee.started })),
        h("td", null, h(Valeur, { cellule: annee.finished })),
        h("td", null, h(Valeur, { cellule: annee.abandoned })),
        h("td", null),
        h("td", null),
      ),
    ),
    ),
  );
}

// The columns of reading 2, in the order shown: the catalogue key and the field of a month end.
const MONTH_END_COLUMNS = [
  ["fiche.wip.col.wip", "wip"],
  ["fiche.wip.atypical", "atypical"],
  ["fiche.wip.col.dormant", "dormant"],
  ["fiche.wip.col.start_unknown", "startUnknown"],
  ["fiche.wip.col.defects", "defectsWip"],
  ["fiche.wip.col.median_age", "medianAge"],
  ["fiche.wip.col.p85_age", "p85Age"],
  ["fiche.wip.col.median_age_without_atypical", "medianAgeWithoutAtypical"],
] as const;
const STATISTICS = ["medianAge", "p85Age", "medianAgeWithoutAtypical"] as const;

// Whether a statistic of a month end has no data because of the minimum of items. A masked cell never counts. The median without the atypical items
// also has no data when the reference P85 is not given; the atypical count of the same row has none then, and that cause is not this one.
function isUnderFloor(fin: FicheAgeTravailServie["ageSnapshot"]["monthEnds"][number]): boolean {
  return STATISTICS.some((field) => fin[field].state === "no_data" && (field !== "medianAgeWithoutAtypical" || fin.atypical.state !== "no_data"));
}

// Reading 2: drawn only when the body carries month ends.
function Lecture2({ fiche }: { fiche: FicheAgeTravailServie }): ReactElement | null {
  const intl = useIntl();
  const fins = fiche.ageSnapshot.monthEnds;
  if (fins.length === 0) return null;
  const reference = fiche.ageSnapshot.referenceP85;
  const underFloor = fins.some(isUnderFloor);
  return h(
    Fragment,
    null,
    h(
      TableRegion,
      { label: intl.formatMessage({ id: "fiche.wip.reading.wip_age_snapshot" }) },
      h(
        "table",
        { className: "tableau-lecture", "data-lecture": "wip_age_snapshot" },
        h("caption", null, intl.formatMessage({ id: "fiche.wip.reading.wip_age_snapshot" })),
        h(
          "thead",
          null,
          h(
            "tr",
            null,
            h("th", { scope: "col" }, intl.formatMessage({ id: "fiche.wip.col.month_end" })),
            MONTH_END_COLUMNS.map(([key, field]) => h("th", { key: field, scope: "col" }, intl.formatMessage({ id: key }))),
          ),
        ),
        h(
          "tbody",
          null,
          fins.map((fin) =>
            h(
              "tr",
              { key: fin.monthEnd },
              h("th", { scope: "row" }, shortDate(intl, fin.monthEnd)),
              MONTH_END_COLUMNS.map(([, field]) => h("td", { key: field }, h(Valeur, { cellule: fin[field] }))),
            ),
          ),
        ),
      ),
    ),
    reference !== undefined && reference.state === "value"
      ? h("p", { className: "fiche-note" }, intl.formatMessage({ id: "fiche.wip.reference_p85" }, { value: intl.formatNumber(reference.value) }))
      : null,
    underFloor ? h("p", { className: "fiche-note" }, intl.formatMessage({ id: "fiche.wip.reason.statistic_under_floor" })) : null,
  );
}

export function FicheAgeTravail({ fiche, methodeOuverte = false, droits }: PropsFicheAgeTravail): ReactElement {
  const intl = useIntl();
  const idMethode = useId();
  const [ouverte, setOuverte] = useState(methodeOuverte);
  const verdict = Object.hasOwn(VERDICTS, fiche.verdict) ? VERDICTS[fiche.verdict] : { key: "fiche.verdict.unknown", className: "badge badge-insuffisante", token: "state-insufficient" };
  // The reasons of the verdict, then one line per explanation that blocks it, named with its reason, as the body gives them (nothing is derived here).
  const reasonLabel = (reason: string): string => libelle(intl, MOTIFS, reason, "fiche.reason.unknown");
  const reasonLines = [
    ...fiche.reasons.map((reason) => ({ key: reason, reason, text: reasonLabel(reason) })),
    ...fiche.explanationReasons.map(({ explanation, reason }) => ({
      key: explanation,
      reason,
      text: intl.formatMessage(
        { id: "fiche.wip.blocking_explanation" },
        { explanation: libelle(intl, EXPLICATIONS, explanation, "fiche.explanation.unknown"), reason: reasonLabel(reason) },
      ),
    })),
  ];

  const badge: ReactNode = h(
    Fragment,
    null,
    h(TokenBadge, { className: verdict.className, state: fiche.verdict, token: verdict.token, label: intl.formatMessage({ id: verdict.key }) }),
    h("span", { className: "verdict-calcule" }, intl.formatMessage({ id: "fiche.verdict.computed" })),
    // The limit goes next to the verdict, whatever the verdict (spec "Verdict shown as a correlation").
    h("span", { className: "fiche-limite-verdict", "data-limite": "correlation_not_causation" }, intl.formatMessage({ id: "fiche.limit.correlation_not_causation" })),
    // The mark of the product level: this sheet is attributed to no team.
    h("span", { className: "fiche-niveau", "data-niveau": "product_level" }, intl.formatMessage({ id: "fiche.mention.product_level" })),
    reasonLines.map((line) => h("p", { key: line.key, className: "fiche-raison", "data-raison": line.reason }, line.text)),
    fiche.verdict === "masked" ? h(MaskedVerdictNote, { droits }) : null,
  );

  const preuve = h(Fragment, null, h("p", { className: "preuve-periode" }, intl.formatMessage({ id: "fiche.wip.data_date" }, { date: longDate(intl, fiche.dataDate) })), h(Lecture1, { fiche }), h(Lecture2, { fiche }));

  const explications = h(
    Fragment,
    null,
    h(
      "section",
      { className: "explications-concurrentes" },
      h(TitreSection, { classe: "explications-titre" }, intl.formatMessage({ id: "fiche.explanations.title" })),
      h("p", { className: "explications-intro" }, intl.formatMessage({ id: "conviction.explanations.intro" })),
      h(
        "ul",
        { className: "explications-liste" },
        fiche.explanations.map((explication) => {
          const pill = Object.hasOwn(STATE_PILLS, explication.state) ? STATE_PILLS[explication.state] : "pastille pastille-neutre";
          return h(
            "li",
            { key: explication.name, className: "explication-ligne", "data-explication": explication.name, "data-etat-explication": explication.state },
            h("span", { className: "explication-nom" }, libelle(intl, EXPLICATIONS, explication.name, "fiche.explanation.unknown")),
            h("span", { className: pill, "data-etat": explication.state }, intl.formatMessage({ id: explanationStateKey(explication.state, explication.reason) })),
            h(
              "span",
              { className: "explication-motif" },
              h("span", { className: "fiche-motif" }, intl.formatMessage({ id: "fiche.reason.line" }, { reason: libelle(intl, MOTIFS, explication.reason, "fiche.reason.unknown") })),
            ),
          );
        }),
      ),
    ),
    h(
      "section",
      { className: "fiche-limites", "data-bloc": "limites" },
      h(TitreSection, { classe: "encart-titre" }, intl.formatMessage({ id: "fiche.method.limits" })),
      h("ul", null, fiche.limits.map((code) => h("li", { key: code, "data-limite": code }, libelle(intl, LIMITES, code, "fiche.limit.unknown")))),
    ),
    h(
      "button",
      { type: "button", className: "fiche-bouton", "aria-expanded": ouverte, "aria-controls": ouverte ? idMethode : undefined, onClick: () => setOuverte(!ouverte) },
      intl.formatMessage({ id: ouverte ? "fiche.method.hide" : "fiche.method.show" }),
    ),
    ouverte
      ? h(
          "section",
          { className: "fiche-methode", id: idMethode },
          h(TitreSection, { classe: "encart-titre" }, intl.formatMessage({ id: "fiche.method.title" })),
          h("h3", null, intl.formatMessage({ id: "fiche.wip.method.thresholds" })),
          h(
            "ul",
            null,
            fiche.thresholds.map((seuil) =>
              Object.hasOwn(SEUILS, seuil.code) ? h("li", { key: seuil.code, "data-seuil": seuil.code }, intl.formatMessage({ id: SEUILS[seuil.code] }, { value: intl.formatNumber(seuil.value) }), h(ThresholdMention, { threshold: seuil })) : null,
            ),
          ),
        )
      : null,
  );

  return h(GabaritFiche, {
    enonce: CLES_CONVICTION.wip_age.enonce,
    badge: h(Fragment, null, badge),
    statut: h(StatutFiche, { etat: fiche.state, publieLe: fiche.publishedOn }),
    conclusion: h(WrittenConclusion, { effect: fiche.effect }),
    etat: fiche.verdict,
    preuve,
    explications,
  });
}
