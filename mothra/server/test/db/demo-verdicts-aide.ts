// Verdicts of the demo (mothra-public-demo-rebondine, R-835; design D6): each one is read through the real calculation of the server (creerCalculCorps) on the
// throwaway database loaded with the demo profile. Teams are designated by their position in the organisation file, as in the seed. No verdict is computed here.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesPostgres } from "../../src/db/base.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { creerCalculCorps } from "../../src/fiches/corps.ts";
import { contrat } from "../aide.ts";
import type { BaseJetable } from "./base-jetable.ts";
import { creerBaseJetable } from "./base-jetable.ts";

export interface Expected {
  kind: "lead_cycle_h1" | "lead_cycle_h5" | "backlog_h2" | "wip_age" | "wip_cycle_time";
  position: readonly [number, number] | "product";
  verdict: "confirmed" | "refuted" | "contradicted";
}

export async function createDemoBase(): Promise<BaseJetable> {
  return creerBaseJetable(lireEnvironnement(), undefined, { demo: true });
}

interface Threshold {
  code: string;
  value: number;
  setOn: string;
}

export interface SeededSheet {
  chart: Expected["kind"];
  scope: string;
}

// What the demo seed records and creates, never a copy kept by the test: the real seed is run against a client that only notes what it
// posts to the threshold route and to the sheet route.
export async function noteSeed(today: string): Promise<{ thresholds: Threshold[]; sheets: SeededSheet[] }> {
  const { semer } = await import("../../../outils/graine.ts");
  const thresholds: Threshold[] = [];
  const sheets: SeededSheet[] = [];
  await semer(async (q) => {
    if (q.methode === "GET") return { statut: 200, corps: { thresholds: [], sheets: [] } };
    if (q.url === "/api/thresholds") thresholds.push(q.corps as Threshold);
    if (q.url === "/api/sheets") sheets.push(q.corps as SeededSheet);
    return { statut: 201, corps: { id: "noted" } };
  }, today);
  return { thresholds, sheets };
}

function scopeOf(position: Expected["position"]): string {
  if (position === "product") return "product";
  const organisation = JSON.parse(readFileSync(new URL("../../../../tests/mothra_donnees/demo_organisation.json", import.meta.url), "utf8")) as {
    value_streams: Array<{ equipes: string[] }>;
  };
  const name = organisation.value_streams[position[0]]?.equipes[position[1]];
  assert.ok(name !== undefined, "position out of the organisation file: " + JSON.stringify(position));
  return "team." + identifiantEquipe(name);
}

// The verdict of each sheet, on its own data and the thresholds fixed in advance: no team is read against another.
export async function computeVerdicts(base: BaseJetable, sheets: readonly SeededSheet[]): Promise<string[]> {
  const config = base.configuration();
  const access = creerAccesPostgres(config);
  const store = creerAccesStockage(config);
  try {
    const today = new Date().toISOString().slice(0, 10);
    if ((await store.seuils()).length === 0) {
      for (const t of (await noteSeed(today)).thresholds) await store.ajouterSeuil({ ...t, setBy: "author-1", setByRole: "author" });
    }
    // lireSeuil null: masking off, as when the demo opens.
    const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => null, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
    const verdicts: string[] = [];
    for (const { chart, scope } of sheets) {
      const id = await store.creer({ chart, scope, dataDate: today, createdBy: "agile-lead-1" });
      const body = (await compute.calculerCorps({ id, chart, scope, dataDate: today })) as unknown as { verdict: string };
      verdicts.push(body.verdict);
    }
    return verdicts;
  } finally {
    await store.fermer();
    await access.fermer();
  }
}

// Every sheet is read before the assertion, so one run names every verdict that differs.
export async function assertVerdicts(base: BaseJetable, expected: readonly Expected[]): Promise<void> {
  const verdicts = await computeVerdicts(base, expected.map((e) => ({ chart: e.kind, scope: scopeOf(e.position) })));
  const line = (e: Expected, verdict: string | undefined) => [e.kind, JSON.stringify(e.position), verdict].join(" ");
  assert.deepEqual(expected.map((e, i) => line(e, verdicts[i])), expected.map((e) => line(e, e.verdict)));
}
