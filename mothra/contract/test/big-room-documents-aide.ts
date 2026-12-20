// Shared helper of the tests of mothra-bigroom-event-documents (task 5.1, tester agent). Level U: invented identifiers, dates, roles; no file, no database.
// SHAPE PINNED HERE (assumption of the tester, to confirm and never to weaken). The documents data, as the route of task 5.4 serves it (codes, dates,
// numbers, no catalogue text), is:
//   { release: { id }, eventDate, sequence, timeZone,
//     agenda: { days: [{ date, sessions: [{ session, start, end, role, audience: string[] }], warnings: string[] }] },
//     milestones: [{ milestone, role, date, necessity }], syncs: [{ kind: "group" | "program", level: 2 | 3 | null, date, start, minutes, code? }],
//     readiness: { date, criteria: string[] }, roles: string[] }
// The agenda input of `composerAgenda` is { startTime, endOfDay, groups, days: [{ sessions: [{ session, minutes, role, audience, perGroup }] }] }.
// A catalogue is a flat record read by key; the test catalogue answers "<language>|<key>" for any key, so a text of another language is detectable.
import * as pur from "../src/big-room/pur.ts";

export const SENTINELLE = "SENTINELLE-EQUIPE-NE-DOIT-JAMAIS-SORTIR";
export const pures = pur as unknown as Record<string, ((...a: any[]) => any) | undefined>;
export function fonction(nom: string): (...a: any[]) => any {
  const f = pures[nom];
  if (typeof f !== "function") throw new Error(`${nom} is not exported by contract/src/big-room/pur.ts`);
  return f;
}
export const catalogue = (langue: "en" | "fr"): Record<string, string> =>
  new Proxy({}, { get: (_c, cle) => (typeof cle === "string" ? `${langue}|${cle}` : undefined) }) as Record<string, string>;

export const donnees = (surcharge: Record<string, unknown> = {}): Record<string, any> => ({
  release: { id: "11111111-2222-4333-8444-555555555555" },
  eventDate: "2027-03-08",
  sequence: 0,
  timeZone: "UTC",
  agenda: {
    days: [{
      date: "2027-03-08",
      sessions: [
        { session: "opening", start: "09:00", end: "09:30", role: "organiser", audience: ["all"] },
        { session: "planReview", start: "09:30", end: "10:00", role: "teamFacilitator", audience: ["teamMember"] },
      ],
      warnings: [],
    }],
  },
  milestones: [
    { milestone: "announcement", role: "organiser", date: "2027-02-08", necessity: "mandatory" },
    { milestone: "rankedList", role: "productLead", date: "2027-02-15", necessity: "mandatory" },
    { milestone: "readinessReview", role: "organiser", date: "2027-03-01", necessity: "recommended" },
  ],
  syncs: [{ kind: "program", level: null, date: "2027-03-24", start: "10:00", minutes: 60 }],
  readiness: { date: "2027-03-01", criteria: ["criterionOne", "criterionTwo"] },
  roles: ["organiser", "productLead", "teamFacilitator", "teamMember"],
  teamName: SENTINELLE,
  ...surcharge,
});
export const dates = (iso: string, jours: number): string => new Date(Date.parse(`${iso}T00:00:00Z`) + jours * 86400000).toISOString().slice(0, 10);
