// Shared fixtures of the server tests: the real contract, a fake database access that records its calls, a minimal valid environment.
import { fileURLToPath } from "node:url";

import { chargerContrat, chargerListeVuesRefusees } from "@mothra/contract";
import type { ContexteRefus, Vue } from "@mothra/contract";

import { lireEnvironnement } from "../src/config/index.ts";
import type { Environnement } from "../src/config/index.ts";
import type { AccesVues, LigneBase } from "../src/db/acces.ts";

import { sautBaseJetable as sautDeLEnvironnement } from "./garde-base-jetable.ts";

export const CHEMIN_CONTRAT = new URL("../../../contrats/vues.json", import.meta.url);
export const CHEMIN_CAS_PARITE = new URL("../../../contrats/cas-parite.json", import.meta.url);

export const contrat = chargerContrat(CHEMIN_CONTRAT);

// The list of the closed views, read from the real file of contrats/ by the loader of the contract package (R-20261124-20): never a list
// written by hand and never an empty one. `refusSynthetique` and `refusReel` are the one parameter that the tests of the service, the access
// and the body builders receive; the dataset decides whether the list applies (design V2, G1).
export const CHEMIN_VUES_REFUSEES = new URL("../../../contrats/vues-refusees.json", import.meta.url);
export const listeVuesRefusees = chargerListeVuesRefusees(CHEMIN_VUES_REFUSEES);
export const refusSynthetique = (): ContexteRefus => ({ liste: listeVuesRefusees, jeu: "synthetic" });
export const refusReel = (): ContexteRefus => ({ liste: listeVuesRefusees, jeu: "real" });

// Strings that must never appear in an answer, a log or a refusal phrase.
export const SENTINELLE = "SENTINELLE-NE-DOIT-JAMAIS-SORTIR";
export const SECRET_SENTINELLE = "secret-sentinelle-xyz-789";
// The secret of the storage role (task 16.1, D17): a second, distinct sentinel.
export const SECRET_STOCKAGE_SENTINELLE = "secret-stockage-sentinelle-abc-456";

export const LISTE_SENSIBLE_FICTIVE = fileURLToPath(new URL("./listes/noms-sensibles.txt", import.meta.url));
export const LISTE_EQUIPES_FICTIVE = fileURLToPath(new URL("./listes/equipes-lisibles.yaml", import.meta.url));

export const FLUX_FICTIF = fileURLToPath(new URL("./listes/flux-fictif.yaml", import.meta.url));

// The interpreter the launcher of the suites provides (task 16.6, R-20261116-04): `MOTHRA_PYTHON` of the test process, read through the reader of the
// configuration module; absent when the test process has none. Task 16.2a (R-20261124-44): carried into the test environments so that the
// start which runs the producer of the judged names (task 9.4) finds it; the server of today ignores the variable. Preparation only.
export function interpreteDesSuites(): Environnement {
  const valeur = lireEnvironnement().MOTHRA_PYTHON;
  return valeur === undefined || valeur === "" ? {} : { MOTHRA_PYTHON: valeur };
}

// The same interpreter for a test that needs the real producer: red when the test process has none, never skipped (R-20261116-04, design L14).
export function pythonDesSuites(): string {
  const valeur = interpreteDesSuites().MOTHRA_PYTHON;
  if (valeur === undefined) {
    throw new Error("MOTHRA_PYTHON absent du processus de test : le lanceur des suites le fournit (tests/run_all.sh)");
  }
  return valeur;
}

// On the real dataset the server requires MOTHRA_FLUX_SETTINGS_FILE (R-20261122-39): a test that asks for it without naming its own file
// gets the fictive one (threshold 5, the floor). The synthetic dataset gets none, as before.
export function envMinimal(extra: Environnement = {}): Environnement {
  const fluxParDefaut = extra.MOTHRA_DATASET === "real" && !("MOTHRA_FLUX_SETTINGS_FILE" in extra) ? { MOTHRA_FLUX_SETTINGS_FILE: FLUX_FICTIF } : {};
  return {
    ...interpreteDesSuites(),
    ...fluxParDefaut,
    MOTHRA_DB_NAME: "mothra_test",
    MOTHRA_DATASET: "synthetic",
    PMZILLA_LAB_DB_PORT: "5432",
    PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS: SECRET_SENTINELLE,
    PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA: SECRET_STOCKAGE_SENTINELLE,
    // The two lists of names (task 18.3): fake lists of invented names held as test data, never the real files.
    MOTHRA_SENSITIVE_NAMES_FILE: LISTE_SENSIBLE_FICTIVE,
    MOTHRA_TEAM_NAMES_FILE: LISTE_EQUIPES_FICTIVE,
    ...extra,
  };
}

// The skip reason of the tests that need the throwaway database: `false` when they can run. Skipped, never failed, when the throwaway
// port or the superuser password of the throwaway server is absent; the reason names the variable, never a value. The rule is in
// garde-base-jetable.ts (no driver import: this module must not make every test a database test).
export function sautBaseJetable(): string | false {
  return sautDeLEnvironnement(lireEnvironnement());
}

// A fake access: records the views it was asked for and answers the rows it was given, or fails.
export class AccesFictif implements AccesVues {
  appels: string[] = [];
  lignes: LigneBase[];
  echec: Error | null;

  constructor(lignes: LigneBase[] = [], echec: Error | null = null) {
    this.lignes = lignes;
    this.echec = echec;
  }

  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.appels.push(vue.name);
    if (this.echec !== null) {
      throw this.echec;
    }
    return this.lignes;
  }
}

export function ligneStatut(equipe: string, compte: number | string | null, extra: LigneBase = {}): LigneBase {
  return { team: equipe, type: "Story", status_category: "In Progress", status: "In progress", tickets: compte, ...extra };
}

export function journalCapture(): { stream: { write(message: string): void }; texte(): string } {
  const morceaux: string[] = [];
  return {
    stream: {
      write(message: string): void {
        morceaux.push(message);
      },
    },
    texte: () => morceaux.join(""),
  };
}
