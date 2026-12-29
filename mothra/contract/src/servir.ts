// The one point of service of the answers of the application (masking-optional D3): the dataset code and the removal of the team names.
// Masking is not decided here: it is applied to the rows before (regle-petits-nombres.ts).
import { LIBELLE_PRODUIT, LIBELLE_SANS_EQUIPE, identifiantEquipe } from "./equipe.ts";
import type { CorpsDepuisVues } from "./corps-fiche.ts";
import type { ReponseLeadCycle } from "./lead-cycle.ts";
import type { CodeJeuDeDonnees } from "./listes-fiche.ts";
import type { PanneauComplet } from "./panneaux.ts";
import type { GenreDeLigne, ReponseVue } from "./reponse.ts";

export interface ModeDonnees {
  jeu: CodeJeuDeDonnees;
  afficherNoms?: boolean;
}

export function servirCorps(corps: CorpsDepuisVues, mode: ModeDonnees): CorpsDepuisVues {
  return { ...corps, dataset: mode.jeu };
}

// The team name is left out of every series unless the setting is on; the identifier `teamId` stays the only key. Order: by identifier when
// the names are off, by name when they are on.
export function servirTableau(reponse: ReponseLeadCycle, mode: ModeDonnees): ReponseLeadCycle {
  const parNom = (a: { team?: string }, b: { team?: string }): number => ((a.team ?? "") < (b.team ?? "") ? -1 : (a.team ?? "") > (b.team ?? "") ? 1 : 0);
  const teams =
    mode.afficherNoms === true
      ? [...reponse.teams].sort(parNom)
      : [...reponse.teams.map((s) => ({ teamId: s.teamId, points: s.points }))].sort((a, b) => (a.teamId < b.teamId ? -1 : a.teamId > b.teamId ? 1 : 0));
  return { ...reponse, teams, dataset: mode.jeu };
}

const genreDeLigne = (team: unknown): GenreDeLigne =>
  team === LIBELLE_PRODUIT ? "product" : team === LIBELLE_SANS_EQUIPE || typeof team !== "string" ? "no_team" : "team";

// Every row of a by-team view carries `kind`. Names on: the order of the database. Names off: the product row, the row without a team, then
// the teams by opaque identifier.
export function servirVue(reponse: ReponseVue, mode: Pick<ModeDonnees, "afficherNoms">): ReponseVue {
  if (!reponse.columns.includes("team")) return reponse;
  const avecGenre = reponse.rows.map((ligne) => ({ ligne, genre: genreDeLigne(ligne.team) }));
  if (mode.afficherNoms === true) {
    return { ...reponse, rows: avecGenre.map(({ ligne, genre }) => ({ ...ligne, kind: genre })) };
  }
  const rang: Record<GenreDeLigne, number> = { product: 0, no_team: 1, team: 2 };
  const cles = avecGenre.map((e) => ({ ...e, id: e.genre === "team" ? identifiantEquipe(e.ligne.team as string) : "" }));
  cles.sort((a, b) => rang[a.genre] - rang[b.genre] || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return {
    ...reponse,
    columns: reponse.columns.filter((c) => c !== "team"),
    rows: cles.map(({ ligne, genre }) => ({ ...Object.fromEntries(Object.entries(ligne).filter(([c]) => c !== "team")), kind: genre })),
  };
}

export function servirPanneau(panneau: PanneauComplet, _mode: ModeDonnees): PanneauComplet {
  return panneau;
}
