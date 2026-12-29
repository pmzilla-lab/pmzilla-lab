// Change mothra-conviction-hypothesis-criterion, slice 0, task 2.1 (design D0, W29): the renaming of the sheet-chart list, written before the code.
// Scenario: none (a renaming has no behaviour). Static reading of the sources of the three packages and of the seed tool, never of the tests:
// the existing tests that import the old names are renamed by the same branch (reported to the orchestrator and to the reviewer, never changed here).
// Replaces: nothing. Removal: permanent (the old names must not come back).
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

const RACINE = new URL("../../", import.meta.url).pathname; // mothra/
const DOSSIERS_SOURCES = ["contract/src", "server/src", "front/src", "front/scripts", "outils"];
const ANCIENS_NOMS = ["GRAPHIQUES_DE_FICHE", "GraphiqueDeFiche", "estGraphiqueDeFiche"];

function sources(dossier: string): string[] {
  const sortie: string[] = [];
  for (const nom of readdirSync(dossier)) {
    if (nom === "node_modules") continue;
    const chemin = join(dossier, nom);
    if (statSync(chemin).isDirectory()) sortie.push(...sources(chemin));
    else if (/\.(ts|tsx|mjs)$/.test(nom)) sortie.push(chemin);
  }
  return sortie;
}

test("no source of mothra/ still names GRAPHIQUES_DE_FICHE, GraphiqueDeFiche or estGraphiqueDeFiche", () => {
  const restes: string[] = [];
  for (const dossier of DOSSIERS_SOURCES) {
    for (const fichier of sources(join(RACINE, dossier))) {
      const contenu = readFileSync(fichier, "utf8");
      for (const ancien of ANCIENS_NOMS) if (contenu.includes(ancien)) restes.push(fichier.slice(RACINE.length) + " : " + ancien);
    }
  }
  assert.deepEqual(restes, []);
});

test("the contract exports the list as SHEET_CHARTS and the guard as isSheetChart, with the same six kinds (wip_cycle_time: mothra-conviction-wip-cycle-time, task 5.2)", async () => {
  const liste = (await import("../src/listes-fiche.ts")) as unknown as Record<string, unknown>;
  assert.deepEqual([...(liste.SHEET_CHARTS as readonly string[])].sort(), ["backlog_h2", "epic_governance_wait", "lead_cycle_h1", "lead_cycle_h5", "wip_age", "wip_cycle_time"]);
  const garde = liste.isSheetChart as (valeur: string) => boolean;
  assert.equal(typeof garde, "function");
  assert.equal(garde("lead_cycle_h1"), true);
  assert.equal(garde("wip_age"), true);
  for (const ancien of ANCIENS_NOMS) assert.equal(ancien in liste, false, ancien);
});

test("the package index re-exports SHEET_CHARTS, never the old name", async () => {
  const index = (await import("../src/index.ts")) as unknown as Record<string, unknown>;
  assert.ok(Array.isArray(index.SHEET_CHARTS));
  assert.equal("GRAPHIQUES_DE_FICHE" in index, false);
});
