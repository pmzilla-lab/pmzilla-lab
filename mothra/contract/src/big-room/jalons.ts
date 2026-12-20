// Preparation milestones (BR29): placed in calendar days before the first day of the event, then moved earlier only.
import { JOURS_ANGLAIS, JOUR_MS, dansConge, enDate, enMs, ouvrable } from "./dates.ts";
import type { Conge } from "./dates.ts";

export const JALON_NON_PLACABLE = "milestone_unplaceable";
const BORNE_JOURS = 365;

export interface JalonAPlacer {
  label: string;
  offsetDays: number;
  anchor: string | null;
}
export interface JalonPlace {
  label: string;
  date: string | null;
  code?: typeof JALON_NON_PLACABLE;
}

// Date = D minus the offset; then, repeated until the date no longer moves: back to the anchor weekday (the same day counts), before the leave period that
// holds it, back to the previous working day. Every step moves earlier, so the placement ends; a date more than 365 days before D has no date and the code.
export function placerJalons(entree: { debutEvenement: string; jalons: readonly JalonAPlacer[]; feries: readonly string[]; conges: readonly Conge[] }): JalonPlace[] {
  const feries = new Set(entree.feries);
  const debut = enMs(entree.debutEvenement);
  return entree.jalons.map((jalon): JalonPlace => {
    const impossible: JalonPlace = { label: jalon.label, date: null, code: JALON_NON_PLACABLE };
    const ancre = jalon.anchor === null ? null : JOURS_ANGLAIS.indexOf(jalon.anchor as (typeof JOURS_ANGLAIS)[number]);
    if (ancre === -1) return impossible;
    let courant = debut - jalon.offsetDays * JOUR_MS;
    for (;;) {
      if (debut - courant > BORNE_JOURS * JOUR_MS) return impossible;
      let suivant = courant;
      if (ancre !== null) while (new Date(suivant).getUTCDay() !== ancre) suivant -= JOUR_MS;
      const conge = entree.conges.find((c) => dansConge(enDate(suivant), [c]));
      if (conge !== undefined) suivant = enMs(conge.from) - JOUR_MS;
      while (!ouvrable(suivant, feries) && debut - suivant <= BORNE_JOURS * JOUR_MS) suivant -= JOUR_MS;
      if (suivant === courant) return { label: jalon.label, date: enDate(courant) };
      courant = suivant;
    }
  });
}
