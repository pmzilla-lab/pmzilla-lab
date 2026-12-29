// The computed body of a sheet for real (mothra-slices D30, task 18.4): the implementation of the port `calculerCorps` of the sheet routes.
// It reads the five views of the slice through the one masked path of the service (`lireVueMasquee`, the same as the route of the views),
// the threshold history from the storage, and hands both to `corpsDepuisVues` of the contract, which alone calls the verdict functions.
// Nothing is computed here: no verdict, no state, no share. The fingerprint of what was read is the only value made here.
import { CRITERION_KINDS, REAL_DATA_PUBLISHED_ONLY_KINDS, REAL_DATA_SHEET_KINDS, SeuilsNonFixes, corpsBacklog, corpsDepuisVues, criterionOfSheet, hideSubtractions, resolveMaskedVerdict, verifierCreation as verifierCreationDuContrat } from "@mothra/contract";
import type { Contrat, LireSeuil, Vue } from "@mothra/contract";

// The view reads one pass over several sheets shares (the "to review" list): each view is then read once for the whole pass.
export type SharedViewReads = Map<string, ReturnType<typeof lireVueMasquee>>;

import type { AccesVues } from "../db/acces.ts";
import { avecPartsDAttente, lireVueMasquee, servirCorps, unmaskedView } from "../service.ts";
import type { ModeDonnees } from "../service.ts";
import { empreinte, fingerprintSent } from "./depot.ts";
import type { CorpsAgeTravailServi, CorpsCalcule, CorpsFicheCalcule, SheetStore, DepotSeuils } from "./depot.ts";
import { creerServiceAgeTravail } from "./age-travail.ts";
import { createWipCycleTimeService } from "./wip-cycle-time.ts";
import { BACKLOG_VIEW } from "./backlog.ts";
import { verifierFenetre } from "./fenetre.ts";

// A sheet kind not served on real data (masking-optional D4): the route answers 404 NOT_FOUND.
export class FicheNonServie extends Error {
  constructor() {
    super("sheet kind not served");
    this.name = "FicheNonServie";
  }
}

const TEAM_UNPLANNED_VIEW = "v_team_unplanned_share";
const COVERAGE_CODE = "defects_team_coverage_min";

export const VUES_DE_LA_FICHE = {
  leadCycle: "v_team_lead_time_throughput",
  sansEquipe: "v_task_without_team_share",
  nonPlanifie: "v_unplanned_share",
  fileEnAttente: "v_team_ready_queue",
  bloque: "v_team_blocked_share",
} as const;

export interface DependancesCorps {
  acces: AccesVues;
  contrat: Contrat;
  lireSeuil: LireSeuil; // the threshold in force, read once per body (`null`: masking off)
  depot: DepotSeuils & Pick<SheetStore, "creeeLe">;
  identifiantEquipe: (nom: string) => string;
  // The dataset (task 19.8): mandatory, a call without it is refused. Removal: permanent (a default to "synthetic" would open every kind).
  mode: ModeDonnees;
  // For the tests only (mothra-slice-2 D5): the start never gives it, the default is the contract's closed list.
  realDataSheetKinds?: readonly string[];
}

// The one rule of the opened sheets (masking-optional D4): on real data, only the kinds the product lists as finished.
export function isSheetServed(dataset: ModeDonnees["jeu"], chart: string, realDataSheetKinds: readonly string[] = REAL_DATA_SHEET_KINDS): boolean {
  return dataset === "synthetic" || realDataSheetKinds.includes(chart);
}

function unmaskedViews<V extends object>(views: V): V {
  return Object.fromEntries(Object.entries(views).map(([name, view]) => [name, unmaskedView(view as Parameters<typeof unmaskedView>[0])])) as V;
}

function vueDuContrat(contrat: Contrat, nom: string): Vue {
  const vue = contrat.views.find((v) => v.name === nom);
  if (vue === undefined) {
    throw new Error(`vue absente du contrat : ${nom}`);
  }
  return vue;
}

// The kind `wip_age` gives the body without method face; any other kind the body of the five-view sheets.
export interface CalculCorps {
  calculerCorps(contexte: { id: string; chart: "wip_age"; scope: string; dataDate: string }, sharedReads?: SharedViewReads, readThreshold?: LireSeuil): Promise<CorpsAgeTravailServi>;
  calculerCorps(contexte: { id: string; chart: string; scope: string; dataDate: string }, sharedReads?: SharedViewReads, readThreshold?: LireSeuil): Promise<CorpsFicheCalcule>;
}

export function creerCalculCorps(dep: DependancesCorps): CalculCorps & {
  verifierCreation(entree: { chart: string; scope: string }): Promise<void>;
  // The bars of the share of waiting (D3b), added at each reading by the routes; spread with the others into the options of the sheet routes.
  completer<T extends CorpsCalcule>(corps: T): T;
  // Whether a stored sheet of this chart may be served (masking-optional D4): throws FicheNonServie for a kind not open on real data.
  // `published`: the sheet is a published, frozen version, which some closed kinds still serve (R-1117); absent, it is not.
  verifierLecture(entree: { chart: string; published?: boolean }): void;
  verifierPublication(entree: { chart: string }): void;
} {
  // Refusal by default: no mode, no computed body (the runtime check holds where the types do not, a caller from a script or a double).
  const donne = (dep as Partial<DependancesCorps>).mode as Partial<ModeDonnees> | undefined;
  if (donne === undefined || donne === null || (donne.jeu !== "real" && donne.jeu !== "synthetic")) {
    throw new Error("mode obligatoire : le corps d'une fiche n'est jamais construit sans le jeu de données explicite");
  }
  const mode = dep.mode;
  // The WIP-age kind has its own service layer (task 7.1): its creation check and its body are delegated to it, never built from the five views.
  const age = creerServiceAgeTravail(dep);
  const wipCycleTime = createWipCycleTimeService(dep);
  function refuserGraphique(chart: string): void {
    if (!isSheetServed(mode.jeu, chart, dep.realDataSheetKinds)) throw new FicheNonServie();
  }
  return {
    async calculerCorps(contexte: { id: string; chart: string; scope: string; dataDate: string }, sharedReads?: SharedViewReads, readThreshold: LireSeuil = dep.lireSeuil): Promise<CorpsCalcule> {
      refuserGraphique(contexte.chart);
      if (contexte.chart === "wip_age") return age.calculerCorps(contexte, readThreshold);
      if (contexte.chart === "wip_cycle_time") return wipCycleTime.calculerCorps(contexte, readThreshold);
      const historique = await dep.depot.seuils();
      const premiereLecture = await dep.depot.creeeLe(contexte.id);
      const seuil = await readThreshold();
      const lire = (nom: string) => {
        const read = sharedReads?.get(nom) ?? lireVueMasquee(dep.acces, vueDuContrat(dep.contrat, nom), seuil);
        sharedReads?.set(nom, read);
        return read;
      };
      // The team view of the unplanned work is not read while the coverage threshold is not frozen (D6).
      const covered = historique.some((h) => h.code === COVERAGE_CODE);
      const teamUnplanned = async () => (covered ? lire(TEAM_UNPLANNED_VIEW) : undefined);
      if (contexte.chart === "backlog_h2") {
        const [backlog, leadCycle, fileEnAttente, bloque, nonPlanifieEquipe] = await Promise.all([
          lire(BACKLOG_VIEW),
          lire(VUES_DE_LA_FICHE.leadCycle),
          lire(VUES_DE_LA_FICHE.fileEnAttente),
          lire(VUES_DE_LA_FICHE.bloque),
          teamUnplanned(),
        ]);
        const vues = { backlog, leadCycle, fileEnAttente, bloque, ...(nonPlanifieEquipe === undefined ? {} : { nonPlanifieEquipe }) };
        for (const lue of Object.values(vues)) verifierFenetre(lue, contexte.dataDate);
        const build = (views: typeof vues) => corpsBacklog({
          scope: contexte.scope,
          dataDate: contexte.dataDate,
          premiereLecture,
          historique: historique.map((h) => ({ code: h.code, value: h.value, setOn: h.setOn })),
          vues: views,
          identifiantEquipe: dep.identifiantEquipe,
          empreinte: empreinte(views),
        });
        const corps = resolveMaskedVerdict(build(vues), () => build(unmaskedViews(vues)), seuil);
        return servirCorps(fingerprintSent(hideSubtractions(corps, seuil), seuil), mode);
      }
      const [leadCycle, sansEquipe, nonPlanifie, fileEnAttente, bloque, nonPlanifieEquipe] = await Promise.all([
        lire(VUES_DE_LA_FICHE.leadCycle),
        lire(VUES_DE_LA_FICHE.sansEquipe),
        lire(VUES_DE_LA_FICHE.nonPlanifie),
        lire(VUES_DE_LA_FICHE.fileEnAttente),
        lire(VUES_DE_LA_FICHE.bloque),
        teamUnplanned(),
      ]);
      // A66 (R-20261112-30): the rows read are those of the window of the data date, else the quarter changed since the route's check.
      for (const lue of [leadCycle, sansEquipe, nonPlanifie, fileEnAttente, bloque]) verifierFenetre(lue, contexte.dataDate);
      if (nonPlanifieEquipe !== undefined) verifierFenetre(nonPlanifieEquipe, contexte.dataDate);
      const vues = { leadCycle, sansEquipe, nonPlanifie, fileEnAttente, bloque, ...(nonPlanifieEquipe === undefined ? {} : { nonPlanifieEquipe }) };
      const build = (views: typeof vues) => corpsDepuisVues({
        chart: contexte.chart,
        scope: contexte.scope,
        dataDate: contexte.dataDate,
        premiereLecture,
        historique: historique.map((h) => ({ code: h.code, value: h.value, setOn: h.setOn })),
        vues: views,
        identifiantEquipe: dep.identifiantEquipe,
        empreinte: empreinte(views),
      });
      // Subtractions are hidden after the verdict is computed and before the fingerprint (R-1131, D3).
      const corps = fingerprintSent(hideSubtractions(resolveMaskedVerdict(build(vues), () => build(unmaskedViews(vues)), seuil), seuil), seuil);
      // The validation criterion of the hypothesis tested (mothra-conviction-hypothesis-criterion D5): built here, from the same history and first reading
      // as the verdict, for the kinds of the transition list; frozen with the body by a publication.
      const criterion = (CRITERION_KINDS as readonly string[]).includes(contexte.chart)
        ? criterionOfSheet(contexte.chart as (typeof CRITERION_KINDS)[number], historique, premiereLecture)
        : undefined;
      // The dataset code on every body (task 19.5). The mode is explicit (task 19.8).
      return servirCorps(criterion === undefined ? corps : { ...corps, criterion }, mode);
    },
    // Not part of `calculerCorps`, so that the freeze never stores `waitShares` (Q151, R-20261101-32): the routes call it when they answer.
    // A WIP-age body has no method face and no ratios: no bar of the share of waiting.
    completer<T extends CorpsCalcule>(corps: T): T {
      return "method" in corps ? (avecPartsDAttente(corps as unknown as Parameters<typeof avecPartsDAttente>[0]) as unknown as T) : corps;
    },
    // The gate of the publication (D5), before any view is read.
    verifierPublication(entree: { chart: string }) {
      refuserGraphique(entree.chart);
    },
    verifierLecture(entree: { chart: string; published?: boolean }) {
      if (entree.published === true && (REAL_DATA_PUBLISHED_ONLY_KINDS as readonly string[]).includes(entree.chart)) return;
      refuserGraphique(entree.chart);
    },
    // Before a sheet is created: a chart outside the closed list (GraphiqueInconnu) or a threshold not fixed (SeuilsNonFixes) is refused.
    async verifierCreation(entree: { chart: string; scope: string }) {
      // A kind not open on real data, known or not, is refused before the storage writes anything.
      refuserGraphique(entree.chart);
      // On real data a sheet of hypothesis 2 needs the frozen coverage threshold, refused before any view is read (D5).
      if (mode.jeu === "real" && entree.chart === "backlog_h2" && !(await dep.depot.seuils()).some((h) => h.code === COVERAGE_CODE)) {
        throw new SeuilsNonFixes([COVERAGE_CODE]);
      }
      if (entree.chart === "wip_age") return age.verifierCreation(entree);
      if (entree.chart === "wip_cycle_time") return wipCycleTime.verifierCreation(entree);
      verifierCreationDuContrat(entree.chart,await dep.depot.seuils(), entree.scope);
    },
  } as unknown as ReturnType<typeof creerCalculCorps>; // the implementation returns the union; the overloads of `CalculCorps` narrow it by kind
}
