// Unit tests of the code of mothra-bigroom-event-documents written with it (the agent's own tests: the acceptance tests are the tester's). Level U: invented
// values, a model built here, no file, no database. They cover what the acceptance tests leave open: the data of the documents composed from a model, the dated
// days of the agenda, and the two optional keys of the model (event, readiness).
import assert from "node:assert/strict";
import { test } from "node:test";

import { composerAgenda, composerDonneesDocuments, validerModele } from "../src/big-room/pur.ts";

const ROLES = ["organiser", "sponsor", "productLead", "groupRepresentative", "teamBacklogLead", "teamFacilitator", "teamMember"];
const catalogue = (): { en: Record<string, string>; fr: Record<string, string> } => {
  const c: Record<string, string> = {
    "bigRoom.label.cycle.cycle": "x", "bigRoom.label.iteration.iteration": "x", "bigRoom.label.level2.group": "x", "bigRoom.label.milestone.announcement": "x",
    "bigRoom.doc.session.opening": "x", "bigRoom.doc.session.planReview": "x", "bigRoom.doc.criterion.criterionOne": "x",
  };
  for (const r of ROLES) c[`bigRoom.label.${r}.${r}`] = "x";
  return { en: c, fr: { ...c } };
};
const modele = (): Record<string, any> => ({
  levels: 2,
  groups: { level3: 0 },
  labels: { cycle: "cycle", iteration: "iteration", level2: "group" },
  cadence: { iterationsPerCycle: [2], transitionIterations: 0, eventWeekWithoutIteration: false },
  timeZone: "Europe/Paris",
  calendars: { organiser: "cal-a" },
  leavePeriods: [],
  roles: Object.fromEntries(ROLES.map((r) => [r, { active: r !== "sponsor", label: r }])),
  milestones: [{ label: "announcement", role: "organiser", offsetDays: 7, anchor: null, necessity: "mandatory" }],
  syncs: {
    group: { active: true, weekday: "tuesday", weekOfIteration: 2, durationMinutes: 30, firstDurationMinutes: 45 },
    program: { active: true, weekday: "wednesday", weekOfIteration: 2, durationMinutes: 60, firstDurationMinutes: 90 },
  },
  event: {
    days: 2, startTime: "09:00", endOfDay: "17:00", mode: "hybrid",
    sessions: [
      [{ session: "opening", minutes: 30, role: "organiser", audience: ["all"], perGroup: false }, { session: "planReview", minutes: 10, role: "teamFacilitator", audience: ["teamMember", "level2"], perGroup: true }],
      [{ session: "opening", minutes: 15, role: "organiser", audience: ["all"], perGroup: false }],
    ],
    rulesOfPlay: ["roam"],
  },
  readiness: { criteria: ["criterionOne"] },
});
const release = (dateEvenement: string | null, flux: string[] = ["a", "b"]) => ({
  id: "r1", debut: "2027-03-12", fin: "2027-04-22", dateEvenement, valueStreamIds: flux,
  iterations: [{ debut: "2027-03-12", fin: "2027-03-25" }, { debut: "2027-03-26", fin: "2027-04-08" }],
});

test("the data of the documents hold the dated agenda, the milestones, the syncs with their durations, the readiness date and the active roles", () => {
  const d = composerDonneesDocuments({ modele: modele(), release: release("2027-03-26"), sequence: 2, feries: [] });
  assert.equal(d.sequence, 2);
  assert.equal(d.timeZone, "Europe/Paris");
  assert.equal(d.eventDate, "2027-03-26");
  // Two value streams covered: the plan review of ten minutes lasts twenty; the second day is the next working day (a Friday, then a Monday).
  assert.deepEqual(d.agenda.days.map((j) => j.date), ["2027-03-26", "2027-03-29"]);
  assert.deepEqual(d.agenda.days[0]!.sessions.map((s) => [s.session, s.start, s.end]), [["opening", "09:00", "09:30"], ["planReview", "09:30", "09:50"]]);
  assert.equal(d.agenda.mode, "hybrid");
  assert.deepEqual(d.agenda.rules, ["roam"]);
  assert.deepEqual(d.milestones.map((m) => [m.milestone, m.role, m.date]), [["announcement", "organiser", "2027-03-19"]]);
  assert.deepEqual(d.syncs.map((s) => [s.kind, s.minutes]), [["group", 45], ["program", 90], ["group", 30], ["program", 60]]);
  assert.ok(d.syncs.every((s) => s.start === null));
  assert.equal(d.readiness.date, null);
  assert.deepEqual(d.readiness.criteria, ["criterionOne"]);
  assert.ok(!d.roles.includes("sponsor") && d.roles.includes("organiser"));
});

test("the following days of the event skip a holiday, and no event date gives no day and no milestone", () => {
  const d = composerDonneesDocuments({ modele: modele(), release: release("2027-03-25"), sequence: 0, feries: ["2027-03-26"] });
  assert.deepEqual(d.agenda.days.map((j) => j.date), ["2027-03-25", "2027-03-29"]);
  const sans = composerDonneesDocuments({ modele: modele(), release: release(null), sequence: 0, feries: [] });
  assert.deepEqual(sans.agenda.days, []);
  assert.deepEqual(sans.milestones, []);
});

test("a model without event nor readiness still gives data, with an empty agenda and no criterion", () => {
  const m = modele();
  delete m.event;
  delete m.readiness;
  const d = composerDonneesDocuments({ modele: m, release: release("2027-03-26"), sequence: 0, feries: [] });
  assert.deepEqual(d.agenda, { mode: null, rules: [], days: [] });
  assert.deepEqual(d.readiness.criteria, []);
});

test("the agenda dates only when it is given the event date", () => {
  const entree = { startTime: "09:00", endOfDay: "17:00", groups: 1, days: [{ sessions: [] }] };
  assert.equal("date" in composerAgenda(entree).days[0]!, false);
  assert.equal(composerAgenda({ ...entree, eventDate: "2027-03-26" }).days[0]!.date, "2027-03-26");
});

test("the model accepts the optional event and readiness keys, and refuses a session outside the catalogues, a wrong day count and a free text criterion", () => {
  assert.deepEqual(validerModele(modele(), catalogue()), { ok: true });
  const sans = modele();
  delete sans.event;
  delete sans.readiness;
  assert.deepEqual(validerModele(sans, catalogue()), { ok: true });
  const inconnue = modele();
  inconnue.event.sessions[0][0].session = "karaoke";
  assert.deepEqual(validerModele(inconnue, catalogue()), { ok: false, code: "BIG_ROOM_MODEL_INVALID", positions: ["event.sessions.0.0.session"] });
  const jours = modele();
  jours.event.days = 3;
  assert.deepEqual(validerModele(jours, catalogue()), { ok: false, code: "BIG_ROOM_MODEL_INVALID", positions: ["event.sessions"] });
  const libre = modele();
  libre.readiness.criteria = ["a free sentence"];
  libre.event.startTime = "9h";
  assert.deepEqual(validerModele(libre, catalogue()), { ok: false, code: "BIG_ROOM_MODEL_INVALID", positions: ["event.startTime", "readiness.criteria"] });
});
