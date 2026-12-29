// The figures of a sheet of hypothesis 2 (mothra-slice-2, D5), as the service sends them. A zero or full share and count over a year arrive
// masked from the contract: the screen shows the neutral text for a masked cell and compares no value.
import { createElement as h } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { BacklogFigures as Figures } from "@mothra/contract";

import { libelleTrimestre } from "./trimestre.ts";

const SIZE_KEYS: Record<NonNullable<Figures["sizeState"]>, string> = {
  backlog_size_above_threshold: "tableau.backlog.sizeState.backlog_size_above_threshold",
  backlog_size_not_above_threshold: "tableau.backlog.sizeState.backlog_size_not_above_threshold",
  backlog_size_masked: "tableau.backlog.sizeState.backlog_size_masked",
};
const SHARE_KEYS: Record<NonNullable<Figures["shareState"]>, string> = {
  share_over_year_above_age_threshold: "tableau.backlog.shareState.share_over_year_above_age_threshold",
  share_over_year_not_above_age_threshold: "tableau.backlog.shareState.share_over_year_not_above_age_threshold",
  share_not_shown: "cellState.shareNotShown",
};

const ABSENT_KEYS = { masked: "cellState.masked", no_data: "cellState.noData", insufficient_sample: "state.insufficient_sample" } as const;

// Exported under the name the screens use; the declaration has a name of its own, the contract already exporting the type `BacklogFigures`.
export { BacklogFigureList as BacklogFigures };

function BacklogFigureList({ figures }: { figures: Figures }): ReactElement {
  const intl = useIntl();
  // A figure without a value says why: nothing there, too few items to measure, or hidden by masking. Never one for another.
  const absent = (state: Exclude<Figures["ageMeanDays"]["state"], "value">): string => intl.formatMessage({ id: ABSENT_KEYS[state] });
  const age = (value: Figures["ageMeanDays"]): string =>
    value.state === "value" ? intl.formatNumber(value.value, { maximumFractionDigits: 1 }) : absent(value.state);
  const count = (cell: NonNullable<Figures["items"]>): string => (cell.state === "value" ? intl.formatNumber(cell.value) : absent(cell.state));
  const hidden = intl.formatMessage({ id: "cellState.shareNotShown" });
  // The count and share over a year: a masked one, or one the answer leaves out, keeps the neutral text.
  const overAge = (figure: Figures["itemsOverYear"] | Figures["sharePercent"]): string => {
    if (figure?.state === "value") return intl.formatNumber(figure.value, { maximumFractionDigits: 1 });
    return figure?.state === "no_data" ? absent(figure.state) : hidden;
  };
  const lines: Array<[string, string]> = [
    ["fiche.backlog.quarter", libelleTrimestre(figures.quarter, (id, values) => intl.formatMessage({ id }, values))],
    ["tableau.backlog.column.ageMean", age(figures.ageMeanDays)],
    ["tableau.backlog.column.ageMedian", age(figures.ageMedianDays)],
  ];
  if (figures.items !== undefined) lines.push(["tableau.backlog.column.items", count(figures.items)]);
  if (figures.sizeState !== undefined) lines.push(["tableau.backlog.column.items", intl.formatMessage({ id: SIZE_KEYS[figures.sizeState] })]);
  if (figures.shareState !== undefined) {
    lines.push(["tableau.backlog.column.share", intl.formatMessage({ id: SHARE_KEYS[figures.shareState] })]);
  } else {
    lines.push(["tableau.backlog.column.overYear", overAge(figures.itemsOverYear)]);
    lines.push(["tableau.backlog.column.share", overAge(figures.sharePercent)]);
  }
  return h(
    "section",
    { className: "fiche-backlog" },
    h("h3", null, intl.formatMessage({ id: "fiche.backlog.title" })),
    h("dl", null, lines.map(([key, value], i) => h("div", { key: i }, h("dt", null, intl.formatMessage({ id: key })), h("dd", null, value)))),
  );
}
