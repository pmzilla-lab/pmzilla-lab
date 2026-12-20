// The annual calendar of the big room planning (BR27): for each release, its event date, the warnings, the milestones and the sync occurrences, composed by
// the pure functions of this folder from the model (the copy kept by the release) and the holidays of the organiser's calendar.
import { avertissementsDateEvenement } from "./evenement.ts";
import type { AvertissementEvenement } from "./evenement.ts";
import { placerJalons } from "./jalons.ts";
import type { JalonPlace } from "./jalons.ts";
import { placerSynchros } from "./synchros.ts";
import type { OccurrenceSynchro, SynchroConfiguree } from "./synchros.ts";
import type { Conge } from "./dates.ts";

export interface ReleaseDuCalendrier {
  id: string;
  debut: string;
  fin: string;
  iterations: ReadonlyArray<{ debut: string; fin: string }>;
  dateEvenement: string | null;
}
export interface JalonDuCalendrier extends JalonPlace {
  role: string;
  necessity: string;
}
export interface CycleDuCalendrier extends ReleaseDuCalendrier {
  avertissements: AvertissementEvenement[];
  jalons: JalonDuCalendrier[];
  synchros: OccurrenceSynchro[];
}

// The parts of the model this composition reads (the model is validated before, by validerModele).
interface ModeleLu {
  levels: number;
  leavePeriods: Conge[];
  milestones: Array<{ label: string; role: string; offsetDays: number; anchor: string | null; necessity: string }>;
  syncs: { group: SynchroConfiguree; groupLevel3?: SynchroConfiguree; program: SynchroConfiguree };
}

export function composerCalendrierAnnuel(entree: { modele: unknown; releases: readonly unknown[]; feries: readonly string[] }): { cycles: CycleDuCalendrier[] } {
  const modele = entree.modele as ModeleLu;
  const conges = modele.leavePeriods;
  const cycles = (entree.releases as readonly ReleaseDuCalendrier[]).map((release): CycleDuCalendrier => {
    const date = release.dateEvenement;
    const jalons: JalonDuCalendrier[] =
      date === null
        ? []
        : placerJalons({ debutEvenement: date, jalons: modele.milestones, feries: entree.feries, conges }).map((place, rang) => ({
            ...place,
            role: modele.milestones[rang]!.role,
            necessity: modele.milestones[rang]!.necessity,
          }));
    return {
      ...release,
      avertissements: date === null ? [] : avertissementsDateEvenement({ date, feries: entree.feries, conges }),
      jalons,
      synchros: placerSynchros({ levels: modele.levels, iterations: release.iterations, syncs: modele.syncs, feries: entree.feries, conges }),
    };
  });
  return { cycles };
}
