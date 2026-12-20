// Task 9.4 of the local accounts of Mothra (#714, design L8 and L14; R-20261115-86 (b), R-20261112-20 Q-D, R-20261115-89, R-20261116-01): the judged
// names reach the server only through the producer `tools/judged_names_feed.py`, run once at start by the configuration module with a fixed launch
// (the interpreter of MOTHRA_PYTHON, `-I -X utf8`, an environment built by the module, no shell); the identifier judge of the account routes reads
// them and nothing else. Here: the server half of the agreement test (every case of cas-identifiants.json through the real producer), the start
// refusals of the producer (exit 3 or 4, a run that fails before the child starts, any other failure), the launch recorded by a runner double, and
// the static checks. The six checks of the interpreter setting and the refused roots are task 16.4 (they complete this one). Invented names only.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, realpathSync, statSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { chargerConfiguration } from "../src/config/index.ts";
import type { LancementProducteur, LancerProducteur, ResultatProducteur } from "../src/config/index.ts";
import { preparer } from "../src/demarrage.ts";
import { RefusDemarrage } from "../src/refus.ts";
import { AccesFictif, CHEMIN_CONTRAT, LISTE_SENSIBLE_FICTIVE, envMinimal, pythonDesSuites } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const RACINE = fileURLToPath(new URL("../../../", import.meta.url));
const PRODUCTEUR = fileURLToPath(new URL("../../../tools/judged_names_feed.py", import.meta.url));
const AVEC_EXTRAIT = fileURLToPath(new URL("./listes/identifiants-avec-extrait/", import.meta.url));
const SENTINELLE_SORTIE = "SENTINELLE-SORTIE-DU-PRODUCTEUR";

// A runner double: records every launch of the producer and answers the given result. The version probe of the interpreter (task 16.4, the call whose
// second argument is `-c`) is answered 3.12 and not recorded here: its own tests are in interprete.test.ts.
function coureur(resultat: ResultatProducteur): { lancer: LancerProducteur; lancements: LancementProducteur[] } {
  const lancements: LancementProducteur[] = [];
  return {
    lancements,
    lancer: (lancement) => {
      if (lancement.arguments[1] === "-c") return { etat: "termine", code: 0, sortie: "3.12\n" };
      lancements.push(lancement);
      return resultat;
    },
  };
}

// The environment of a start with a stand-in interpreter (an existing absolute path: the runner double never runs it).
function envAvecInterprete(extra: Record<string, string | undefined> = {}) {
  return envMinimal({ MOTHRA_PYTHON: process.execPath, ...extra });
}

function refus(env: Record<string, string | undefined>, lancer: LancerProducteur): RefusDemarrage {
  try {
    chargerConfiguration(env, undefined, undefined, lancer);
  } catch (erreur) {
    assert.ok(erreur instanceof RefusDemarrage, "a start refusal was expected");
    return erreur;
  }
  return assert.fail("a refusal was expected");
}

test("the names of the producer are kept in the validated configuration, one per line, empty lines dropped", () => {
  const { lancer, lancements } = coureur({ etat: "termine", code: 0, sortie: "Alpha Un\nBeta\n\nGamma\n" });
  const config = chargerConfiguration(envAvecInterprete(), undefined, undefined, lancer);
  assert.deepEqual(config.nomsJuges, ["Alpha Un", "Beta", "Gamma"]);
  assert.equal(lancements.length, 1, "the producer runs once");
});

test("the launch is fixed: the checked real path of MOTHRA_PYTHON, -I -X utf8, the producer and the real path of the list, an empty environment", () => {
  const { lancer, lancements } = coureur({ etat: "termine", code: 0, sortie: "Alpha\n" });
  chargerConfiguration(envAvecInterprete(), undefined, undefined, lancer);
  const lancement = lancements[0];
  assert.equal(lancement.fichier, realpathSync(process.execPath));
  assert.deepEqual(lancement.arguments, ["-I", "-X", "utf8", PRODUCTEUR, realpathSync(LISTE_SENSIBLE_FICTIVE)]);
  assert.deepEqual(lancement.environnement, {}, "no variable of the server's process reaches the child");
  assert.equal(realpathSync(lancement.dossier), realpathSync(RACINE));
  assert.equal(lancement.delaiMs, 10000);
  assert.equal(lancement.tailleMax, 1024 * 1024);
});

test("a session start passes the session marker alone, so that the producer's session refusal still holds", () => {
  const { lancer, lancements } = coureur({ etat: "termine", code: 0, sortie: "Alpha\n" });
  chargerConfiguration(envAvecInterprete({ CLAUDECODE: "1" }), undefined, undefined, lancer);
  assert.deepEqual(lancements[0].environnement, { CLAUDECODE: "1" });
});

test("producer exit 3 or 4 is SETTING_INVALID naming MOTHRA_SENSITIVE_NAMES_FILE, exit 5", () => {
  for (const code of [3, 4]) {
    const erreur = refus(envAvecInterprete(), coureur({ etat: "termine", code, sortie: "" }).lancer);
    assert.equal(erreur.code, "SETTING_INVALID", `exit ${code}`);
    assert.equal(erreur.variable, "MOTHRA_SENSITIVE_NAMES_FILE");
    assert.equal(erreur.sortie, 5);
    assert.equal(erreur.phrase, "mothra: refused (SETTING_INVALID) MOTHRA_SENSITIVE_NAMES_FILE");
  }
});

test("a run that fails before the child starts is NAMES_INTERPRETER_MISSING, exit 5", () => {
  const erreur = refus(envAvecInterprete(), coureur({ etat: "non_lance" }).lancer);
  assert.equal(erreur.code, "NAMES_INTERPRETER_MISSING");
  assert.equal(erreur.sortie, 5);
  assert.equal(erreur.phrase, "mothra: refused (NAMES_INTERPRETER_MISSING)");
});

test("any other failure of the producer is NAMES_SOURCE_UNAVAILABLE, exit 5: another exit, a bound exceeded, a signal, an empty output", () => {
  const echecs: Array<[string, ResultatProducteur]> = [
    ["exit 1", { etat: "termine", code: 1, sortie: "" }],
    ["exit 2", { etat: "termine", code: 2, sortie: "" }],
    ["exit 127", { etat: "termine", code: 127, sortie: "" }],
    ["time or size bound exceeded", { etat: "borne" }],
    ["killed by a signal", { etat: "signal" }],
    ["exit 0 with an empty output", { etat: "termine", code: 0, sortie: "" }],
    ["exit 0 with blank lines only", { etat: "termine", code: 0, sortie: "\n\n  \n" }],
  ];
  for (const [nom, resultat] of echecs) {
    const erreur = refus(envAvecInterprete(), coureur(resultat).lancer);
    assert.equal(erreur.code, "NAMES_SOURCE_UNAVAILABLE", nom);
    assert.equal(erreur.sortie, 5, nom);
    assert.equal(erreur.phrase, "mothra: refused (NAMES_SOURCE_UNAVAILABLE)", nom);
  }
});

test("a refusal phrase holds neither a path, nor a name, nor the child's output", () => {
  const resultats: ResultatProducteur[] = [
    { etat: "termine", code: 3, sortie: SENTINELLE_SORTIE },
    { etat: "termine", code: 1, sortie: SENTINELLE_SORTIE },
    { etat: "termine", code: 0, sortie: "\n" },
    { etat: "non_lance" },
    { etat: "borne" },
    { etat: "signal" },
  ];
  for (const resultat of resultats) {
    const erreur = refus(envAvecInterprete(), coureur(resultat).lancer);
    assert.ok(!erreur.phrase.includes(SENTINELLE_SORTIE), "the child's output");
    assert.ok(!erreur.phrase.includes("/"), "a path");
    assert.ok(!erreur.phrase.includes(process.execPath) && !erreur.phrase.includes(LISTE_SENSIBLE_FICTIVE), "a path");
    assert.ok(!/Zorglub|abc|Nebula/.test(erreur.phrase), "a name");
  }
});

test("MOTHRA_PYTHON absent, empty, relative or naming no file is NAMES_INTERPRETER_MISSING, and nothing is run", () => {
  const sans = envMinimal();
  delete sans.MOTHRA_PYTHON;
  for (const [nom, env] of [
    ["absent", sans],
    ["empty", envMinimal({ MOTHRA_PYTHON: "" })],
    ["relative", envMinimal({ MOTHRA_PYTHON: "python3" })],
    ["relative with a folder", envMinimal({ MOTHRA_PYTHON: "bin/python3" })],
    ["no such file", envMinimal({ MOTHRA_PYTHON: "/dossier/qui/n/existe/pas/python3" })],
  ] as const) {
    const { lancer, lancements } = coureur({ etat: "termine", code: 0, sortie: "Alpha\n" });
    const erreur = refus(env, lancer);
    assert.equal(erreur.code, "NAMES_INTERPRETER_MISSING", nom);
    assert.equal(erreur.sortie, 5, nom);
    assert.equal(erreur.phrase, "mothra: refused (NAMES_INTERPRETER_MISSING)", `${nom}: the phrase names neither the setting nor a path`);
    assert.equal(lancements.length, 0, `${nom}: nothing run`);
  }
});

test("an earlier refusal keeps its place: nothing is run when a list setting or the dataset refuses first", () => {
  const { lancer, lancements } = coureur({ etat: "termine", code: 0, sortie: "Alpha\n" });
  const sansListe = envAvecInterprete();
  delete sansListe.MOTHRA_SENSITIVE_NAMES_FILE;
  assert.equal(refus(sansListe, lancer).code, "SETTING_MISSING");
  const sansJeu = envAvecInterprete();
  delete sansJeu.MOTHRA_DATASET;
  assert.equal(refus(sansJeu, lancer).code, "SETTING_MISSING");
  assert.equal(lancements.length, 0);
});

test("the suites provide MOTHRA_PYTHON: a test that needs the real producer is red without it, never skipped (R-20261116-04)", () => {
  assert.ok(pythonDesSuites().length > 0);
});

// The server half of the agreement test (design L14, "Agreement test"): the server built with the fictitious list and its neighbouring extract
// through the REAL producer, every case of the shared file posted to POST /api/accounts as admin-a. `refused` is 400 INVALID_REQUEST or 422
// IDENTIFIER_REFUSED, `accepted` is 200: the verdicts the bootstrap tool is held to by tests/mothra_accounts/test_juge_identifiants.py.
interface CasIdentifiant {
  name: string;
  identifier: string;
  reason: string;
  verdict: "accepted" | "refused";
  verdict_without_extract: "accepted" | "refused";
}
const CAS = (JSON.parse(readFileSync(new URL("../../contract/test-data/cas-identifiants.json", import.meta.url), "utf8")) as { cases: CasIdentifiant[] }).cases;

// A storage whose accounts never collide, so that an accepted identifier answers 200 whatever the dataset holds (admin-a and lead-a exist in it).
class DepotSansConflit extends DepotMemoire {
  override async creerCompte(id: string, roles: readonly string[]) {
    return { id, roles: [...roles].sort(), admin: false };
  }
}

test("the server built through the real producer answers every case of cas-identifiants.json with its verdict, as the bootstrap tool does", async () => {
  const depot = new DepotSansConflit();
  depot.utilisateurs.add("admin-a");
  depot.roles.set("admin-a", ["admin"]);
  const env = envMinimal({
    MOTHRA_PYTHON: pythonDesSuites(),
    MOTHRA_SENSITIVE_NAMES_FILE: `${AVEC_EXTRAIT}noms-sensibles.txt`,
    MOTHRA_TEAM_NAMES_FILE: `${AVEC_EXTRAIT}equipes-lisibles.yaml`,
    MOTHRA_ADMIN_USER: "admin-a",
  });
  const serveur = preparer(env, {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => new AccesFictif([]),
    creerStockage: () => Object.assign(depot, { roleCourant: async () => "x", fermer: async () => {} }),
    journal: false,
    avertir: () => {},
  });
  assert.ok(serveur.config.nomsJuges.includes("Bluthfield") && serveur.config.nomsJuges.includes("Quillonbrook"), "the judged names are those of the list and of its extract");
  assert.ok(CAS.length >= 20, "the shared file holds its cases");
  for (const cas of CAS) {
    const r = await serveur.app.inject({ method: "POST", url: "/api/accounts", headers: { "x-mothra-user": "admin-a" }, payload: { id: cas.identifier, roles: ["reviewer"] } });
    if (cas.verdict === "accepted") {
      assert.equal(r.statusCode, 200, `${cas.name} : ${r.body.includes(cas.identifier) ? "(corps)" : r.body}`);
    } else {
      const corps = r.json() as { error?: string };
      assert.ok(
        (r.statusCode === 400 && corps.error === "INVALID_REQUEST") || (r.statusCode === 422 && corps.error === "IDENTIFIER_REFUSED"),
        `${cas.name} : statut ${r.statusCode}`,
      );
      assert.ok(!r.body.includes(cas.identifier), `${cas.name} : l'identifiant n'est pas répété`);
    }
  }
  await serveur.app.close();
});

test("the real producer feeds the configuration: the names of the fictitious list and of its neighbouring extract, in the judged names", () => {
  const config = chargerConfiguration(envMinimal({ MOTHRA_PYTHON: pythonDesSuites() }));
  for (const nom of ["Zorglub Martin", "abc", "Nebula Crew"]) {
    assert.ok(config.nomsJuges.includes(nom), nom);
  }
});

// Static checks (design L14, "Static tests"): the configuration module is the only module of the server that starts a process; the identifier judge
// and the account routes import no reader of a names file.
function sources(dossier: URL, sortie: Array<{ chemin: string; contenu: string }> = []): Array<{ chemin: string; contenu: string }> {
  for (const nom of readdirSync(dossier)) {
    const complet = new URL(nom, dossier);
    if (statSync(complet).isDirectory()) sources(new URL(`${nom}/`, dossier), sortie);
    else if (/\.ts$/.test(nom)) sortie.push({ chemin: fileURLToPath(complet), contenu: readFileSync(complet, "utf8") });
  }
  return sortie;
}

test("only the configuration module of the server imports node:child_process", () => {
  const importeurs = sources(new URL("../src/", import.meta.url))
    .filter((s) => /\bnode:child_process\b|\bchild_process\b/.test(s.contenu))
    .map((s) => s.chemin.slice(s.chemin.indexOf("/src/") + 5));
  assert.deepEqual(importeurs, ["config/index.ts"]);
});

test("the account routes and the identifier judge of the contract import no reader of a names file", () => {
  for (const chemin of ["../src/routes/comptes.ts", "../../contract/src/comptes.ts"]) {
    const texte = readFileSync(new URL(chemin, import.meta.url), "utf8");
    const code = texte.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/[^\n]*/g, "");
    assert.ok(!/\blireNoms\b|\bnomsDistinctifsDeLExtrait\b|node:fs\b/.test(code), chemin);
  }
});
