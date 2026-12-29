// The one test helper of the front for answers of the server (R-20261031-61, rule 2 of the testing practice): SYNTHETIC rows of the views, run
// through the pure functions of the contract that the server calls (appliquerRegle, tableauLeadCycle, servirTableau, corpsDepuisVues). Every
// server-shaped value of a new front test comes out of here, never out of a hand-written object. Every name and figure is invented (three
// generic teams, closed quarters, one pooled-year row per team). Also served from here: rows of teams of chosen names, counts and statistics
// (lignesEquipes), a generic view of the contract served as the route does (reponseVueServie), and a panel served by the contract (panneauServi).
//
// What the rows hold (counts equal on a row, so that the relations between cells of the contract keep them all shown, except where said):
//   team-a: three quarters of 40 items, pooled year of 120 (40 + 40 + 40; before: four quarters, 160);
//   team-b: the quarter 2026-Q1 holds 3 items (under the floor of 5): its cells are masked; the pooled year (83 items) is masked with it (D15);
//   team-c: the quarter 2026-Q2 holds 8 items (shown, but under the reliability size of 10): an insufficient sample.
//
// Copy named, gap not detected: the line `{ view, threshold, columns, rows, sources }` below is the last line of `composerReponse` of
// server/src/service.ts (server code, not importable here).
// Removal: with the migration of the front tests after 19/11 (R-20261031-61, Q112), when the doubling of the old tests ends.
import {
  PorteeProduitRefusee,
  celluleDe,
  chargerContrat,
  corpsDepuisVues,
  etiquetteTrimestre,
  appliquerRegle,
  panneauBlockedShare,
  panneauCorrectionShare,
  panneauDefectsInout,
  panneauStoriesInout,
  servirPanneau,
  servirTableau,
  servirVue,
  tableauLeadCycle,
  verifierFiltres,
} from "@mothra/contract";
import type {
  CodePanneau,
  CorpsDepuisVues,
  EntreeBloque,
  EntreeCorps,
  EntreeFlux,
  ModeDonnees,
  Portee,
  ReponseLeadCycle,
  ReponseVue,
  Vue,
} from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { RefusPanneau } from "../src/api/panneaux.ts";
import type { FiltresEcran } from "../src/api/filtres.ts";
import type { LecteurPanneau, ReponsePanneau, SourcePanneaux } from "../src/api/panneaux.ts";

export const SEUIL = 5;
export const DATE_DONNEES = "2026-10-05";
export const CONFIG_ECHANTILLON = { medianMinItems: 10, p85MinItems: 20 };
export const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"] as const;      // the three closed quarters (R-20261114-49)
export const EQUIPES = ["team-a", "team-b", "team-c"] as const;

export type LigneBrute = Record<string, number | string | null>;      // a row of a view, as read from the database

export const MODE_SYNTHETIQUE: ModeDonnees = { jeu: "synthetic" };
export const MODE_REEL: ModeDonnees = { jeu: "real" };
// The setting MOTHRA_SHOW_TEAM_NAMES on (D35, R-20261104-36 N1 (a)): the series and the rows keep the team name.
export const MODE_SYNTHETIQUE_NOMS: ModeDonnees = { ...MODE_SYNTHETIQUE, afficherNoms: true };
export const MODE_REEL_NOMS: ModeDonnees = { ...MODE_REEL, afficherNoms: true };

const CONTRAT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));

function vueDuContrat(nom: string): Vue {
  const vue = CONTRAT.views.find((v) => v.name === nom);
  if (vue === undefined) throw new Error(`vue absente du contrat : ${nom}`);
  return vue;
}

// The masked answer of a view, as the service hands it to the contract's functions: the rows masked by `appliquerRegle`.
function reponseMasquee(nom: string, lignes: LigneBrute[]): ReponseVue {
  const vue = vueDuContrat(nom);
  const rows = appliquerRegle(vue, lignes, SEUIL);
  return { view: vue.name, threshold: SEUIL, columns: [...vue.plainColumns, ...(vue.maskableColumns ?? []), ...vue.countColumns], rows, sources: [vue.schema] };
}

export interface Statistiques {
  lm: number;
  lp: number;
  cm: number;
  cp: number;
}

// A team of the rows of v_team_lead_time_throughput: its name, the number of items of each of the three closed quarters (the pooled year is
// their sum) and its four statistics. A constructor parameter of this module (R-20261115-63): a test names the team, the counts and the
// statistics it needs, and reads what the contract makes of them; the rows themselves stay here.
export interface SpecEquipe {
  nom: string;
  effectifs: readonly [number, number, number];
  statistiques: Statistiques;
}

// A row of v_team_lead_time_throughput as read from the database: the five counts equal to `n`, the four statistics given.
function ligne(equipe: string, debut: string | null, n: number, s: Statistiques, sansEngagement: number = n < SEUIL ? 0 : SEUIL): LigneBrute {
  return {
    team: equipe,
    period: debut === null ? "pooled_year" : "quarter",
    quarter_start: debut,
    throughput: n,
    // masking-optional D15: equal counts would say that no item lacks a commitment, and mask the lead side. SEUIL items do, on a shown row.
    items_lt: n + sansEngagement,
    items_ct: n,
    items_old: 0, // R-20261106-66 : valait l'effectif n, donc une taille de H1 nulle
    items_without_commitment: sansEngagement,
    lead_median_days: s.lm,
    lead_p85_days: s.lp,
    cycle_median_days: s.cm,
    cycle_p85_days: s.cp,
    // R-20261106-61 : les quatre colonnes sans anciens reprennent à l'identique les statistiques avec anciens de la même ligne
    lead_median_days_excl_old: s.lm,
    lead_p85_days_excl_old: s.lp,
    cycle_median_days_excl_old: s.cm,
    cycle_p85_days_excl_old: s.cp,
  };
}

const STATISTIQUES: Record<(typeof EQUIPES)[number], Statistiques> = {
  "team-a": { lm: 41, lp: 80, cm: 9, cp: 20 },
  "team-b": { lm: 20, lp: 45, cm: 6, cp: 12 },
  "team-c": { lm: 29, lp: 60, cm: 7, cp: 15 },
};
const EFFECTIFS: Record<(typeof EQUIPES)[number], readonly [number, number, number]> = {
  "team-a": [40, 40, 40],
  "team-b": [3, 40, 40],      // 2026-Q1 holds 3 items (the first of the three closed quarters)
  "team-c": [40, 8, 40],      // 2026-Q2 holds 8 items (the second of the three closed quarters)
};

// The three teams of the default rows.
const SPECS_PAR_DEFAUT: readonly SpecEquipe[] = EQUIPES.map((nom) => ({ nom, effectifs: EFFECTIFS[nom], statistiques: STATISTIQUES[nom] }));

// The rows of v_team_lead_time_throughput for the given teams: three closed quarters and the pooled year of each (their sum of items).
// A team whose three quarters are all under the floor is entirely masked (`specMasquee`): every cell, the pooled year included.
export function lignesEquipes(specs: readonly SpecEquipe[]): LigneBrute[] {
  return specs.flatMap(({ nom, effectifs, statistiques }) => [
    ...DEBUTS.map((debut, i) => ligne(nom, debut, effectifs[i], statistiques)),
    ligne(nom, null, effectifs.reduce((a, b) => a + b, 0), statistiques, SEUIL * effectifs.filter((n) => n >= SEUIL).length),
  ]);
}

// The spec of a team entirely masked: 1 item in each of the three quarters, so the pooled year (3) is under the floor of 5 too.
export function specMasquee(nom: string, statistiques: Statistiques = { lm: 20, lp: 45, cm: 6, cp: 12 }): SpecEquipe {
  return { nom, effectifs: [1, 1, 1], statistiques };
}

// The spec of a team whose three quarters are shown and reliable (40 items each) with the statistics given.
export function specComplete(nom: string, statistiques: Statistiques): SpecEquipe {
  return { nom, effectifs: [40, 40, 40], statistiques };
}

// The rows of v_team_lead_time_throughput: three closed quarters and the pooled year of each of the three teams.
export function lignesLeadCycle(): LigneBrute[] {
  return lignesEquipes(SPECS_PAR_DEFAUT);
}

// The answer of the view v_team_lead_time_throughput after masking (what the contract's `tableauLeadCycle` and `corpsDepuisVues` read).
export function reponseVueLeadCycle(lignes: LigneBrute[] = lignesLeadCycle()): ReponseVue {
  return reponseMasquee("v_team_lead_time_throughput", lignes);
}

// The answer of the dashboard as the route serves it: masking, `tableauLeadCycle`, then `servirTableau` (dataset code), all three being the functions of the contract that the server calls. `dateDonnees` is the data date of the answer.
export function reponseServie(
  mode: ModeDonnees,
  lignes: LigneBrute[] = lignesLeadCycle(),
  dateDonnees: string = DATE_DONNEES,
): ReponseLeadCycle {
  return servirTableau(tableauLeadCycle(reponseVueLeadCycle(lignes), CONFIG_ECHANTILLON, dateDonnees, identifiantEquipe), mode);
}

// The complete answer of the synthetic dataset (the only one that holds counts).
export function reponseComplete(lignes: LigneBrute[] = lignesLeadCycle(), dateDonnees: string = DATE_DONNEES): ReponseLeadCycle {
  return reponseServie(MODE_SYNTHETIQUE, lignes, dateDonnees);
}

// The answer for teams of the test's choosing, served in the given mode. The setting "show the team names" is the `afficherNoms` of the
// mode (`MODE_SYNTHETIQUE_NOMS`, `MODE_REEL_NOMS`): off, the series carry only the identifier and come in the order of the identifiers; on,
// they carry the name and come in the alphabetical order of the names (what `servirTableau` decides).
export function reponseDesEquipes(
  specs: readonly SpecEquipe[],
  mode: ModeDonnees = MODE_SYNTHETIQUE,
  dateDonnees: string = DATE_DONNEES,
): ReponseLeadCycle {
  return reponseServie(mode, lignesEquipes(specs), dateDonnees);
}

export function reponseCompleteDesEquipes(specs: readonly SpecEquipe[], afficherNoms = false, dateDonnees: string = DATE_DONNEES): ReponseLeadCycle {
  return reponseDesEquipes(specs, { ...MODE_SYNTHETIQUE, afficherNoms }, dateDonnees);
}

// ---- A generic view as the route serves it (GET /api/views/:view) -------------------------------------------------------------------
// Rows of v_team_status: three tickets counts (one under the floor, so masked; one just at the floor, so shown), the names of the teams kept
// or left out as `servirVue` decides (`kind` on every row, the column `team` dropped when the names are off).
export function lignesStatut(): LigneBrute[] {
  return [
    { team: "team-a", type: "story", status_category: "done", status: "closed", tickets: 14 },
    { team: "team-a", type: "bug", status_category: "todo", status: "open", tickets: 3 },
    { team: "team-b", type: "story", status_category: "doing", status: "review", tickets: 5 },
  ];
}

// The answer of a view of the contract: masking by `appliquerRegle`, then the service layer's `servirVue` (names, order, `kind`). The default
// rows are those of v_team_status; any view of the contract can be served from rows of the test's choosing.
export function reponseVueServie(
  nom = "v_team_status",
  lignes: LigneBrute[] = lignesStatut(),
  mode: Pick<ModeDonnees, "afficherNoms"> = { afficherNoms: true },
): ReponseVue {
  return servirVue(reponseMasquee(nom, lignes), mode);
}

// ---- The body of a sheet ------------------------------------------------------------------------------------------------------------

const SEUILS: Array<[string, number]> = [
  ["h5_band", 0.2],
  ["h5_double_band", 0.4],
  ["h5_run_rises", 2],
  ["h5_run_min_cumulative_rise", 0.1],
  ["h5_floor", 0.8],
  ["h5_low_floor", 0.6],
  ["h1_lower", 1.5],
  ["h1_upper", 3],
  ["attachment_threshold_points", 10],
  ["sample_median_min_items", 10],
  ["sample_p85_min_items", 20],
];

// The scope of the sheets below: team-a, by its opaque identifier.
export const PORTEE_FICHE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });

// What a test may choose in the rows of a sheet's body (task 19.9, lot 0 bis; the need of the sheet tests with sentinel counts). Every field is
// optional and a missing one leaves the default rows: the body stays the contract's output on masked views, never a hand-written object.
//   effectifs:  the items of each of the three closed quarters of team-a (the pooled year is their sum);
//   debitJuge:  the throughput of the judged quarter (the last of the three), its items staying the ones of `effectifs`;
//   filePrete:  the count of the ready queue, the same at each of the three quarter ends (R-1109);
//   blocage:    the blocked share, the same in each of the three quarters: the items observed, the blocked ones and the share in percent.
export interface OptionsCorps {
  effectifs?: readonly [number, number, number];
  debitJuge?: number;
  filePrete?: number;
  blocage?: { effectif: number; bloques: number; partPourcent: number };
}

export function entreeCorps(chart: "lead_cycle_h5" | "lead_cycle_h1", options: OptionsCorps = {}): EntreeCorps {
  const parts = (colonnes: (v: number) => LigneBrute): LigneBrute[] => DEBUTS.map((debut, i) => ({ quarter_start: debut, ...colonnes(i) }));
  const { effectifs, debitJuge, filePrete = 12, blocage = { effectif: 40, bloques: 8, partPourcent: 20 } } = options;
  const lignesCycle =
    effectifs === undefined && debitJuge === undefined
      ? lignesLeadCycle()
      : lignesEquipes([
          { nom: "team-a", effectifs: effectifs ?? EFFECTIFS["team-a"], statistiques: STATISTIQUES["team-a"] },
          ...SPECS_PAR_DEFAUT.filter((s) => s.nom !== "team-a"),
        ]).map((l) => (debitJuge !== undefined && l.team === "team-a" && l.quarter_start === DEBUTS[2] ? { ...l, throughput: debitJuge } : l));
  return {
    chart,
    scope: PORTEE_FICHE,
    dataDate: DATE_DONNEES,
    premiereLecture: "2026-10-30",
    historique: SEUILS.map(([code, value]) => ({ code, value, setOn: "2026-10-27" })),
    vues: {
      leadCycle: reponseVueLeadCycle(lignesCycle),
      sansEquipe: reponseMasquee("v_task_without_team_share", parts(() => ({ tasks_done: 40, tasks_without_team: 10, share_percent: 25 }))),
      nonPlanifie: reponseMasquee("v_unplanned_share", parts(() => ({ unplanned_n: 40, unplanned: 12, share_percent: 30 }))),
      fileEnAttente: reponseMasquee("v_team_ready_queue", DEBUTS.map((debut) => ({ team: "team-a", quarter_start: debut, ready: filePrete }))),
      bloque: reponseMasquee(
        "v_team_blocked_share",
        DEBUTS.map((debut) => ({ team: "team-a", quarter_start: debut, blocked_n: blocage.effectif, blocked: blocage.bloques, share_percent: blocage.partPourcent })),
      ),
    },
    identifiantEquipe,
    empreinte: "f".repeat(64),
  };
}

// The body of a sheet as the contract builds it from the masked views (the function the server calls).
export function corpsReel(chart: "lead_cycle_h5" | "lead_cycle_h1", options: OptionsCorps = {}): CorpsDepuisVues {
  return corpsDepuisVues(entreeCorps(chart, options));
}

// ---- The panels (R-20261031-61, rule 1; review of 37.4) -----------------------------------------------------------------------------
// Rows of v_team_flow_inout and v_team_blocked_share, masked by `appliquerRegle`, then the panel functions of the contract (37.1) and
// `servirPanneau` (dataset code), as the server's `calculerPanneau` and the panel route do.
// Copy named, gap not detected: `retenue`, `lignesDeFlux` and `lignesDeBlocage` below are the adapter of server/src/fiches/panneaux.ts
// (server code that reads a database access, not importable here). The refusals are turned into codes as the route does (422 SCOPE_INVALID,
// RANGE_INVALID). Removal: with the migration of the front tests after 19/11 (Q112).
const PRODUIT = "(produit)";
const SANS_EQUIPE = "(sans équipe)";

// Stories per team and quarter: 30 created, 28 done (the product row 90 and 84); team-b's quarter 2026-Q1 holds 3 created (masked, so is the
// product cell of that quarter and group). Defects carry no team (D33): the product row and the row without a team only, 20 and 18 against 10
// and 9; the row without a team holds 3 created in 2026-Q1 (masked).
export function lignesFlux(): LigneBrute[] {
  const ligne = (team: string, debut: string, groupe: string, created: number, done: number): LigneBrute => ({
    team,
    quarter_start: debut,
    type_group: groupe,
    created,
    done,
  });
  return DEBUTS.flatMap((debut) => [
    ...EQUIPES.map((equipe) => ligne(equipe, debut, "story", equipe === "team-b" && debut === "2026-01-01" ? 3 : 30, 28)),
    ligne(PRODUIT, debut, "story", 90, 84),
    ligne(PRODUIT, debut, "defect", 20, 18),
    ligne(SANS_EQUIPE, debut, "defect", debut === "2026-01-01" ? 3 : 10, 9),
  ]);
}

export function lignesBlocage(): LigneBrute[] {
  return DEBUTS.flatMap((debut) => EQUIPES.map((equipe) => ({ team: equipe, quarter_start: debut, blocked_n: 40, blocked: 8, share_percent: 20 })));
}

function retenue(equipe: unknown, portee: Portee): boolean {
  if (typeof equipe !== "string" || equipe === SANS_EQUIPE) return false;
  if (portee.kind === "product") return equipe === PRODUIT;
  return equipe !== PRODUIT && identifiantEquipe(equipe) === portee.team;
}

function entreesFlux(reponse: ReponseVue, portee: Portee): EntreeFlux[] {
  return reponse.rows
    .filter((l) => retenue(l.team, portee))
    .map((l) => {
      const created = celluleDe(l, "created");
      const done = celluleDe(l, "done");
      if (created === null || done === null || (l.type_group !== "story" && l.type_group !== "defect")) throw new TypeError("ligne de flux illisible");
      return { quarter: etiquetteTrimestre(String(l.quarter_start)), group: l.type_group, created, done };
    });
}

function entreesBlocage(reponse: ReponseVue, portee: Portee): EntreeBloque[] {
  return reponse.rows
    .filter((l) => retenue(l.team, portee))
    .map((l) => {
      const blocked = celluleDe(l, "blocked");
      const blockedN = celluleDe(l, "blocked_n");
      const share = celluleDe(l, "share_percent");
      if (blocked === null || blockedN === null || share === null) throw new TypeError("ligne de blocage illisible");
      return { quarter: etiquetteTrimestre(String(l.quarter_start)), blocked, blockedN, share };
    });
}

// The reader of the panels of the second screen, fed by the contract's functions from synthetic rows of the views.
export function sourcePanneauxContrat(mode: ModeDonnees): SourcePanneaux {
  const flux = reponseMasquee("v_team_flow_inout", lignesFlux());
  const blocage = reponseMasquee("v_team_blocked_share", lignesBlocage());
  const lire: LecteurPanneau = async (code, filtres) => {
    const f = verifierFiltres({ team: filtres.team, from: filtres.from, to: filtres.to }, { today: DATE_DONNEES });
    if (!f.ok) throw new RefusPanneau(f.code);
    const produit: Portee = { kind: "product" };
    try {
      switch (code) {
        case "blocked-share":
          return servirPanneau(panneauBlockedShare(entreesBlocage(blocage, f.scope), f, DATE_DONNEES, SEUIL, mode.jeu), mode);
        case "stories-inout":
          return servirPanneau(panneauStoriesInout(entreesFlux(flux, f.scope), f, DATE_DONNEES, SEUIL, mode.jeu), mode);
        case "defects-inout":
          return servirPanneau(panneauDefectsInout(entreesFlux(flux, produit), f, DATE_DONNEES, SEUIL, mode.jeu), mode);
        case "correction-share":
          return servirPanneau(panneauCorrectionShare(entreesFlux(flux, produit), f, DATE_DONNEES, SEUIL, mode.jeu), mode);
      }
    } catch (echec) {
      if (echec instanceof PorteeProduitRefusee) throw new RefusPanneau(echec.code);
      throw echec;
    }
  };
  return { lire, simulee: false };
}

// A panel as the route serves it, for the product scope and the three closed quarters unless the filters say otherwise (the route refuses a
// range that is not given): the reader above, called once. On real data (`MODE_REEL`) it is the same answer with its dataset code.
export async function panneauServi(
  code: CodePanneau,
  mode: ModeDonnees = MODE_SYNTHETIQUE,
  filtres: FiltresEcran = { team: undefined, from: "2026-Q1", to: "2026-Q3" },
): Promise<ReponsePanneau> {
  return sourcePanneauxContrat(mode).lire(code, filtres);
}
