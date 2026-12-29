// The backlog size and age panel (mothra-slice-2, design D4): from the answer of v_team_backlog_age to the answer of
// GET /api/dashboards/backlog_age. Pure. All is shown (masking-optional); with masking on, a masked share and a zero one read the same
// (decision of the author, 22/12). Only the backlog line is served: no measure of epics or initiatives per team (R-20261223-24).
import type { Cellule } from "./cellule.ts";
import type { Part } from "./fiche.ts";
import { identifiantEquipe as defaultIdentifier } from "./equipe.ts";
import type { BacklogShareState, BacklogSizeState, CodeJeuDeDonnees } from "./listes-fiche.ts";
import { celluleAbsente, celluleDe, celluleOuMasquee, overYearCells, texteDe } from "./lecture-vue.ts";
import type { LigneReponse, ReponseVue } from "./reponse.ts";
import { etiquetteTrimestre } from "./trimestres.ts";

export interface BacklogCell {
  items?: Cellule;
  ageMeanDays: Part;
  ageMedianDays: Part;
  itemsOverYear?: Cellule;
  sharePercent?: Part;
  shareState?: BacklogShareState;
}

export interface BacklogPoint {
  quarter: string;
  backlog: BacklogCell;
}

export interface BacklogAgeAnswer {
  threshold: number | null; // null: masking is off
  dataset: CodeJeuDeDonnees;
  dataDate: string;
  teams: Array<{ team?: string; teamId: string; points: BacklogPoint[] }>;
}

export function sizeState(items: Cellule, threshold: number): BacklogSizeState {
  if (items.state !== "value") return "backlog_size_masked";
  return items.value > threshold ? "backlog_size_above_threshold" : "backlog_size_not_above_threshold";
}

export function shareState(share: Part, threshold: number | undefined): BacklogShareState {
  if (share.state !== "value" || share.value <= 0 || share.value >= 100 || threshold === undefined) return "share_not_shown";
  return share.value > threshold ? "share_over_year_above_age_threshold" : "share_over_year_not_above_age_threshold";
}

export interface BacklogAgeInput {
  view: ReponseVue;
  dataset: CodeJeuDeDonnees;
  dataDate: string;
  team?: string; // the opaque identifier of the team asked, all teams when absent
  quarters?: readonly string[]; // labels of the range asked, all closed quarters when absent
  showNames: boolean;
  identifiantEquipe?: (name: string) => string;
}

export function backlogAgeAnswer(input: BacklogAgeInput): BacklogAgeAnswer {
  const { view, showNames } = input;
  const identify = input.identifiantEquipe ?? defaultIdentifier;
  const cell = (row: LigneReponse | undefined): BacklogCell => {
    const read = (column: string) => celluleOuMasquee(celluleDe(row, column), view.threshold);
    const ages = { ageMeanDays: read("age_mean_days"), ageMedianDays: read("age_median_days") };
    if (row === undefined) return ages;
    const over = overYearCells(read("items_over_year"), read("share_percent"), view.threshold, read("items"));
    // The ages say on which side of a year a hidden share lies: they are hidden with it (R-20261222-130).
    if (over.share.state === "masked") ages.ageMeanDays = ages.ageMedianDays = celluleAbsente(view.threshold);
    return { ...ages, items: read("items"), itemsOverYear: over.count, sharePercent: over.share };
  };
  const served = view.rows.filter((r) => texteDe(r, "kind") === "backlog");
  const names = [...new Set(served.flatMap((r) => texteDe(r, "team") ?? []))];
  const teams = names
    .map((name) => {
      const rows = served.filter((r) => texteDe(r, "team") === name);
      const quarters = [...new Set(rows.flatMap((r) => texteDe(r, "quarter_start") ?? []))].sort();
      const points = quarters.flatMap<BacklogPoint>((start) => {
        const quarter = etiquetteTrimestre(start);
        if (input.quarters !== undefined && !input.quarters.includes(quarter)) return [];
        return [{ quarter, backlog: cell(rows.find((r) => texteDe(r, "quarter_start") === start)) }];
      });
      return { ...(showNames ? { team: name } : {}), teamId: identify(name), points };
    })
    .filter((t) => input.team === undefined || t.teamId === input.team)
    // Neutral order, never by value: by name when the names are shown, else by identifier.
    .sort((a, b) => ((a.team ?? a.teamId) < (b.team ?? b.teamId) ? -1 : 1));
  return { threshold: view.threshold, dataset: input.dataset, dataDate: input.dataDate, teams };
}
