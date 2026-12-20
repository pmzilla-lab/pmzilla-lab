// The data of the documents of a release (BR30, BR32, BR34), composed from the release and its copied model only: dates, times, durations, ranks, counts and
// codes (roles, milestones, sessions, rules, criteria, reasons), never a catalogue text, a flow, an epic, a team, a capacity or a load. The documents route serves
// them; the front composes the documents from them with one catalogue.
import { composerAgenda } from "./agenda.ts";
import type { SessionModele } from "./agenda.ts";
import { composerCalendrierAnnuel } from "./calendrier-annuel.ts";
import type { ReleaseDuCalendrier } from "./calendrier-annuel.ts";
import type { DonneesDocuments } from "./documents.ts";
import { ROLES_DU_MODELE } from "./modele.ts";

// The parts of the model this composition reads (the model is validated before, by validerModele; the agenda and the criteria are optional there).
interface ModeleDocuments {
  levels: number;
  timeZone: string;
  groups?: { level3: number };
  roles: Record<string, { active: boolean }>;
  syncs: Record<string, { durationMinutes: number; firstDurationMinutes: number } | undefined>;
  event?: { days: number; startTime: string; endOfDay: string; mode: string; sessions: SessionModele[][]; rulesOfPlay?: string[] };
  readiness?: { criteria: string[] };
}

// The number of groups an agenda repeats a session for: the groups of level 3 of a three-level model, otherwise the value streams the release covers (the
// level-2 groups, never a count of the model), at least one.
function nombreDeGroupes(modele: ModeleDocuments, release: { valueStreamIds?: readonly string[] }): number {
  const niveau3 = modele.levels === 3 ? (modele.groups?.level3 ?? 0) : 0;
  return Math.max(1, niveau3 > 0 ? niveau3 : (release.valueStreamIds?.length ?? 0));
}

export function composerDonneesDocuments(entree: {
  modele: unknown;
  release: ReleaseDuCalendrier & { valueStreamIds?: readonly string[] };
  sequence: number;
  feries: readonly string[];
}): DonneesDocuments {
  const modele = entree.modele as ModeleDocuments;
  const cycle = composerCalendrierAnnuel({ modele: entree.modele, releases: [entree.release], feries: entree.feries }).cycles[0]!;
  const evenement = modele.event;
  const date = entree.release.dateEvenement;
  // Without an event date there is no day to date: the agenda is empty.
  const jours =
    evenement === undefined || date === null
      ? []
      : composerAgenda({
          startTime: evenement.startTime,
          endOfDay: evenement.endOfDay,
          groups: nombreDeGroupes(modele, entree.release),
          days: evenement.sessions.map((sessions) => ({ sessions })),
          eventDate: date,
          feries: entree.feries,
        }).days;
  return {
    release: { id: entree.release.id },
    eventDate: date,
    sequence: entree.sequence,
    timeZone: modele.timeZone,
    agenda: { mode: evenement?.mode ?? null, rules: [...(evenement?.rulesOfPlay ?? [])], days: jours },
    milestones: cycle.jalons.map((j) => ({ milestone: j.label, role: j.role, date: j.date, necessity: j.necessity, code: j.code ?? null })),
    syncs: cycle.synchros.map((s) => {
      const reglage = modele.syncs[s.type === "program" ? "program" : s.level === 3 ? "groupLevel3" : "group"];
      return {
        kind: s.type,
        level: s.level ?? null,
        date: s.date,
        // The model holds no start time for a sync: the occurrence is a day entry in the calendar files.
        start: null,
        minutes: reglage === undefined ? null : s.iteration === 1 ? reglage.firstDurationMinutes : reglage.durationMinutes,
        code: s.code ?? null,
      };
    }),
    readiness: { date: cycle.jalons.find((j) => j.label === "readinessReview")?.date ?? null, criteria: [...(modele.readiness?.criteria ?? [])] },
    roles: ROLES_DU_MODELE.filter((r) => modele.roles[r]?.active === true),
  };
}
