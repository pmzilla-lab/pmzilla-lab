// chimera#18, volet 1 (R-20261209-119): when the read of the dataset marker fails because the database does not answer (BaseIndisponible), the
// start says so with a fixed phrase and its own exit code, instead of the generic "mothra: failed" (exit 1). Fake access and storage for the
// first tests; the last one launches the real entry against a made-up loopback port where nothing listens (never the real database port).
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import { BaseIndisponible } from "../src/db/acces.ts";
import { demarrer } from "../src/demarrage.ts";
import { CODES_DE_SORTIE, RefusDemarrage } from "../src/refus.ts";
import { AVERTISSEMENT_BUNDLE_ABSENT, DOSSIER_BUNDLE_STANDARD } from "../src/routes/bundle.ts";
import type { CodeDemarrageBase } from "../src/refus.ts";
import { AccesFictif, CHEMIN_CONTRAT, LISTE_EQUIPES_FICTIVE, LISTE_SENSIBLE_FICTIVE, SECRET_SENTINELLE, SECRET_STOCKAGE_SENTINELLE, envMinimal, interpreteDesSuites } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const MAIN = fileURLToPath(new URL("../src/main.ts", import.meta.url));
const CODE: CodeDemarrageBase = "DATABASE_UNAVAILABLE";
const AUTRES_SORTIES = [0, 1, 2, 3, 4, 5];

test("a marker read that fails by BaseIndisponible refuses the start with DATABASE_UNAVAILABLE, not a generic failure", async () => {
  let refus: unknown;
  try {
    await demarrer(envMinimal(), {
      cheminContrat: CHEMIN_CONTRAT,
      creerAcces: () => new AccesFictif(),
      creerStockage: () => Object.assign(new DepotMemoire(), { roleCourant: async () => "x", fermer: async () => {} }),
      lireMarqueur: async () => {
        throw new BaseIndisponible();
      },
      journal: false,
    });
  } catch (erreur) {
    refus = erreur;
  }
  assert.ok(refus instanceof RefusDemarrage, "un refus de démarrage nommé, pas une erreur brute");
  assert.equal(refus.code, CODE);
  assert.equal(refus.phrase, "mothra: refused (DATABASE_UNAVAILABLE)");
});

test("DATABASE_UNAVAILABLE has its own exit code, distinct from every other start exit", () => {
  const sortie = CODES_DE_SORTIE[CODE];
  assert.equal(typeof sortie, "number");
  assert.ok(!AUTRES_SORTIES.includes(sortie), "code propre, distinct de 0 à 5");
  const memeCode = Object.entries(CODES_DE_SORTIE).filter(([code, valeur]) => code !== CODE && valeur === sortie);
  assert.deepEqual(memeCode, []);
  assert.equal(new RefusDemarrage(CODE).sortie, sortie);
});

test("the entry launched against a port where nothing listens prints the fixed phrase and exits with the own code, never 'mothra: failed'", () => {
  const env: Record<string, string> = {
    MOTHRA_DB_NAME: "mothra_test",
    MOTHRA_DATASET: "synthetic",
    PMZILLA_LAB_DB_PORT: "54998",
    PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS: SECRET_SENTINELLE,
    PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA: SECRET_STOCKAGE_SENTINELLE,
    MOTHRA_SENSITIVE_NAMES_FILE: LISTE_SENSIBLE_FICTIVE,
    MOTHRA_TEAM_NAMES_FILE: LISTE_EQUIPES_FICTIVE,
    ...(interpreteDesSuites() as Record<string, string>),
  };
  const resultat = spawnSync(process.execPath, [MAIN], { env, encoding: "utf8", input: "", timeout: 30000 });
  // Exact form, computed from the bundle state (answer Q4): built bundle, the refusal line alone; unbuilt, the BUNDLE_MISSING warning once, before the refusal.
  const refus = "mothra: refused (DATABASE_UNAVAILABLE)\n";
  const attendu = existsSync(join(DOSSIER_BUNDLE_STANDARD, "index.html")) ? refus : AVERTISSEMENT_BUNDLE_ABSENT + "\n" + refus;
  assert.equal(resultat.stderr, attendu);
  assert.equal(resultat.status, CODES_DE_SORTIE[CODE]);
  assert.ok(!resultat.stderr.includes("mothra: failed"));
  assert.ok(!resultat.stderr.includes(SECRET_SENTINELLE) && !resultat.stdout.includes(SECRET_SENTINELLE));
});
