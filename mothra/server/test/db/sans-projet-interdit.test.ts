// jira-flow-forbidden-project-lock, task 1.8 (spec mothra-server « No row of a forbidden project reaches the API »): every registered route
// answers the same on the synthetic dataset with and without the rows of the fictitious forbidden project SUPX (planted by
// tests/mothra_donnees/supx.py), and no answer holds a SUPX string. It fails naming the route and the finding, never the matched value.
// Two throwaway databases, one after the other (the view role is shared by the whole server). Skipped, never failed, without the throwaway
// server of tools/dbtest.sh.
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesPostgres } from "../../src/db/base.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { contrat, sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();

function fauxDossierBundle(): string {
  const dossier = mkdtempSync(join(tmpdir(), "mothra-supx-"));
  writeFileSync(join(dossier, "index.html"), "<!doctype html><title>faux bundle</title><div id=racine></div>");
  return dossier;
}

async function reponses(avecSupx: boolean): Promise<Map<string, string>> {
  const base = await creerBaseJetable(lireEnvironnement(), undefined, { avecSupx });
  const acces = creerAccesPostgres(base.configuration());
  const sortie = new Map<string, string>();
  try {
    const { app, routes } = construireServeur({ contrat, acces, lireSeuil: async () => 5, journal: false, dossierBundle: fauxDossierBundle(), afficherNoms: false });
    for (const route of routes) {
      const urls = route.url.includes(":view") ? contrat.views.map((v) => route.url.replace(":view", v.name)) : [route.url];
      for (const url of urls) {
        const reponse = await app.inject({ method: route.method as "GET", url });
        sortie.set(`${route.method} ${url}`, `${reponse.statusCode} ${reponse.body}`);
      }
    }
    await app.close();
  } finally {
    await acces.fermer();
    await base.supprimer();
  }
  return sortie;
}

function routesAvecLignes(parcours: Map<string, string>): number {
  let compte = 0;
  for (const reponse of parcours.values()) {
    const [statut, ...reste] = reponse.split(" ");
    if (statut !== "200") continue;
    try {
      const corps: unknown = JSON.parse(reste.join(" "));
      const lignes = (corps as { rows?: unknown }).rows;
      if (Array.isArray(lignes) && lignes.length > 0) compte += 1;
    } catch {
      // not JSON (the bundle page): not a route that renders rows
    }
  }
  return compte;
}

test("every route answers the same with and without SUPX rows planted, and holds no SUPX string", { skip: saut }, async () => {
  const sans = await reponses(false);
  const avec = await reponses(true);
  assert.deepEqual([...avec.keys()], [...sans.keys()], "the same routes are walked");
  // Not vacuous (Argus, finding 9): if the lock emptied every view, both walks would be empty and equal. At least one route answers 200 with
  // a non-empty `rows` array, in both databases.
  for (const [nom, parcours] of [["without SUPX", sans], ["with SUPX", avec]] as const) {
    assert.ok(routesAvecLignes(parcours) >= 1, `no route renders any row in the database ${nom}: the comparison would pass on empty views`);
  }
  const constats: Array<{ route: string; kind: string }> = [];
  for (const [route, corps] of avec) {
    if (/supx/i.test(corps)) {
      constats.push({ route, kind: "chaîne du projet interdit" });
    }
    if (corps !== sans.get(route)) {
      constats.push({ route, kind: "réponse différente avec les lignes du projet interdit" });
    }
  }
  assert.deepEqual(constats, []);
});
