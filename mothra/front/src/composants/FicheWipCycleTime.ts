// The reading face of a WIP-cycle-time sheet (change mothra-conviction-wip-cycle-time, task 5.2; design D3, D7, D8): the statement, the verdict badge with the
// limit `correlation_not_causation` next to it, the hypothesis and its criterion, the month ends with the count of finished items beside each median and P85,
// the six explanations, the limits and the method face. It shows the body the service answered, masked cells included: it computes nothing, and it holds no
// team, person, key or name.
// Replaces: nothing. Removal: permanent while the kind `wip_cycle_time` is served.
import { createElement as h, Fragment, useId, useState } from "react";
import type { ReactElement, ReactNode } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import type { WipCycleTimeBody, WipCycleTimeMonth } from "@mothra/contract";

import type { Droits } from "../api/comptes.ts";
import type { EtatFiche, ReponseFiche, TexteLibre } from "../api/fiche.ts";
import { CLES_CONVICTION } from "../convictions.ts";
import { GabaritFiche } from "../gabarits/GabaritFiche.ts";
import { longDate, shortDate } from "../i18n/dates.ts";
import { TokenBadge } from "./BadgeVerdict.ts";
import { explanationStateKey } from "./Fiche.ts";
import { BlocHypothese, WrittenConclusion } from "./FicheConviction.ts";
import { MaskedVerdictNote } from "./MaskedVerdictNote.ts";
import { StatutFiche } from "./StatutFiche.ts";
import { TableRegion } from "./TableRegion.ts";
import { ThresholdMention } from "./ThresholdMention.ts";
import { TitreSection } from "./TitreSection.ts";

// The body as it is served: the body of the contract, the identity and the state of the sheet, the dataset code.
// The verdict may also be `masked`, set by the service when masking alone keeps one from being given (masking-optional D16).
export type ServedWipCycleTimeSheet = Omit<WipCycleTimeBody, "verdict"> & { verdict: WipCycleTimeBody["verdict"] | "masked"; id: string; state: EtatFiche; publishedOn?: string; dataset?: string; effect?: TexteLibre };

export interface FicheWipCycleTimeProps {
  fiche: ServedWipCycleTimeSheet;
  // The method face starts closed; the argument is for tests and for a screen that opens it directly.
  methodeOuverte?: boolean;
  // The right function of the caller: it decides the link to the masking setting.
  droits?: Droits;
}

// Every catalogue key is written in full, so that the catalogue test finds it; a code with no entry has the fallback key, never the raw code.
export const VERDICTS: Record<string, { key: string; className: string; token: string }> = {
  supported: { key: "fiche.wip_cycle.verdict.supported", className: "badge badge-confirmee", token: "verdict-confirmed" },
  contradicted: { key: "fiche.wip_cycle.verdict.contradicted", className: "badge badge-refutee", token: "verdict-refuted" },
  inconclusive: { key: "fiche.wip_cycle.verdict.inconclusive", className: "badge badge-non-tranchee", token: "verdict-not-settled" },
  insufficient_data: { key: "fiche.wip_cycle.verdict.insufficient_data", className: "badge badge-insuffisante", token: "state-insufficient" },
  masked: { key: "conviction.badge.masked", className: "badge badge-masquee", token: "state-masked" },
};
const REASONS: Record<string, string> = {
  masked_totals: "fiche.wip_cycle.reason.masked_totals",
  insufficient_sample: "fiche.wip_cycle.reason.insufficient_sample",
  start_coverage_too_low: "fiche.wip_cycle.reason.start_coverage_too_low",
  definition_changed_in_window: "fiche.wip_cycle.reason.definition_changed_in_window",
  wip_spread_too_narrow: "fiche.wip_cycle.reason.wip_spread_too_narrow",
  rank_neutral: "fiche.wip_cycle.reason.rank_neutral",
  no_measure_available: "fiche.wip_cycle.reason.no_measure_available",
  no_person_data: "fiche.wip_cycle.reason.no_person_data",
};
const EXPLANATIONS: Record<string, string> = {
  shared_time_trend: "fiche.wip_cycle.explanation.shared_time_trend",
  reverse_direction: "fiche.wip_cycle.explanation.reverse_direction",
  larger_items_started: "fiche.wip_cycle.explanation.larger_items_started",
  dormant_items_inflate_wip: "fiche.wip_cycle.explanation.dormant_items_inflate_wip",
  seasonal_dip: "fiche.wip_cycle.explanation.seasonal_dip",
  capacity_change: "fiche.wip_cycle.explanation.capacity_change",
};
const THRESHOLDS: Record<string, string> = {
  wip_cycle_rank_min: "fiche.threshold.wip_cycle_rank_min",
  wip_cycle_rank_null_max: "fiche.threshold.wip_cycle_rank_null_max",
  wip_level_spread_min: "fiche.threshold.wip_level_spread_min",
  wip_cycle_pairs_min: "fiche.threshold.wip_cycle_pairs_min",
  wip_start_coverage_min: "fiche.threshold.wip_start_coverage_min",
};
const LIMITS: Record<string, string> = {
  correlation_not_causation: "fiche.limit.correlation_not_causation",
  start_unknown_left_out: "fiche.wip_cycle.limit.start_unknown_left_out",
};

function label(intl: IntlShape, table: Record<string, string>, code: string, fallback: string): string {
  return intl.formatMessage({ id: Object.hasOwn(table, code) ? table[code] : fallback });
}

// A cell of the body: its value, the masked word, or the words of a statistic on too few items; nothing is estimated.
function Value({ cell }: { cell: WipCycleTimeMonth["finished"] }): ReactElement {
  const intl = useIntl();
  if (cell.state === "no_data") return h("span", { className: "mesure-non-comparable", "data-state": "no_data" }, intl.formatMessage({ id: "fiche.wip_cycle.statistic_under_floor" }));
  return cell.state === "value"
    ? h("span", { className: "mesure-valeur", "data-state": "value" }, intl.formatNumber(cell.value))
    : h("span", { className: "mesure-masquee", "data-state": "masked" }, intl.formatMessage({ id: "cellState.masked" }));
}

const COLUMNS = [
  ["fiche.wip_cycle.col.wip", "wip"],
  ["fiche.wip_cycle.col.finished", "finished"],
  ["fiche.wip_cycle.col.median", "medianCycle"],
  ["fiche.wip_cycle.col.p85", "p85Cycle"],
] as const;

function Months({ fiche }: { fiche: ServedWipCycleTimeSheet }): ReactElement {
  const intl = useIntl();
  const caption = intl.formatMessage({ id: "fiche.wip_cycle.reading.wip_cycle_time_pairs" });
  return h(
    Fragment,
    null,
    h(
      TableRegion,
      { label: caption },
      h(
        "table",
        { className: "tableau-lecture", "data-lecture": "wip_cycle_time_pairs" },
        h("caption", null, caption),
        h(
          "thead",
          null,
          h(
            "tr",
            null,
            h("th", { scope: "col" }, intl.formatMessage({ id: "fiche.wip_cycle.col.month_end" })),
            COLUMNS.map(([key, field]) => h("th", { key: field, scope: "col" }, intl.formatMessage({ id: key }))),
          ),
        ),
        h(
          "tbody",
          null,
          fiche.months.map((month, index) =>
            h(
              "tr",
              { key: month.monthEnd },
              h("th", { scope: "row" }, shortDate(intl, month.monthEnd)),
              // The first month end may be incomplete (retention, design "Declared limits"): only its work in progress, the W of the first pair, is shown.
              COLUMNS.map(([, field]) =>
                h(
                  "td",
                  { key: field },
                  index === 0 && field !== "wip"
                    ? h("span", { className: "mesure-non-comparable", "data-state": "not_shown" }, intl.formatMessage({ id: "fiche.wip_cycle.first_month_not_shown" }))
                    : h(Value, { cell: month[field] }),
                ),
              ),
            ),
          ),
        ),
      ),
    ),
    h("p", { className: "fiche-note" }, intl.formatMessage({ id: "fiche.wip_cycle.pairs_left_out" }, { count: intl.formatNumber(fiche.masked_pairs_left_out) })),
  );
}

export function FicheWipCycleTime({ fiche, methodeOuverte = false, droits }: FicheWipCycleTimeProps): ReactElement {
  const intl = useIntl();
  const methodId = useId();
  const [open, setOpen] = useState(methodeOuverte);
  const verdict = Object.hasOwn(VERDICTS, fiche.verdict) ? VERDICTS[fiche.verdict] : { key: "fiche.verdict.unknown", className: "badge badge-insuffisante", token: "state-insufficient" };

  const badge: ReactNode = h(
    Fragment,
    null,
    h(TokenBadge, { className: verdict.className, state: fiche.verdict, token: verdict.token, label: intl.formatMessage({ id: verdict.key }) }),
    h("span", { className: "verdict-calcule" }, intl.formatMessage({ id: "fiche.verdict.computed" })),
    // The limit goes next to the verdict, whatever the verdict.
    h("span", { className: "fiche-limite-verdict", "data-limite": "correlation_not_causation" }, intl.formatMessage({ id: "fiche.limit.correlation_not_causation" })),
    // The mark of the product level: this sheet is attributed to no team.
    h("span", { className: "fiche-niveau", "data-niveau": "product_level" }, intl.formatMessage({ id: "fiche.mention.product_level" })),
    fiche.reasons.map((reason) =>
      h("p", { key: reason, className: "fiche-raison", "data-raison": reason }, label(intl, Object.hasOwn(EXPLANATIONS, reason) ? EXPLANATIONS : REASONS, reason, "fiche.reason.unknown")),
    ),
    fiche.verdict === "masked" ? h(MaskedVerdictNote, { droits }) : null,
  );

  const preuve = h(
    Fragment,
    null,
    h("p", { className: "preuve-periode" }, intl.formatMessage({ id: "fiche.wip_cycle.data_date" }, { date: longDate(intl, fiche.dataDate) })),
    h(Months, { fiche }),
  );

  const explanations = h(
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
        fiche.explanations.map((explanation) =>
          h(
            "li",
            { key: explanation.code, className: "explication-ligne", "data-explication": explanation.code, "data-etat-explication": explanation.state },
            h("span", { className: "explication-nom" }, label(intl, EXPLANATIONS, explanation.code, "fiche.explanation.unknown")),
            h("span", { className: "pastille pastille-non-mesurable", "data-etat": explanation.state }, intl.formatMessage({ id: explanationStateKey(explanation.state, explanation.reason) })),
            h(
              "span",
              { className: "explication-motif" },
              h("span", { className: "fiche-motif" }, intl.formatMessage({ id: "fiche.reason.line" }, { reason: label(intl, REASONS, explanation.reason, "fiche.reason.unknown") })),
            ),
          ),
        ),
      ),
    ),
    h(
      "section",
      { className: "fiche-limites", "data-bloc": "limites" },
      h(TitreSection, { classe: "encart-titre" }, intl.formatMessage({ id: "fiche.method.limits" })),
      h("ul", null, fiche.limits.map((code) => h("li", { key: code, "data-limite": code }, label(intl, LIMITS, code, "fiche.limit.unknown")))),
    ),
    h(
      "button",
      { type: "button", className: "fiche-bouton", "aria-expanded": open, "aria-controls": open ? methodId : undefined, onClick: () => setOpen(!open) },
      intl.formatMessage({ id: open ? "fiche.method.hide" : "fiche.method.show" }),
    ),
    open
      ? h(
          "section",
          { className: "fiche-methode", id: methodId },
          h(TitreSection, { classe: "encart-titre" }, intl.formatMessage({ id: "fiche.method.title" })),
          h("h3", null, intl.formatMessage({ id: "fiche.wip_cycle.method.thresholds" })),
          h(
            "ul",
            null,
            fiche.thresholds.map((threshold) =>
              Object.hasOwn(THRESHOLDS, threshold.code)
                ? h("li", { key: threshold.code, "data-seuil": threshold.code }, intl.formatMessage({ id: THRESHOLDS[threshold.code] }), " : ", intl.formatNumber(threshold.value), h(ThresholdMention, { threshold }))
                : null,
            ),
          ),
        )
      : null,
  );

  return h(GabaritFiche, {
    enonce: CLES_CONVICTION.wip_cycle_time.enonce,
    badge: h(Fragment, null, badge),
    statut: h(StatutFiche, { etat: fiche.state, publieLe: fiche.publishedOn }),
    conclusion: h(WrittenConclusion, { effect: fiche.effect }),
    hypothese: h(BlocHypothese, { fiche: fiche as unknown as ReponseFiche, genre: "wip_cycle_time" }),
    etat: fiche.verdict,
    preuve,
    explications: explanations,
  });
}
