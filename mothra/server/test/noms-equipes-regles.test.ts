// Task 16.2b of the local accounts of Mothra (#714, design L14; R-20261115-87 S1, R-20261115-89 (1), R-20261116-02, R-20261124-44): the server reads no
// names file of its own. The patterns of the written-text check come from the judged names the producer serves, and nothing else; the two settings are read
// as paths only, and MOTHRA_TEAM_NAMES_FILE must designate the extract that neighbours the list: absent while that extract exists, SETTING_MISSING;
// absent while no extract neighbours the list, accepted; set to another file, or to the neighbour while no file is there, SETTING_INVALID; a producer exit 5,
// SETTING_INVALID; each refusal names the variable, never a path or a name. Order of the start refusals. The existence of the extract is read by a status
// call, never by an open (static). Invented names only; the runner double stands in for the producer only where the case is the mapping of an exit code.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { ligneCorrespond } from "@mothra/contract";

import { chargerConfiguration } from "../src/config/index.ts";
import type { LancementProducteur, LancerProducteur, ResultatProducteur } from "../src/config/index.ts";
import { preparer } from "../src/demarrage.ts";
import { RefusDemarrage } from "../src/refus.ts";
import { AccesFictif, CHEMIN_CONTRAT, LISTE_EQUIPES_FICTIVE, LISTE_SENSIBLE_FICTIVE, envMinimal } from "./aide.ts";

const LISTES = fileURLToPath(new URL("./listes/", import.meta.url));
const SANS_EXTRAIT = `${LISTES}identifiants-sans-extrait/noms-sensibles.txt`;
const AVEC_EXTRAIT = `${LISTES}identifiants-avec-extrait/noms-sensibles.txt`;
const VARIABLE_EQUIPES = "MOTHRA_TEAM_NAMES_FILE";

function coureur(producteur: ResultatProducteur = { etat: "termine", code: 0, sortie: "Alpha\n" }): { lancer: LancerProducteur; lancements: LancementProducteur[] } {
  const lancements: LancementProducteur[] = [];
  return {
    lancements,
    lancer: (l) => {
      lancements.push(l);
      return l.arguments[1] === "-c" ? { etat: "termine", code: 0, sortie: "3.12\n" } : producteur;
    },
  };
}

function essai(env: Record<string, string | undefined>, lancer: LancerProducteur = coureur().lancer): RefusDemarrage | null {
  try {
    chargerConfiguration(env, undefined, undefined, lancer);
  } catch (erreur) {
    assert.ok(erreur instanceof RefusDemarrage, "a start refusal or nothing was expected");
    return erreur;
  }
  return null;
}

function sansEquipes(liste: string): Record<string, string | undefined> {
  const env = envMinimal({ MOTHRA_SENSITIVE_NAMES_FILE: liste });
  delete env[VARIABLE_EQUIPES];
  return env;
}

test("the setting absent while the neighbouring extract exists is SETTING_MISSING, naming the variable only", () => {
  const erreur = essai(sansEquipes(AVEC_EXTRAIT));
  assert.equal(erreur?.code, "SETTING_MISSING");
  assert.equal(erreur?.variable, VARIABLE_EQUIPES);
  assert.equal(erreur?.phrase, `mothra: refused (SETTING_MISSING) ${VARIABLE_EQUIPES}`);
});

test("the setting absent while no extract neighbours the list is accepted: the server starts, with the names of the producer", () => {
  assert.equal(essai(sansEquipes(SANS_EXTRAIT)), null);
});

test("the setting set to a file other than the neighbouring extract is SETTING_INVALID, naming the variable only", () => {
  for (const autre of [LISTE_SENSIBLE_FICTIVE, `${LISTES}identifiants-avec-extrait/equipes-lisibles.yaml`, `${LISTES}flux-fictif.yaml`, "/dossier/ailleurs/equipes-lisibles.yaml"]) {
    const erreur = essai(envMinimal({ [VARIABLE_EQUIPES]: autre }));
    assert.equal(erreur?.code, "SETTING_INVALID", autre);
    assert.equal(erreur?.variable, VARIABLE_EQUIPES, autre);
    assert.equal(erreur?.phrase, `mothra: refused (SETTING_INVALID) ${VARIABLE_EQUIPES}`, autre);
    assert.equal(erreur?.sortie, 5);
  }
});

test("the setting designating the neighbouring extract while no file is there is SETTING_INVALID (R-20261116-02, T2)", () => {
  const env = envMinimal({ MOTHRA_SENSITIVE_NAMES_FILE: SANS_EXTRAIT, [VARIABLE_EQUIPES]: `${LISTES}identifiants-sans-extrait/equipes-lisibles.yaml` });
  const erreur = essai(env);
  assert.equal(erreur?.code, "SETTING_INVALID");
  assert.equal(erreur?.variable, VARIABLE_EQUIPES);
});

test("the setting designating the neighbouring extract by another spelling of the same file is accepted (real paths compared)", () => {
  const env = envMinimal({ [VARIABLE_EQUIPES]: `${LISTES}../listes/./equipes-lisibles.yaml` });
  assert.equal(essai(env), null);
  assert.equal(LISTE_EQUIPES_FICTIVE.endsWith("equipes-lisibles.yaml"), true);
});

test("a producer exit 5 is SETTING_INVALID naming MOTHRA_TEAM_NAMES_FILE, without a path or a name", () => {
  const erreur = essai(envMinimal(), coureur({ etat: "termine", code: 5, sortie: "Zorglub Martin" }).lancer);
  assert.equal(erreur?.code, "SETTING_INVALID");
  assert.equal(erreur?.variable, VARIABLE_EQUIPES);
  assert.equal(erreur?.phrase, `mothra: refused (SETTING_INVALID) ${VARIABLE_EQUIPES}`);
});

test("the order of the start refusals: the list setting, the session path checks, the rules of the team setting, the interpreter, the producer", () => {
  // 1. The list setting missing wins over a wrong team setting and a missing interpreter.
  const sans = envMinimal({ [VARIABLE_EQUIPES]: "/dossier/ailleurs/e.yaml" });
  delete sans.MOTHRA_SENSITIVE_NAMES_FILE;
  delete sans.MOTHRA_PYTHON;
  assert.equal(essai(sans)?.code, "SETTING_MISSING");
  assert.equal(essai(sans)?.variable, "MOTHRA_SENSITIVE_NAMES_FILE");
  // 2. In a session, a path outside the fictitious folder wins over the rules of the team setting.
  const session = envMinimal({ CLAUDECODE: "1", MOTHRA_SENSITIVE_NAMES_FILE: "/dossier/ailleurs/noms.txt" });
  assert.equal(essai(session)?.variable, "MOTHRA_SENSITIVE_NAMES_FILE");
  // 3. The rules of the team setting win over a missing interpreter, and nothing is run.
  const { lancer, lancements } = coureur();
  const regle = envMinimal({ [VARIABLE_EQUIPES]: LISTE_SENSIBLE_FICTIVE });
  delete regle.MOTHRA_PYTHON;
  assert.equal(essai(regle, lancer)?.variable, VARIABLE_EQUIPES);
  assert.equal(lancements.length, 0);
  // 4. The interpreter wins over the producer.
  const sansPython = envMinimal();
  delete sansPython.MOTHRA_PYTHON;
  assert.equal(essai(sansPython, lancer)?.code, "NAMES_INTERPRETER_MISSING");
  assert.equal(lancements.length, 0);
});

test("the patterns of the written-text check come from the judged names of the producer, and the configuration holds no `noms` of its own", () => {
  const config = chargerConfiguration(envMinimal(), undefined, undefined, coureur({ etat: "termine", code: 0, sortie: "Nom Invente Seul\n" }).lancer);
  assert.deepEqual(config.nomsJuges, ["Nom Invente Seul"]);
  assert.equal("noms" in config, false);
  const { motifsNoms } = preparer(envMinimal(), { cheminContrat: CHEMIN_CONTRAT, creerAcces: () => new AccesFictif(), journal: false, avertir: () => {} });
  assert.equal(ligneCorrespond(motifsNoms, "asked Zorglub Martin"), true, "a name of the list, through the real producer");
  assert.equal(ligneCorrespond(motifsNoms, "asked nebula crew"), true, "a distinctive name of the extract, through the real producer");
  assert.equal(ligneCorrespond(motifsNoms, "asked Platform Team"), false, "a name of the extract that is not distinctive is not judged");
});

// Static checks (design L14, "Static tests"): no module of the server reads a names file or the readers of the contract that parse one; the extract
// is looked up by a status call, never opened.
function sources(dossier: URL, sortie: Array<{ chemin: string; contenu: string }> = []): Array<{ chemin: string; contenu: string }> {
  for (const nom of readdirSync(dossier)) {
    const complet = new URL(nom, dossier);
    if (statSync(complet).isDirectory()) sources(new URL(`${nom}/`, dossier), sortie);
    else if (/\.ts$/.test(nom)) sortie.push({ chemin: fileURLToPath(complet).replace(/^.*\/src\//, ""), contenu: readFileSync(complet, "utf8") });
  }
  return sortie;
}
const sansCommentaires = (texte: string): string => texte.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/^\s*\/\/.*$/gm, "");

test("no module of the server imports lireNoms or nomsDistinctifsDeLExtrait, and the configuration module has no reader of its own for the two lists", () => {
  const src = sources(new URL("../src/", import.meta.url));
  for (const s of src) {
    const code = sansCommentaires(s.contenu);
    assert.ok(!/\blireNoms\b|\bnomsDistinctifsDeLExtrait\b/.test(code), `${s.chemin} : un lecteur de liste de noms`);
  }
  const config = sansCommentaires(src.find((s) => s.chemin === "config/index.ts")?.contenu ?? "");
  assert.ok(!/\blisteDeNoms\b|\bnomsDesEquipes\b|noms-generiques/.test(config), "the configuration module reads no list");
  assert.ok(!/readFileSync\([^)]*(?:nomsSensibles|nomsEquipes)/.test(config), "no read of the file of either setting");
});

test("the existence of the neighbouring extract is read by a status call (lstatSync), never by an open", () => {
  const config = sansCommentaires(readFileSync(new URL("../src/config/index.ts", import.meta.url), "utf8"));
  assert.match(config, /\blstatSync\(/);
  assert.ok(!/\b(?:openSync|createReadStream|readFile|existsSync)\b/.test(config.replace(/readFileSync\(chemin, "utf8"\)/g, "")), "no open of a names file");
});
