// The backlog size and age panel (mothra-slice-2, design D4): a table per team and quarter, the backlog line alone, and a bar
// chart of the ages at the last quarter shown. It computes nothing: it shows what the service sends. A zero or full share and count over a year
// arrive masked from the contract (spec 1ee188945), so the screen compares no value.
// NOT_FOUND is the panel closed on real data (R-1117, decision of the author, 27/12): it reads as a notice, never an error. Provisional:
// R-1123 reopens the panel and removes this branch and its message.
import { useQuery } from "@tanstack/react-query";
import { createElement as h, Fragment, useEffect, useRef, useState } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { BacklogAgeAnswer, BacklogCell, Cellule } from "@mothra/contract";

import { backlogQuery } from "../api/backlog.ts";
import type { BacklogReader } from "../api/backlog.ts";
import type { FiltresEcran } from "../api/filtres.ts";
import { cleErreur } from "../api/vue.ts";
import { CelluleDeTableau, CelluleInsuffisante, CelluleMasquee, CelluleSansDonnees } from "./Cellule.ts";
import { ErreurAvecReessai } from "./ErreurAvecReessai.ts";
import { lirePalette, lireStyle } from "./optionsGraphique.ts";
import { TableRegion } from "./TableRegion.ts";
import { libelleTrimestre } from "./trimestre.ts";
import { HYPOTHESE_DU_GENRE } from "../convictions.ts";

export const BACKLOG_SHARE_KEYS: Record<NonNullable<BacklogCell["shareState"]>, string> = {
  share_over_year_above_age_threshold: "tableau.backlog.shareState.share_over_year_above_age_threshold",
  share_over_year_not_above_age_threshold: "tableau.backlog.shareState.share_over_year_not_above_age_threshold",
  share_not_shown: "cellState.shareNotShown",
};

function AgeCell({ value }: { value: BacklogCell["ageMeanDays"] }): ReactElement {
  const intl = useIntl();
  if (value.state === "masked") return h(CelluleMasquee);
  if (value.state === "no_data") return h(CelluleSansDonnees);
  if (value.state === "insufficient_sample") return h(CelluleInsuffisante, {});
  return h("td", { className: "cellule cellule-valeur", "data-state": "value" }, intl.formatNumber(value.value, { maximumFractionDigits: 1 }));
}

function NotShownCell(): ReactElement {
  const intl = useIntl();
  return h("td", { className: "cellule cellule-masquee", "data-state": "masked" }, intl.formatMessage({ id: "cellState.shareNotShown" }));
}

function OverYearCell({ value }: { value: Cellule | undefined }): ReactElement {
  return value === undefined || value.state === "masked" ? h(NotShownCell) : h(CelluleDeTableau, { valeur: value });
}

function ShareCell({ cell }: { cell: BacklogCell }): ReactElement {
  const intl = useIntl();
  if (cell.shareState !== undefined && cell.shareState !== "share_not_shown") {
    return h("td", { className: "cellule" }, intl.formatMessage({ id: BACKLOG_SHARE_KEYS[cell.shareState] }));
  }
  const share = cell.sharePercent;
  if (share?.state === "no_data") return h(CelluleSansDonnees);
  if (share === undefined || share.state !== "value") return h(NotShownCell);
  return h("td", { className: "cellule cellule-valeur", "data-state": "value" }, intl.formatNumber(share.value, { maximumFractionDigits: 1 }));
}

interface Bars {
  categories: string[];
  mean: (number | null)[];
  median: (number | null)[];
}

function BarChart({ bars }: { bars: Bars }): ReactElement {
  const intl = useIntl();
  const container = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const names = [intl.formatMessage({ id: "tableau.backlog.column.ageMean" }), intl.formatMessage({ id: "tableau.backlog.column.ageMedian" })];
  const axisName = intl.formatMessage({ id: "tableau.axis.days" });
  const signature = JSON.stringify([bars, names, axisName]);
  useEffect(() => {
    const element = container.current;
    if (element === null) return undefined;
    let cancelled = false;
    let chart: ReturnType<typeof import("./echarts.ts").creerGraphique> | null = null;
    void import("./echarts.ts")
      .then(({ creerGraphique }) => {
        if (cancelled) return;
        const palette = lirePalette(document.documentElement);
        const style = lireStyle(document.documentElement);
        const text = { color: palette.text, fontFamily: style.fontFamily, fontSize: style.fontSize };
        chart = creerGraphique(element);
        chart.setOption({
          textStyle: text,
          color: [palette.leadSeries, palette.cycleSeries],
          legend: { data: names, textStyle: text },
          grid: { containLabel: true },
          xAxis: { type: "category", data: bars.categories, axisLabel: text },
          yAxis: { type: "value", min: 0, name: axisName, nameTextStyle: text, axisLabel: text, splitLine: { lineStyle: { color: palette.border } } },
          series: [bars.mean, bars.median].map((data, i) => ({
            type: "bar",
            name: names[i],
            data,
            // The value of each bar, written as in the table.
            label: { show: true, position: "top", ...text, formatter: ({ value }: { value: number }) => intl.formatNumber(value, { maximumFractionDigits: 1 }) },
          })),
        });
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
      chart?.dispose();
    };
  }, [signature]);
  // Nothing to draw: a sentence, never an empty frame (R-1108).
  if ([...bars.mean, ...bars.median].every((value) => value === null)) return h("p", { className: "chart-empty" }, intl.formatMessage({ id: "tableau.chart.empty" }));
  return h(
    Fragment,
    null,
    h("div", { className: "graphique", role: "img", "aria-label": intl.formatMessage({ id: "tableau.backlog.title" }), ref: container }),
    failed ? h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: cleErreur("INTERNAL") })) : null,
  );
}

const COLUMNS = ["tableau.backlog.column.team", "tableau.backlog.column.quarter", "tableau.backlog.column.line", "tableau.backlog.column.items", "tableau.backlog.column.ageMean", "tableau.backlog.column.ageMedian", "tableau.backlog.column.overYear", "tableau.backlog.column.share"];

function View({ answer }: { answer: BacklogAgeAnswer }): ReactElement {
  const intl = useIntl();
  const quarterLabel = (raw: string) => libelleTrimestre(raw, (id, values) => intl.formatMessage({ id }, values));
  // The complete answer holds counts; the reduced one (real data) does not, and its columns are left out.
  const reduced = answer.teams.some((t) => t.points.some((p) => p.backlog.items === undefined && p.backlog.shareState !== undefined));
  const columns = reduced ? COLUMNS.filter((c) => c !== "tableau.backlog.column.items" && c !== "tableau.backlog.column.overYear") : COLUMNS;
  const rows = answer.teams.flatMap((team) =>
    team.points.flatMap((point) =>
      (["backlog"] as const).flatMap((line) => {
        const cell = point[line];
        return [
          h(
            "tr",
            { key: `${team.teamId}:${point.quarter}:${line}` },
            h("th", { scope: "row" }, team.team ?? team.teamId),
            h("td", { className: "cellule" }, quarterLabel(point.quarter)),
            h("td", { className: "cellule" }, intl.formatMessage({ id: "tableau.backlog.line.backlog" })),
            reduced ? null : cell.items === undefined ? h(CelluleMasquee) : h(CelluleDeTableau, { valeur: cell.items }),
            h(AgeCell, { value: cell.ageMeanDays }),
            h(AgeCell, { value: cell.ageMedianDays }),
            reduced ? null : h(OverYearCell, { value: cell.itemsOverYear }),
            h(ShareCell, { cell }),
          ),
        ];
      }),
    ),
  );
  const last = (t: BacklogAgeAnswer["teams"][number]) => t.points.at(-1)?.backlog;
  const value = (p: BacklogCell["ageMeanDays"] | undefined) => (p?.state === "value" ? p.value : null);
  const bars: Bars = {
    categories: answer.teams.map((t) => t.team ?? t.teamId),
    mean: answer.teams.map((t) => value(last(t)?.ageMeanDays)),
    median: answer.teams.map((t) => value(last(t)?.ageMedianDays)),
  };
  return h(
    Fragment,
    null,
    // The wide table scrolls in its own container, reached by the keyboard, so the page never scrolls sideways (WCAG 1.4.10).
    h(
      TableRegion,
      { label: intl.formatMessage({ id: "table.region" }) },
      h("table", { className: "tableau" }, h("thead", null, h("tr", null, columns.map((key) => h("th", { key, scope: "col" }, intl.formatMessage({ id: key }))))), h("tbody", null, rows)),
    ),
    h(BarChart, { bars }),
  );
}

export function BacklogPanel({ read, filters }: { read: BacklogReader; filters: FiltresEcran }): ReactElement {
  const intl = useIntl();
  const query = useQuery(backlogQuery(filters, read));
  const code = query.error !== null && typeof query.error === "object" && "code" in query.error ? String(query.error.code) : "INTERNAL";
  return h(
    "section",
    { className: "panneau", "data-panel": "backlog_h2" },
    h("h3", null, intl.formatMessage({ id: "tableau.backlog.title" })),
    // The hypothesis line of the other panels (spec "The backlog size and age panel serves hypothesis 2"), shown once the panel is read.
    query.data !== undefined
      ? h("p", { className: "tableau-hypothese", "data-hypothesis": HYPOTHESE_DU_GENRE.backlog_h2 }, intl.formatMessage({ id: "tableau.hypothesis.h2" }))
      : null,
    query.data !== undefined
      ? h(View, { answer: query.data })
      : query.isError && code === "NOT_FOUND"
        ? h("p", { role: "status" }, intl.formatMessage({ id: "tableau.backlog.unavailable" }))
        : query.isError
          ? h(ErreurAvecReessai, { code, reessayer: () => void query.refetch() })
          : h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" })),
  );
}
