// The event agenda of a release (BR30): the times computed from the start time and the durations of the session templates of the model. A pure function, no
// clock: the same input gives the same answer and the input is never modified. A day that passes the end of day gives the warning code, never a cut.
import { JOUR_MS, enDate, enMs, ouvrable } from "./dates.ts";

export const AVERTISSEMENT_DEPASSEMENT = "agenda_overrun";

export interface SessionModele {
  session: string;
  minutes: number;
  role: string;
  audience: readonly string[];
  // Repeated once per group: the duration is multiplied by the number of groups.
  perGroup: boolean;
}
export interface SessionPlacee {
  session: string;
  start: string;
  end: string;
  minutes: number;
  role: string;
  audience: string[];
}
export interface JourAgenda {
  // Present only when the input gave the date of the event.
  date?: string;
  sessions: SessionPlacee[];
  warnings: string[];
}
export interface EntreeAgenda {
  startTime: string;
  endOfDay: string;
  groups: number;
  days: ReadonlyArray<{ sessions: readonly SessionModele[] }>;
  // The first day of the event and the holidays: the following days are the next working days. Absent, the days carry no date.
  eventDate?: string | null;
  feries?: readonly string[];
}

const enMinutes = (heure: string): number => {
  const [h, m] = heure.split(":").map(Number);
  return (h ?? 0) * 60 + (m ?? 0);
};
const enHeure = (minutes: number): string => String(Math.floor(minutes / 60)).padStart(2, "0") + ":" + String(minutes % 60).padStart(2, "0");

export function composerAgenda(entree: EntreeAgenda): { days: JourAgenda[] } {
  const debut = enMinutes(entree.startTime);
  const fin = enMinutes(entree.endOfDay);
  const groupes = Math.max(1, Math.trunc(entree.groups));
  const feries = new Set(entree.feries ?? []);
  const dateDuDebut = entree.eventDate ?? null;
  let jour = dateDuDebut === null ? 0 : enMs(dateDuDebut);
  const days = entree.days.map((j, rang): JourAgenda => {
    if (dateDuDebut !== null && rang > 0) {
      jour += JOUR_MS;
      while (!ouvrable(jour, feries)) jour += JOUR_MS;
    }
    let courant = debut;
    const sessions = j.sessions.map((s): SessionPlacee => {
      const minutes = s.perGroup ? s.minutes * groupes : s.minutes;
      const placee: SessionPlacee = { session: s.session, start: enHeure(courant), end: enHeure(courant + minutes), minutes, role: s.role, audience: [...s.audience] };
      courant += minutes;
      return placee;
    });
    return { ...(dateDuDebut === null ? {} : { date: enDate(jour) }), sessions, warnings: courant > fin ? [AVERTISSEMENT_DEPASSEMENT] : [] };
  });
  return { days };
}
