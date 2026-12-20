// Task 15.4a of the refusal of the closed views, start (design V1 "Fail closed, Mothra", V2 "Second lock"; R-20261123-29 G1, R-20261124-20): the
// server does not start without a valid list of refused views (exit 3, CONTRACT_MISSING or CONTRACT_INVALID, nothing listens, no access created),
// and the access it builds is wrapped with that list. Fake access and storage, no database.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { RefusVueFermee } from "@mothra/contract";
import type { ListeVuesRefusees, Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { demarrer, preparer } from "../src/demarrage.ts";
import type { OptionsDemarrage } from "../src/demarrage.ts";
import { PHRASE_COLLISION_EQUIPES } from "../src/fiches/equipes.ts";
import { RefusDemarrage } from "../src/refus.ts";
import { AccesFictif, CHEMIN_CONTRAT, contrat, envMinimal } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const FICHIER = new URL("../../../contrats/vues-refusees.json", import.meta.url);
const liste = JSON.parse(readFileSync(FICHIER, "utf8")) as ListeVuesRefusees;
const VUE_DELAI = "v_team_lead_time_throughput";

function ecrit(texte: string): URL {
  const dossier = mkdtempSync(join(tmpdir(), "mothra-vues-refusees-"));
  const fichier = join(dossier, "vues-refusees.json");
  writeFileSync(fichier, texte);
  return new URL(`file://${fichier}`);
}

function essai(cheminVuesRefusees?: URL, env = envMinimal()): { refus: RefusDemarrage | null; acces: number; stockages: number; avertissements: string[] } {
  const compte = { acces: 0, stockages: 0, avertissements: [] as string[] };
  const options: OptionsDemarrage = {
    cheminContrat: CHEMIN_CONTRAT,
    ...(cheminVuesRefusees === undefined ? {} : { cheminVuesRefusees }),
    creerAcces: () => {
      compte.acces += 1;
      return new AccesFictif();
    },
    creerStockage: () => {
      compte.stockages += 1;
      return Object.assign(new DepotMemoire(), { roleCourant: async () => "x", fermer: async () => {} });
    },
    journal: false,
    avertir: (message) => compte.avertissements.push(message),
  };
  try {
    preparer(env, options);
  } catch (erreur) {
    assert.ok(erreur instanceof RefusDemarrage, "a start refusal was expected");
    return { refus: erreur, ...compte };
  }
  return { refus: null, ...compte };
}

test("without a path given the server reads the list of contrats/ and starts", () => {
  const { refus, acces } = essai();
  assert.equal(refus, null);
  assert.equal(acces, 1);
});

test("no list: exit 3 CONTRACT_MISSING, no access and no storage created, the phrase names no path", () => {
  const { refus, acces, stockages } = essai(new URL("file:///inexistant/vues-refusees.json"));
  assert.equal(refus?.code, "CONTRACT_MISSING");
  assert.equal(refus?.sortie, 3);
  assert.equal(refus?.phrase, "mothra: refused (CONTRACT_MISSING)");
  assert.equal(acces, 0);
  assert.equal(stockages, 0);
});

test("an invalid list (not JSON, unknown key, duplicate view, empty signature) is exit 3 CONTRACT_INVALID, nothing created", () => {
  const entree = liste.refused[0];
  const invalides: Array<[string, string]> = [
    ["not JSON", "{ pas du json"],
    ["unknown key", JSON.stringify({ ...liste, extra: true })],
    ["duplicate view", JSON.stringify({ ...liste, refused: [entree, entree] })],
    ["empty signature", JSON.stringify({ ...liste, refused: [{ ...entree, signature: [] }] })],
  ];
  for (const [nom, texte] of invalides) {
    const { refus, acces, stockages } = essai(ecrit(texte));
    assert.equal(refus?.code, "CONTRACT_INVALID", nom);
    assert.equal(refus?.sortie, 3, nom);
    assert.equal(refus?.phrase, "mothra: refused (CONTRACT_INVALID)", nom);
    assert.equal(acces, 0, nom);
    assert.equal(stockages, 0, nom);
  }
});

test("the list is checked at the start of the real dataset too, and a list of the contract folder is the one a start reads", () => {
  assert.equal(essai(new URL("file:///inexistant/vues-refusees.json"), envMinimal({ MOTHRA_DATASET: "real" })).refus?.code, "CONTRACT_MISSING");
  assert.equal(essai(undefined, envMinimal({ MOTHRA_DATASET: "real" })).refus, null);
});

test("the access of the started server is wrapped: on real data it throws the refusal for a closed view without a query, on synthetic it reaches the database", async () => {
  const vue = contrat.views.find((v) => v.name === VUE_DELAI);
  assert.ok(vue !== undefined);
  const brut = new AccesFictif([]);
  const reel = preparer(envMinimal({ MOTHRA_DATASET: "real" }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => brut,
    creerStockage: () => ({ roleCourant: async () => "x", fermer: async () => {} }),
    journal: false,
    avertir: () => {},
  });
  await assert.rejects(() => reel.acces.lireVue(vue), RefusVueFermee);
  assert.deepEqual(brut.appels, []);
  await reel.app.close();
  const synthetique = preparer(envMinimal(), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => brut,
    creerStockage: () => ({ roleCourant: async () => "x", fermer: async () => {} }),
    journal: false,
    avertir: () => {},
  });
  await synthetique.acces.lireVue(vue);
  assert.deepEqual(brut.appels, [VUE_DELAI]);
  await synthetique.app.close();
});

// The real start still sees a collision of team identifiers in an open view (V2: the check reads open views only). A regression that closed
// everything on the real dataset would give an empty list of names and switch the check off without a sign.
class AccesEnCollision implements AccesVues {
  appels: string[] = [];
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.appels.push(vue.name);
    // R-20261126-118: the view of the created and the finished is refused on the real dataset; the collision sits in an open view.
    if (vue.name === "v_team_status") {
      return ["team-a", "team-b"].map((equipe) => ({ team: equipe, type: "story", status_category: "done", status: "closed", tickets: 50 }));
    }
    return [];
  }
}

test("start on the real dataset: a collision in an open view is still seen, the sheets are switched off once, the closed delay view is never read", async () => {
  const acces = new AccesEnCollision();
  const avertissements: string[] = [];
  const serveur = await demarrer(envMinimal({ MOTHRA_DATASET: "real" }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => acces,
    creerStockage: () => Object.assign(new DepotMemoire(), { roleCourant: async () => "x", fermer: async () => {} }),
    lireMarqueur: async () => false,
    journal: false,
    avertir: (message) => avertissements.push(message),
    identifiantEquipe: (nom) => (nom.startsWith("team-") ? "same-id" : nom),
    aujourdhui: () => "2026-11-19",
  });
  assert.equal(serveur.refus.jeu, "real");
  assert.equal(serveur.etat.fichesDesactivees, true);
  assert.deepEqual(avertissements.filter((m) => m === PHRASE_COLLISION_EQUIPES), [PHRASE_COLLISION_EQUIPES]);
  assert.ok(acces.appels.includes("v_team_status"), "the open by-team view is read at the start");
  assert.ok(!acces.appels.includes("v_team_flow_inout"), "the closed view of the created and the finished is never read at the start (R-20261126-118)");
  assert.ok(!acces.appels.includes(VUE_DELAI), "the closed delay view is never read at the start");
  await serveur.app.close();
});
