// Task 18.3 (design D17, D20, ADR 0007): the two lists of names are read at start-up by the server only. Fake lists of invented names, held
// as test data (test/listes/); a session never sets the variables to the real files.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";

import { ligneCorrespond } from "@mothra/contract";

import { chargerConfiguration, VARIABLES } from "../src/config/index.ts";
import type { Environnement } from "../src/config/index.ts";
import { preparer } from "../src/demarrage.ts";
import { RefusDemarrage, codeDeSortie } from "../src/refus.ts";
import { AccesFictif, CHEMIN_CONTRAT, envMinimal } from "./aide.ts";

const LISTES = fileURLToPath(new URL("./listes/", import.meta.url));

function refus(env: Environnement): RefusDemarrage {
  try {
    chargerConfiguration(env);
  } catch (erreur) {
    assert.ok(erreur instanceof RefusDemarrage);
    return erreur;
  }
  return assert.fail("a refusal was expected");
}

// Task 16.2b, R-20261124-44 (Q1): the configuration no longer holds `noms: { sensibles, equipes }`; it holds the judged names the real producer serves,
// the names of the list then the distinctive names of the extract, in that order (the two values of before, concatenated). Before: two assertions,
// `config.noms.sensibles` equal to ["Zorglub Martin", "abc"] and `config.noms.equipes` equal to ["Quentin Duval", "Nebula Crew"]. Never a double of the
// producer here: it would make the assertion a tautology.
test("the two lists are read: the sensitive names, and the distinctive names of the team-names extract", () => {
  const config = chargerConfiguration(envMinimal());
  // "Platform Team" holds only common words: not kept, as the hook does.
  assert.deepEqual(config.nomsJuges, ["Zorglub Martin", "abc", "Quentin Duval", "Nebula Crew"]);
});

test("each unset setting is SETTING_MISSING, exit 5, naming the variable only", () => {
  for (const variable of [VARIABLES.nomsSensibles, VARIABLES.nomsEquipes]) {
    const env = envMinimal();
    delete env[variable];
    const erreur = refus(env);
    assert.equal(erreur.code, "SETTING_MISSING");
    assert.equal(erreur.variable, variable);
    assert.equal(codeDeSortie(erreur.code), 5);
    assert.equal(erreur.phrase, `mothra: refused (SETTING_MISSING) ${variable}`);
  }
});

// Task 16.2b, R-20261124-44 (Q1), the preparation of the three following tests: the lists are no longer read by the configuration module through a
// double of the file reader, they are real files of a folder of this test, judged by the REAL producer; the assertions are the ones of before. The folder
// bears the word "sentinelle" in its name, so that a path in a phrase is seen. Never a double of the producer here: the fault of the file must be exercised.
const DOSSIERS: string[] = [];
function dossierDeListes(liste: string | Buffer, extrait?: string | Buffer): { liste: string; extrait: string } {
  const dossier = mkdtempSync(join(tmpdir(), "mothra-sentinelle-"));
  DOSSIERS.push(dossier);
  const chemins = { liste: join(dossier, "noms-sensibles.txt"), extrait: join(dossier, "equipes-lisibles.yaml") };
  writeFileSync(chemins.liste, liste);
  if (extrait !== undefined) writeFileSync(chemins.extrait, extrait);
  return chemins;
}
after(() => {
  for (const d of DOSSIERS) rmSync(d, { recursive: true, force: true });
});
const NOMS_VALIDES = "Zorglub Martin\n";
const EXTRAIT_VALIDE = "referential_teams:\n  - name: Nebula Crew\n";
const OCTETS_ILLISIBLES = Buffer.from([0xff, 0xfe, 0x80, 0x0a]);

test("a file that is missing, unreadable, or holds no name is SETTING_INVALID, exit 5, naming the variable only, for each of the two lists", () => {
  const cas: Array<[string, string, Record<string, string>]> = [];
  for (const [nom, liste, extrait] of [
    ["missing", null, null],
    ["unreadable", OCTETS_ILLISIBLES, OCTETS_ILLISIBLES],
    ["without a name", "# only a comment\n\n", "referential_teams:\n"],
  ] as const) {
    // The list under test is faulty and the extract is valid; then the extract under test is faulty and the list is valid.
    const fauteListe = dossierDeListes(liste ?? NOMS_VALIDES, EXTRAIT_VALIDE);
    const env1: Record<string, string> = { [VARIABLES.nomsSensibles]: liste === null ? join(fauteListe.liste, "..", "absente.txt") : fauteListe.liste, [VARIABLES.nomsEquipes]: fauteListe.extrait };
    cas.push([`${VARIABLES.nomsSensibles} ${nom}`, VARIABLES.nomsSensibles, env1]);
    const fauteExtrait = dossierDeListes(NOMS_VALIDES, extrait ?? undefined);
    cas.push([`${VARIABLES.nomsEquipes} ${nom}`, VARIABLES.nomsEquipes, { [VARIABLES.nomsSensibles]: fauteExtrait.liste, [VARIABLES.nomsEquipes]: fauteExtrait.extrait }]);
  }
  for (const [quoi, variable, reglages] of cas) {
    const erreur = refus(envMinimal(reglages));
    assert.equal(erreur.code, "SETTING_INVALID", quoi);
    assert.equal(erreur.variable, variable, `${quoi}: the refusal names the list that failed`);
    assert.equal(erreur.phrase, `mothra: refused (SETTING_INVALID) ${variable}`, quoi);
    assert.ok(!erreur.phrase.includes("sentinelle"));
    assert.equal(codeDeSortie(erreur.code), 5);
  }
});

test("an extract whose names are all common words holds no name: SETTING_INVALID for the team-names variable", () => {
  const { liste, extrait } = dossierDeListes(NOMS_VALIDES, "referential_teams:\n  - name: Platform Team\n  - name: Support Services\n");
  const erreur = refus(envMinimal({ [VARIABLES.nomsSensibles]: liste, [VARIABLES.nomsEquipes]: extrait }));
  assert.equal(erreur.code, "SETTING_INVALID");
  assert.equal(erreur.variable, VARIABLES.nomsEquipes);
});

// Task 16.2b, R-20261124-44 (Q1), test 5: two fictitious folders of mothra/server/test/listes/, the list, the extract and, in the first only, a generic list.
// Before: `config.noms.equipes` equal to ["Quentin Duval"] with the generic list and to ["Nebula Crew", "Quentin Duval"] without; now the whole judged list
// is asserted, the part of the list added to the assertion (stricter).
test("the neighbouring generic list removes names of the extract; absent, nothing is removed", () => {
  const dossier = (nom: string) => `${LISTES}${nom}/`;
  const avec = chargerConfiguration(envMinimal({ [VARIABLES.nomsSensibles]: `${dossier("extrait-avec-generiques")}noms-sensibles.txt`, [VARIABLES.nomsEquipes]: `${dossier("extrait-avec-generiques")}equipes-lisibles.yaml` }));
  assert.deepEqual(avec.nomsJuges, ["Zorglub Martin", "Quentin Duval"]);
  // The generic list absent: nothing is removed, both names stay.
  const sans = chargerConfiguration(envMinimal({ [VARIABLES.nomsSensibles]: `${dossier("extrait-sans-generiques")}noms-sensibles.txt`, [VARIABLES.nomsEquipes]: `${dossier("extrait-sans-generiques")}equipes-lisibles.yaml` }));
  assert.deepEqual(sans.nomsJuges, ["Zorglub Martin", "Nebula Crew", "Quentin Duval"]);
});

test("a refusal of a list happens at start-up before any access is created, and the earlier refusals keep their order", () => {
  let acces = 0;
  const env = envMinimal();
  delete env[VARIABLES.nomsSensibles];
  assert.throws(
    () => preparer(env, { cheminContrat: CHEMIN_CONTRAT, creerAcces: () => { acces += 1; return new AccesFictif(); }, journal: false, avertir: () => {} }),
    (e: unknown) => e instanceof RefusDemarrage && e.code === "SETTING_MISSING" && e.variable === VARIABLES.nomsSensibles,
  );
  assert.equal(acces, 0);
  const sansBase = envMinimal();
  delete sansBase[VARIABLES.nomsSensibles];
  delete sansBase.MOTHRA_DB_NAME;
  assert.equal(refus(sansBase).variable, "MOTHRA_DB_NAME");
});

test("the start-up compiles the patterns of both lists, ready for the sheet routes", () => {
  const { motifsNoms } = preparer(envMinimal(), { cheminContrat: CHEMIN_CONTRAT, creerAcces: () => new AccesFictif(), journal: false, avertir: () => {} });
  assert.equal(ligneCorrespond(motifsNoms, "asked Zorglub Martin"), true);
  assert.equal(ligneCorrespond(motifsNoms, "asked nebula crew"), true);
  assert.equal(ligneCorrespond(motifsNoms, "asked xZorglub Martin"), false);
});
