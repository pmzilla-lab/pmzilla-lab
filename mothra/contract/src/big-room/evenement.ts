// The event date of a release (BR27): the proposal and the warnings. Pure functions, never a refusal.
import { JOUR_MS, dansConge, enDate, enMs, lundiDe } from "./dates.ts";
import type { Conge } from "./dates.ts";

export const AVERTISSEMENTS_EVENEMENT = ["event_on_holiday", "event_in_leave_period"] as const;
export type AvertissementEvenement = (typeof AVERTISSEMENTS_EVENEMENT)[number];

// The first working day (Monday to Friday, not a day of the calendar) of the week before the first day of the next cycle; null when that week holds none.
// The leave periods are not read here: they give a warning on the date chosen, never a different proposal.
export function proposerDateEvenement(entree: { debutCycleSuivant: string; feries: readonly string[]; conges: readonly Conge[] }): string | null {
  const feries = new Set(entree.feries);
  const lundi = lundiDe(enMs(entree.debutCycleSuivant)) - 7 * JOUR_MS;
  for (let k = 0; k < 5; k += 1) {
    const jour = enDate(lundi + k * JOUR_MS);
    if (!feries.has(jour)) return jour;
  }
  return null;
}

export function avertissementsDateEvenement(entree: { date: string; feries: readonly string[]; conges: readonly Conge[] }): AvertissementEvenement[] {
  const sortie: AvertissementEvenement[] = [];
  if (entree.feries.includes(entree.date)) sortie.push("event_on_holiday");
  if (dansConge(entree.date, entree.conges)) sortie.push("event_in_leave_period");
  return sortie;
}
