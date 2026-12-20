// Synthetic big room models and catalogues for the tests of mothra-bigroom-event-plan (task 4.1; written first by the tester agent, without reading the
// code). Level U helper: no file, no database. Every value is invented; no organisation material (design BR35).
// SHAPE PINNED HERE, in this one place (assumption of the tester not settled by the spec, to confirm and never to weaken: if the closed schema of task 4.2
// names a key otherwise, this file is the single place to correct). The model of THIS change holds: levels (1 to 3), groups (count per level), labels
// (notion -> catalogue variant, checked against the key `bigRoom.label.<notion>.<variant>` of both catalogues), cadence, timeZone, calendars (opaque codes),
// leavePeriods ({ from, to }), roles ({ active, label }), milestones ({ label, role, offsetDays, anchor, necessity }) and syncs (group, program: { active,
// weekday, weekOfIteration, durationMinutes, firstDurationMinutes }). Event times, agenda and documents belong to later changes and add their keys then.
// The holiday data file is { "calendars": { "<opaque code>": ["YYYY-MM-DD", ...] } } (design BR9).
export type Modele = Record<string, unknown>;
export type Catalogues = { en: Record<string, string>; fr: Record<string, string> };

export const SENTINELLE_VALEUR = "SENTINELLE-NE-DOIT-JAMAIS-SORTIR";

const VARIANTES: Record<string, string[]> = {
  cycle: ["cycle", "quarter", "period"],
  iteration: ["iteration", "sprint"],
  level2: ["group", "domain", "valueStream"],
  level3: ["domain", "valueStream"],
  organiser: ["organiser"],
  sponsor: ["sponsor"],
  productLead: ["productLead"],
  groupRepresentative: ["groupRepresentative"],
  teamBacklogLead: ["teamBacklogLead"],
  teamFacilitator: ["teamFacilitator"],
  teamMember: ["teamMember"],
  milestone: ["announcement", "rankedList", "lowerItems", "netCapacity", "cutLine", "readinessReview"],
};

// Catalogues holding exactly the variants above, both languages: the validator is given these, never the real catalogues of the front.
export function cataloguesSynthetiques(): Catalogues {
  const en: Record<string, string> = {};
  const fr: Record<string, string> = {};
  for (const [notion, variantes] of Object.entries(VARIANTES)) {
    for (const v of variantes) {
      en[`bigRoom.label.${notion}.${v}`] = `${v} (en)`;
      fr[`bigRoom.label.${notion}.${v}`] = `${v} (fr)`;
    }
  }
  return { en, fr };
}

const ROLES_ACTIFS = ["organiser", "sponsor", "productLead", "teamBacklogLead", "teamFacilitator", "teamMember"];

// The synthetic example model of design BR35: one level, no sync, no leave period, six milestones D-28, D-21, D-14, D-14, D-7, D-7, no anchor.
export function modeleUnNiveau(): Modele {
  const roles: Record<string, { active: boolean; label: string }> = {};
  for (const r of [...ROLES_ACTIFS, "groupRepresentative"]) roles[r] = { active: ROLES_ACTIFS.includes(r), label: r };
  const jalon = (label: string, role: string, offsetDays: number, necessity: string) => ({ label, role, offsetDays, anchor: null, necessity });
  return {
    levels: 1,
    groups: { level3: 0 },
    labels: { cycle: "cycle", iteration: "iteration", level2: "group" },
    cadence: { iterationsPerCycle: [6, 6, 6, 6], transitionIterations: 0, eventWeekWithoutIteration: false },
    timeZone: "Europe/Paris",
    calendars: { organiser: "cal-a" },
    leavePeriods: [],
    roles,
    milestones: [
      jalon("announcement", "organiser", 28, "mandatory"),
      jalon("rankedList", "productLead", 21, "mandatory"),
      jalon("lowerItems", "teamBacklogLead", 14, "mandatory"),
      jalon("netCapacity", "teamBacklogLead", 14, "mandatory"),
      jalon("cutLine", "productLead", 7, "mandatory"),
      jalon("readinessReview", "organiser", 7, "recommended"),
    ],
    syncs: {
      group: { active: false, weekday: "tuesday", weekOfIteration: 2, durationMinutes: 30, firstDurationMinutes: 30 },
      program: { active: false, weekday: "wednesday", weekOfIteration: 2, durationMinutes: 60, firstDurationMinutes: 60 },
    },
  };
}

// Two levels (the level-2 groups are the value streams covered by a release, no count in the model: R-20261215-114 (1)), group sync on Tuesday and Program Sync on Wednesday of week 2 of each iteration, both active (scenario "Two levels").
export function modeleDeuxNiveaux(): Modele {
  const m = structuredClone(modeleUnNiveau()) as Record<string, any>;
  m.levels = 2;
  m.groups = { level3: 0 };
  m.roles.groupRepresentative.active = true;
  m.syncs.group.active = true;
  m.syncs.program.active = true;
  return m;
}

export function avec(modele: Modele, modification: (m: Record<string, any>) => void): Modele {
  const copie = structuredClone(modele) as Record<string, any>;
  modification(copie);
  return copie;
}
