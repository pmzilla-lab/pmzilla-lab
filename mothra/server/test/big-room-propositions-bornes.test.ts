// Three scenarios added by Ada on 2026-12-15 (design BR3, BR27, BR33; spec of mothra-bigroom-preparation): "Inactive sync out of order", "Holidays and leave
// periods move no proposed cycle" and "Last cycle beyond the year". Level U, invented dates, written by the tester agent without changing any existing test.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: a leave period of the model is { from, to } (as in the synthetic model);
// the iteration length is the neutral setting of 14 days; the request year is 2027 and the first cycle starts on its first Monday (4 January).
import assert from "node:assert/strict";
import { test } from "node:test";

import { composerCalendrierAnnuel, validerModele, verifierCalendrier } from "@mothra/contract/big-room";
import { avec, cataloguesSynthetiques, modeleDeuxNiveaux, modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter } from "./big-room-aide-propositions.ts";

const PROPOSITION_ANNEE = (annee: string) => `${BASE}/annual-calendar/proposal?year=${annee}`;
type Cycle = { debut: string; fin: string; iterations: Array<{ debut: string; fin: string }> };
const proposer = async (modele: Record<string, unknown>, feries: Record<string, string[]>, annee = "2027") => {
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modele), ecrire({ calendars: feries }));
  const r = await app.inject({ method: "GET", url: PROPOSITION_ANNEE(annee), headers: ORGANISATEUR });
  await app.close();
  return r;
};
const jour = (weekday: string, weekOfIteration: number, active: boolean) => ({ active, weekday, weekOfIteration, durationMinutes: 30, firstDurationMinutes: 45 });

// Scenario "Inactive sync out of order".
test("Inactive sync out of order: the model is valid and each iteration holds the two group syncs, no Program Sync", () => {
  const modele = avec(modeleDeuxNiveaux(), (m) => {
    m.levels = 3;
    m.groups = { level3: 2 };
    m.syncs.group = jour("monday", 2, true);
    m.syncs.groupLevel3 = jour("tuesday", 2, true);
    m.syncs.program = jour("monday", 1, false);
  });
  const verdict = validerModele(modele, cataloguesSynthetiques()) as { ok: boolean; code?: string; positions?: string[] };
  assert.equal(verdict.ok, true, JSON.stringify(verdict));
  const iterations = [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }];
  const { cycles } = composerCalendrierAnnuel({ modele, releases: [{ id: "r1", debut: "2027-01-04", fin: "2027-01-29", iterations, dateEvenement: null }], feries: [] }) as unknown as {
    cycles: Array<{ synchros: Array<{ type: string; iteration: number; level?: number | null }> }>;
  };
  const synchros = cycles[0]!.synchros;
  assert.ok(!synchros.some((o) => o.type === "program"), "no Program Sync occurrence: it is inactive");
  for (const rang of [1, 2]) {
    assert.deepEqual(synchros.filter((o) => o.iteration === rang).map((o) => [o.type, o.level ?? null]), [["group", 2], ["group", 3]], `iteration ${rang}`);
  }
});

// Scenario "Holidays and leave periods move no proposed cycle".
test("Holidays and leave periods move no proposed cycle: the proposal is the same with and without them", async () => {
  const sans = await proposer(modeleUnNiveau(), { "cal-a": [] });
  const avecEux = await proposer(avec(modeleUnNiveau(), (m) => { m.leavePeriods = [{ from: "2027-01-18", to: "2027-01-29" }]; }), { "cal-a": ["2027-01-04"] });
  assert.equal(sans.statusCode, 200, sans.body);
  assert.equal(avecEux.statusCode, 200, avecEux.body);
  assert.deepEqual(avecEux.json(), sans.json());
  const { releases: cycles } = sans.json() as { releases: Cycle[] };
  assert.equal(cycles[0]!.debut, "2027-01-04", "guard: the first Monday is the holiday of the second request, yet it starts the first cycle");
  assert.deepEqual(cycles[0]!.iterations[1], { debut: "2027-01-18", fin: "2027-01-29" }, "guard: the second iteration is the one the leave period covers");
});

// Scenario "Last cycle beyond the year".
test("Last cycle beyond the year: 200, every cycle of the cadence, iterations cut at 31 December, each cycle passes the calendar checks", async () => {
  const cadence = [20, 10, 10];
  const r = await proposer(avec(modeleUnNiveau(), (m) => { m.cadence = { iterationsPerCycle: cadence, transitionIterations: 0, eventWeekWithoutIteration: false }; }), { "cal-a": [] });
  assert.equal(r.statusCode, 200, r.body);
  const { releases: cycles } = r.json() as { releases: Cycle[] };
  assert.deepEqual(cycles.map((c) => c.iterations.length), cadence, "every cycle of the cadence, in its order");
  const toutes = cycles.flatMap((c) => c.iterations);
  assert.ok(toutes.some((i) => i.debut.startsWith("2028")), "guard: the cadence does cross the year");
  for (const it of toutes) assert.equal(it.fin.slice(0, 4), it.debut.slice(0, 4), `iteration ${it.debut} to ${it.fin} ends after 31 December of its start year`);
  const finsAnnee = toutes.filter((i) => i.fin.endsWith("-12-31"));
  assert.ok(finsAnnee.length > 0, "guard: one iteration is cut on 31 December");
  for (const c of cycles) {
    c.iterations.forEach((it, k) => {
      const suivante = c.iterations[k + 1];
      if (suivante === undefined || !it.fin.endsWith("-12-31")) return;
      let attendu = Date.parse(`${it.fin}T00:00:00Z`) + 86_400_000;
      while ([0, 6].includes(new Date(attendu).getUTCDay())) attendu += 86_400_000;
      assert.equal(suivante.debut, new Date(attendu).toISOString().slice(0, 10), "the iteration following one ended on 31 December starts on the next working day");
    });
    assert.deepEqual(verifierCalendrier({ debut: c.debut, fin: c.fin, iterations: c.iterations }), { ok: true }, `cycle ${c.debut}`);
  }
});
