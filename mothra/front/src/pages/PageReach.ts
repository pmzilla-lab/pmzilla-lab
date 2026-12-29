// The page "Reach by release" (mothra-reach-by-release, design D1 to D6): product choice, level help, table of the releases by date with masked cells
// and undeclared state, trend of the shares, limits, reading criterion, and the declaration form. It shows the cells of the answer and computes no
// mask, share or trend. The form never shows stored counts: its fields are empty at every opening and after each declaration.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createElement as h, Fragment, useState } from "react";
import type { ChangeEvent, FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import { REACH_COUNT_MAX, REACH_LEVELS } from "@mothra/contract/reach";
import type { ReachEntry, ReachLevel, ReachReading } from "@mothra/contract/reach";

import type { Droits } from "../api/comptes.ts";
import { CLE_REACH } from "../api/reach.ts";
import type { SourceReach } from "../api/reach.ts";
import { ErreurApi } from "../api/vue.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { MaskedSettingNote } from "../composants/MaskedVerdictNote.ts";
import { TableRegion } from "../composants/TableRegion.ts";
import { shortDate } from "../i18n/dates.ts";
import { cleErreur } from "./PageSquelette.ts";

const EMPTY = { solution: "", need: "", outcome: "" };
// The drawing box of the trend: shares from 0 to 100 on the vertical axis, pointing up through the stylesheet.
const SIZE = 100;
// The shares written beside the drawing, from the top; a line crosses the drawing at each one.
const SCALE = [100, 50, 0];
// The classes of each level, each one defined in the stylesheet.
const LINE: Record<ReachLevel, string> = {
  solution: "reach-line reach-line-solution",
  need: "reach-line reach-line-need",
  outcome: "reach-line reach-line-outcome",
};
const POINT: Record<ReachLevel, string> = {
  solution: "reach-point reach-line-solution",
  need: "reach-point reach-line-need",
  outcome: "reach-point reach-line-outcome",
};
const codeOf = (erreur: unknown): string => (erreur instanceof ErreurApi ? erreur.code : "INTERNAL");

function Help(): ReactElement {
  const intl = useIntl();
  return h(
    "section",
    null,
    h("h2", null, intl.formatMessage({ id: "reach.help.title" })),
    h(
      "dl",
      null,
      REACH_LEVELS.map((level) =>
        h(
          Fragment,
          { key: level },
          h("dt", null, intl.formatMessage({ id: `reach.level.${level}.label` })),
          h("dd", null, intl.formatMessage({ id: `reach.level.${level}.definition` })),
          h("dd", { className: "tableau-date" }, intl.formatMessage({ id: `reach.level.${level}.example` })),
        ),
      ),
    ),
  );
}

// The releases are designated by their date, then their identifier when two share it.
function designation(intl: IntlShape, entry: ReachEntry, entries: readonly ReachEntry[]): string {
  const day = shortDate(intl, entry.releaseDate);
  return entries.filter((e) => e.releaseDate === entry.releaseDate).length > 1 ? day + " (" + entry.release + ")" : day;
}

function Table({ reading }: { reading: ReachReading }): ReactElement {
  const intl = useIntl();
  const caption = intl.formatMessage({ id: "reach.table.caption" });
  const header = (id: string): ReactElement => h("th", { key: id, scope: "col" }, intl.formatMessage({ id }));
  const masked = (key: string): ReactElement => h("td", { key, className: "cellule-masquee" }, intl.formatMessage({ id: "reach.cell.under_threshold" }));
  const row = (entry: ReachEntry): ReactElement => {
    const first = h("th", { scope: "row" }, designation(intl, entry, reading.releases));
    if (entry.state === "not_declared") {
      return h("tr", { key: entry.release }, first, h("td", { colSpan: REACH_LEVELS.length + 2 }, intl.formatMessage({ id: "reach.state.not_declared" })));
    }
    return h(
      "tr",
      { key: entry.release },
      first,
      h("td", null, intl.formatMessage({ id: "reach.state.declared" })),
      entry.total.state === "value" ? h("td", { className: "cellule-valeur" }, intl.formatNumber(entry.total.value)) : masked("total"),
      REACH_LEVELS.map((level) => {
        const count = entry.counts[level];
        if (count.state !== "value") return masked(level);
        const share = entry.shares[level];
        return h(
          "td",
          { key: level, className: "cellule-valeur" },
          intl.formatNumber(count.value),
          share.state === "value" ? h("span", { className: "reach-share" }, intl.formatMessage({ id: "reach.table.share" }, { share: share.value })) : null,
        );
      }),
    );
  };
  return h(
    TableRegion,
    { label: caption },
    h(
      "table",
      { className: "tableau" },
      h("caption", null, caption),
      h(
        "thead",
        null,
        h("tr", null, header("reach.table.release"), header("reach.table.state"), header("reach.table.total"), REACH_LEVELS.map((level) => header(`reach.level.${level}.label`))),
      ),
      h("tbody", null, reading.releases.map(row)),
    ),
  );
}

// The runs of consecutive releases with a visible share of a level: a release without one breaks the line, never bridged.
function runs(entries: readonly ReachEntry[], level: ReachLevel): string[][] {
  const found: string[][] = [[]];
  entries.forEach((entry, i) => {
    const share = entry.state === "declared" ? entry.shares[level] : undefined;
    if (share?.state !== "value") {
      found.push([]);
      return;
    }
    const x = entries.length > 1 ? (i * SIZE) / (entries.length - 1) : 0;
    found[found.length - 1]!.push(`${x},${share.value}`);
  });
  return found.filter((run) => run.length > 0);
}

// The levels are told apart by the stroke pattern and the legend, never by a colour that grades. The figures are those of the table.
function Trend({ reading, droits }: { reading: ReachReading; droits?: Droits }): ReactElement {
  const intl = useIntl();
  if (!reading.trend.drawn) {
    const reason = h("p", { className: "tableau-date" }, intl.formatMessage({ id: "reach.reason.too_few_releases" }));
    return reading.trend.heldBackByMasking ? h(Fragment, null, reason, h(MaskedSettingNote, { droits })) : reason;
  }
  const title = intl.formatMessage({ id: "reach.trend.title" });
  const first = reading.releases[0];
  const last = reading.releases.at(-1);
  // Nothing to draw: a sentence, never an empty frame (R-1108).
  if (first === undefined || last === undefined || REACH_LEVELS.every((level) => runs(reading.releases, level).length === 0)) {
    return h("p", { className: "chart-empty" }, intl.formatMessage({ id: "tableau.chart.empty" }));
  }
  return h(
    "figure",
    { className: "reach-trend", "aria-label": title },
    h("figcaption", null, title),
    // The two axes are hidden from assistive technology like the drawing: the table above holds every figure and every date.
    h(
      "div",
      { className: "reach-plot", "aria-hidden": true },
      h("div", { className: "reach-scale" }, SCALE.map((share) => h("span", { key: share }, intl.formatMessage({ id: "reach.table.share" }, { share })))),
      h(
        "svg",
        { viewBox: "-2 -2 " + (SIZE + 4) + " " + (SIZE + 4), preserveAspectRatio: "none", "aria-hidden": true, className: "reach-chart" },
        SCALE.map((share) => h("line", { key: share, className: "reach-grid", x1: 0, x2: SIZE, y1: share, y2: share })),
        REACH_LEVELS.map((level) =>
          runs(reading.releases, level).map((run, i) =>
            run.length === 1
              ? h("circle", { key: level + i, className: POINT[level], cx: run[0]!.split(",")[0], cy: run[0]!.split(",")[1], r: 1 })
              : h("polyline", { key: level + i, className: LINE[level], points: run.join(" ") }),
          ),
        ),
      ),
      h("div", { className: "reach-dates" }, h("span", null, shortDate(intl, first.releaseDate)), h("span", null, shortDate(intl, last.releaseDate))),
    ),
    h(
      "ul",
      { className: "reach-legend" },
      REACH_LEVELS.map((level) =>
        h(
          "li",
          { key: level },
          h("svg", { viewBox: "0 0 24 4", "aria-hidden": true, className: "reach-sample" }, h("line", { className: LINE[level], x1: 0, y1: 2, x2: 24, y2: 2 })),
          intl.formatMessage({ id: `reach.level.${level}.label` }),
        ),
      ),
    ),
  );
}

function Limits({ reading }: { reading: ReachReading }): ReactElement {
  const intl = useIntl();
  return h(
    "section",
    null,
    h("h2", null, intl.formatMessage({ id: "reach.limits.title" })),
    h(
      "ul",
      null,
      reading.limits.map((code) =>
        h(
          "li",
          { key: code },
          intl.formatMessage({ id: "reach.limit." + code }),
          code === "competing_explanations" ? h("ul", null, reading.competingExplanations.map((x) => h("li", { key: x }, intl.formatMessage({ id: "reach.explanation." + x })))) : null,
        ),
      ),
    ),
    h("p", null, intl.formatMessage({ id: "reach.criterion" })),
  );
}

function Declaration({ source, reading }: { source: SourceReach; reading: ReachReading }): ReactElement {
  const intl = useIntl();
  const client = useQueryClient();
  const [chosen, choose] = useState("");
  const [values, change] = useState<Record<ReachLevel, string>>(EMPTY);
  const [outcome, tell] = useState<{ done: boolean; code?: string }>({ done: false });
  // The releases still to declare come first, so that the form opens on one of them.
  const offered = [...reading.releases.filter((e) => e.state === "not_declared"), ...reading.releases.filter((e) => e.state === "declared")];
  const release = chosen !== "" ? chosen : (offered[0]?.release ?? "");
  const submit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    const answer = await source.declare(release, { solution: Number(values.solution), need: Number(values.need), outcome: Number(values.outcome) });
    if (!answer.ok) {
      tell({ done: false, code: answer.code });
      return;
    }
    change(EMPTY);
    choose("");
    await client.invalidateQueries({ queryKey: [...CLE_REACH] });
    tell({ done: true });
  };
  return h(
    "form",
    { onSubmit: submit, className: "big-room-formulaire" },
    h("h2", null, intl.formatMessage({ id: "reach.declare.title" })),
    h(
      "label",
      { className: "big-room-champ" },
      intl.formatMessage({ id: "reach.declare.release" }),
      h("select", { value: release, onChange: (e: ChangeEvent<HTMLSelectElement>) => choose(e.target.value) }, offered.map((entry) => h("option", { key: entry.release, value: entry.release }, designation(intl, entry, reading.releases)))),
    ),
    h(
      "div",
      { className: "big-room-champs" },
      REACH_LEVELS.map((level) =>
        h(
          "label",
          { key: level, className: "big-room-champ" },
          intl.formatMessage({ id: `reach.level.${level}.label` }),
          h("input", {
            type: "number",
            className: "reach-count",
            min: 0,
            max: REACH_COUNT_MAX,
            step: 1,
            required: true,
            value: values[level],
            onChange: (e) => change({ ...values, [level]: e.target.value }),
          }),
        ),
      ),
    ),
    h("button", { type: "submit", className: "bouton" }, intl.formatMessage({ id: "reach.declare.submit" })),
    h("p", { role: "status" }, outcome.done ? intl.formatMessage({ id: "reach.declare.done" }) : ""),
    outcome.code === undefined ? null : h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: cleErreur(outcome.code) })),
  );
}

export function PageReach({ source, droits }: { source: SourceReach; droits?: Droits }): ReactElement {
  const intl = useIntl();
  const [chosen, choose] = useState("");
  const products = useQuery({ queryKey: [...CLE_REACH, "products"], queryFn: () => source.products?.() ?? Promise.resolve([]), retry: false, refetchOnWindowFocus: false });
  const product = chosen !== "" ? chosen : (products.data?.[0]?.id ?? "");
  const reading = useQuery({ queryKey: [...CLE_REACH, "reading", product], queryFn: () => source.read(product), enabled: product !== "", retry: false, refetchOnWindowFocus: false });
  const failure = products.isError ? codeOf(products.error) : reading.isError ? codeOf(reading.error) : undefined;
  let body: ReactElement | null = null;
  if (failure !== undefined) {
    body = h(ErreurAvecReessai, { code: failure, reessayer: () => void (products.isError ? products.refetch() : reading.refetch()) });
  } else if (products.data !== undefined && products.data.length === 0) {
    body = h("p", { className: "tableau-date" }, intl.formatMessage({ id: "reach.product.empty" }));
  } else if (reading.data === undefined) {
    body = h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }));
  } else if (reading.data.releases.length === 0) {
    body = h(Fragment, null, h("p", { className: "tableau-date" }, intl.formatMessage({ id: "reach.releases.empty" })), h(Limits, { reading: reading.data }));
  } else {
    body = h(
      Fragment,
      { key: product },
      h(Table, { reading: reading.data }),
      h(Trend, { reading: reading.data, droits }),
      h(Limits, { reading: reading.data }),
      h(Declaration, { source, reading: reading.data }),
    );
  }
  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: "reach.title" }), famille: "display", taille: "petit" }),
    h(
      "section",
      { className: "page" },
      h(
        "label",
        { className: "big-room-champ" },
        intl.formatMessage({ id: "reach.product.label" }),
        h("select", { value: product, onChange: (e: ChangeEvent<HTMLSelectElement>) => choose(e.target.value) }, (products.data ?? []).map((p) => h("option", { key: p.id, value: p.id }, p.name))),
      ),
      h(Help),
      body,
    ),
  );
}
