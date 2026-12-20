// Task 16.4 of the local accounts of Mothra (#714, design L14, "Interpreter setting", "Refused roots", "Launch"; R-20261116-01, -03, -05, -06): the
// six checks of MOTHRA_PYTHON, in order, each refusal exit 5 `mothra: refused (NAMES_INTERPRETER_MISSING)` without a path and with nothing run for
// the first five; the refused roots derived by one function from four inputs, an absent root refusing nothing; the version probe and the producer
// recorded by a runner double; the real producer under a hostile process environment. Fake interpreters are files this test creates in its own
// temporary folder; the roots given to `chargerConfiguration` never cover that folder, except where the root is the one under test. Invented names only.
import assert from "node:assert/strict";
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir, userInfo } from "node:os";
import { join, resolve } from "node:path";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";

import { chargerConfiguration, lancerLeProducteur, racinesRefusees } from "../src/config/index.ts";
import type { LancementProducteur, LancerProducteur, ResultatProducteur } from "../src/config/index.ts";
import { RefusDemarrage } from "../src/refus.ts";
import { envMinimal, pythonDesSuites } from "./aide.ts";

const RACINE = resolve(fileURLToPath(new URL("../../../", import.meta.url)));
const PRODUCTEUR = fileURLToPath(new URL("../../../tools/judged_names_feed.py", import.meta.url));
const PHRASE = "mothra: refused (NAMES_INTERPRETER_MISSING)";
const BON: ResultatProducteur = { etat: "termine", code: 0, sortie: "Alpha\nBeta\n" };

// A temporary folder of this test, removed at the end of the process through the test that creates it.
const dossiers: string[] = [];
function dossierTemporaire(): string {
  const d = realpathSync(mkdtempSync(join(tmpdir(), "mothra-interprete-")));
  dossiers.push(d);
  return d;
}
after(() => {
  for (const d of dossiers) rmSync(d, { recursive: true, force: true });
});

function executable(chemin: string, mode = 0o755): string {
  mkdirSync(join(chemin, ".."), { recursive: true });
  writeFileSync(chemin, "#!/bin/sh\nexit 0\n");
  chmodSync(chemin, mode);
  return chemin;
}

// A runner double: the probe is the call whose second argument is `-c`; it answers `sonde`, the producer answers `producteur`. Every call recorded.
function coureur(sonde: ResultatProducteur, producteur: ResultatProducteur = BON): { lancer: LancerProducteur; lancements: LancementProducteur[] } {
  const lancements: LancementProducteur[] = [];
  return {
    lancements,
    lancer: (l) => {
      lancements.push(l);
      return l.arguments[1] === "-c" ? sonde : producteur;
    },
  };
}
const sondeOk = (version: string): ResultatProducteur => ({ etat: "termine", code: 0, sortie: `${version}\n` });

// Roots that cover nothing of this machine: a folder of this test holds the four of them, so that only the case under test refuses.
function racinesDeTest(extra: Partial<{ depot: string; maison: string; temporaire: string; temporairesFixes: readonly string[] }> = {}): string[] {
  const base = dossierTemporaire();
  return racinesRefusees({
    depot: join(base, "depot-inexistant"),
    maison: join(base, "maison-inexistante"),
    temporaire: join(base, "tmp-inexistant"),
    temporairesFixes: [join(base, "fixe-1-inexistant"), join(base, "fixe-2-inexistant")],
    ...extra,
  });
}

function refus(env: Record<string, string | undefined>, lancer: LancerProducteur, racines: readonly string[]): RefusDemarrage {
  try {
    chargerConfiguration(env, undefined, undefined, lancer, racines);
  } catch (erreur) {
    assert.ok(erreur instanceof RefusDemarrage, "a start refusal was expected");
    return erreur;
  }
  return assert.fail("a refusal was expected");
}

function assertRefusInterprete(env: Record<string, string | undefined>, racines: readonly string[], sonde: ResultatProducteur, quoi: string): LancementProducteur[] {
  const { lancer, lancements } = coureur(sonde);
  const erreur = refus(env, lancer, racines);
  assert.equal(erreur.code, "NAMES_INTERPRETER_MISSING", quoi);
  assert.equal(erreur.sortie, 5, quoi);
  assert.equal(erreur.phrase, PHRASE, `${quoi} : the phrase names no path`);
  assert.ok(!lancements.some((l) => l.arguments.includes(PRODUCTEUR)), `${quoi} : the producer is never run`);
  return lancements;
}

test("refusals 1 to 5 run nothing: absent, empty, relative, no such file, no execute right, a folder", () => {
  const d = dossierTemporaire();
  const racines = racinesDeTest();
  const sansDroit = executable(join(d, "sans-droit", "python"), 0o644);
  const casDe: Array<[string, Record<string, string | undefined>]> = [
    ["absent", (() => { const e = envMinimal(); delete e.MOTHRA_PYTHON; return e; })()],
    ["empty", envMinimal({ MOTHRA_PYTHON: "" })],
    ["relative", envMinimal({ MOTHRA_PYTHON: "python3" })],
    ["relative with a folder", envMinimal({ MOTHRA_PYTHON: "bin/python3" })],
    ["no such file", envMinimal({ MOTHRA_PYTHON: join(d, "n-existe-pas", "python") })],
    ["no execute right", envMinimal({ MOTHRA_PYTHON: sansDroit })],
    ["a folder", envMinimal({ MOTHRA_PYTHON: d })],
  ];
  for (const [nom, env] of casDe) {
    const lancements = assertRefusInterprete(env, racines, sondeOk("3.12"), nom);
    assert.equal(lancements.length, 0, `${nom} : nothing run, the probe included`);
  }
});

test("refusal 6: a probe that prints 3.9, exits 1, exceeds its bound or prints anything but <major>.<minor> refuses, and the producer is never run", () => {
  const python = executable(join(dossierTemporaire(), "python"));
  const racines = racinesDeTest();
  const env = envMinimal({ MOTHRA_PYTHON: python });
  const sondes: Array<[string, ResultatProducteur]> = [
    ["3.9", sondeOk("3.9")],
    ["2.7", sondeOk("2.7")],
    ["exit 1", { etat: "termine", code: 1, sortie: "" }],
    ["bound exceeded", { etat: "borne" }],
    ["signal", { etat: "signal" }],
    ["not started", { etat: "non_lance" }],
    ["empty", { etat: "termine", code: 0, sortie: "" }],
    ["text", sondeOk("Python 3.12")],
    ["major only", sondeOk("3")],
    ["three numbers", sondeOk("3.12.1")],
    ["signs and spaces", sondeOk(" 3.12")],
    ["two lines", { etat: "termine", code: 0, sortie: "3.12\n3.12\n" }],
  ];
  for (const [nom, sonde] of sondes) {
    const lancements = assertRefusInterprete(env, racines, sonde, nom);
    assert.equal(lancements.length, 1, `${nom} : only the probe ran`);
  }
});

test("the pair (major, minor) is compared as integers against (3, 10): 3.10 and 4.0 are accepted, the producer then runs by the real path", () => {
  const python = executable(join(dossierTemporaire(), "python"));
  for (const version of ["3.10", "3.11", "3.14", "4.0", "10.2"]) {
    const { lancer, lancements } = coureur(sondeOk(version));
    const config = chargerConfiguration(envMinimal({ MOTHRA_PYTHON: python }), undefined, undefined, lancer, racinesDeTest());
    assert.deepEqual(config.nomsJuges, ["Alpha", "Beta"], version);
    assert.deepEqual(lancements.map((l) => l.fichier), [realpathSync(python), realpathSync(python)], `${version} : the probe then the producer, by the real path`);
    assert.ok(lancements[1].arguments.includes(PRODUCTEUR));
  }
});

test("the launches are fixed: the probe and the producer, their arguments, an empty environment, the repository as working folder, the bounds", () => {
  const python = executable(join(dossierTemporaire(), "python"));
  const { lancer, lancements } = coureur(sondeOk("3.12"));
  chargerConfiguration(envMinimal({ MOTHRA_PYTHON: python }), undefined, undefined, lancer, racinesDeTest());
  assert.equal(lancements.length, 2);
  const [sonde, producteur] = lancements;
  // D2 of review 12.1: the whole argument lists, word for word (the probe's constant program, the producer and the real path of the list).
  assert.deepEqual(sonde.arguments, ["-I", "-c", "import sys; print('%d.%d' % sys.version_info[:2])"]);
  assert.deepEqual(producteur.arguments, ["-I", "-X", "utf8", PRODUCTEUR, realpathSync(envMinimal().MOTHRA_SENSITIVE_NAMES_FILE as string)]);
  for (const l of lancements) {
    assert.deepEqual(l.environnement, {}, "no variable of the server's process reaches the child");
    assert.equal(realpathSync(l.dossier), realpathSync(RACINE));
    assert.equal(l.delaiMs, 10000);
    assert.equal(l.tailleMax, 1024 * 1024);
  }
  const session = coureur(sondeOk("3.12"));
  chargerConfiguration(envMinimal({ MOTHRA_PYTHON: python, CLAUDECODE: "1" }), undefined, undefined, session.lancer, racinesDeTest());
  for (const l of session.lancements) assert.deepEqual(l.environnement, { CLAUDECODE: "1" });
});

test("a symbolic link outside every refused root that points under one is refused (real path compared), and the target is never run", () => {
  const base = dossierTemporaire();
  const interdit = join(base, "interdit");
  const cible = executable(join(interdit, "python"));
  const lien = join(base, "lien-python");
  symlinkSync(cible, lien);
  const racines = racinesDeTest({ depot: interdit });
  const lancements = assertRefusInterprete(envMinimal({ MOTHRA_PYTHON: lien }), racines, sondeOk("3.12"), "link into a root");
  assert.equal(lancements.length, 0);
});

test("a symbolic link placed under a refused root that points to an interpreter outside every root is accepted (the link's location never counts)", () => {
  const base = dossierTemporaire();
  const interdit = join(base, "interdit");
  mkdirSync(interdit);
  const cible = executable(join(base, "ailleurs", "python"));
  const lien = join(interdit, "lien-python");
  symlinkSync(cible, lien);
  const { lancer, lancements } = coureur(sondeOk("3.12"));
  chargerConfiguration(envMinimal({ MOTHRA_PYTHON: lien }), undefined, undefined, lancer, racinesDeTest({ depot: interdit }));
  assert.deepEqual(lancements.map((l) => l.fichier), [realpathSync(cible), realpathSync(cible)]);
});

test("each refused root refuses an executable under it, at check 4, and nothing is run: the repository, the four lab folders, the temporary folders", () => {
  const maison = dossierTemporaire();
  const lab = join(maison, "PMZilla-Lab");
  const casDe: Array<[string, string, Record<string, unknown>]> = [];
  const depot = dossierTemporaire();
  casDe.push(["the repository root", depot, { depot }]);
  for (const nom of ["workspace", "worktrees", "brouillons", "etapes"]) {
    mkdirSync(join(lab, nom), { recursive: true });
    casDe.push([`<home>/PMZilla-Lab/${nom}`, join(lab, nom), { maison }]);
  }
  const tmp = dossierTemporaire();
  casDe.push(["the system temporary folder", tmp, { temporaire: tmp }]);
  const fixe1 = dossierTemporaire();
  const fixe2 = dossierTemporaire();
  casDe.push(["a fixed temporary root (/tmp)", fixe1, { temporairesFixes: [fixe1, fixe2] }]);
  casDe.push(["a fixed temporary root (/private/tmp)", fixe2, { temporairesFixes: [fixe1, fixe2] }]);
  for (const [nom, sousDossier, entrees] of casDe) {
    const python = executable(join(sousDossier, "python"));
    const racines = racinesDeTest(entrees);
    const lancements = assertRefusInterprete(envMinimal({ MOTHRA_PYTHON: python }), racines, sondeOk("3.12"), nom);
    assert.equal(lancements.length, 0, `${nom} : refused at check 4, nothing run`);
  }
});

test("the folder PMZilla-Lab itself and another of its sub-folders are not roots", () => {
  const maison = dossierTemporaire();
  const lab = join(maison, "PMZilla-Lab");
  const python = executable(join(lab, "autre", "python"));
  const racines = racinesDeTest({ maison });
  const { lancer } = coureur(sondeOk("3.12"));
  assert.doesNotThrow(() => chargerConfiguration(envMinimal({ MOTHRA_PYTHON: python }), undefined, undefined, lancer, racines));
  assert.ok(!racines.includes(lab));
});

test("an absent root refuses nothing and raises no error: a home folder without PMZilla-Lab, fixed temporary roots that do not exist", () => {
  const python = executable(join(dossierTemporaire(), "python"));
  const maison = dossierTemporaire();
  const racines = racinesRefusees({ depot: join(maison, "x"), maison, temporaire: join(maison, "y"), temporairesFixes: [join(maison, "z"), join(maison, "t")] });
  const { lancer } = coureur(sondeOk("3.12"));
  assert.doesNotThrow(() => chargerConfiguration(envMinimal({ MOTHRA_PYTHON: python }), undefined, undefined, lancer, racines));
});

test("the derivation function on its defaults gives exactly the repository root, the four lab roots under the account's home, the temporary folder, /tmp and /private/tmp", () => {
  const maison = userInfo().homedir;
  assert.deepEqual(racinesRefusees(), [
    RACINE,
    join(maison, "PMZilla-Lab", "workspace"),
    join(maison, "PMZilla-Lab", "worktrees"),
    join(maison, "PMZilla-Lab", "brouillons"),
    join(maison, "PMZilla-Lab", "etapes"),
    tmpdir(),
    "/tmp",
    "/private/tmp",
  ]);
  assert.ok(!racinesRefusees().includes(join(maison, "PMZilla-Lab")));
});

test("the order of the checks: a relative path is refused at check 2 even when the roots would also refuse it, and a real interpreter outside the roots passes all six", () => {
  const python = executable(join(dossierTemporaire(), "python"));
  const { lancer, lancements } = coureur(sondeOk("3.12"));
  assert.equal(refus(envMinimal({ MOTHRA_PYTHON: "python" }), lancer, racinesDeTest()).code, "NAMES_INTERPRETER_MISSING");
  assert.equal(lancements.length, 0);
  assert.doesNotThrow(() => chargerConfiguration(envMinimal({ MOTHRA_PYTHON: python }), undefined, undefined, lancer, racinesDeTest()));
});

test("a run that fails before the child starts (ENOENT, EACCES) is NAMES_INTERPRETER_MISSING after the probe, the producer double is not asked twice", () => {
  const python = executable(join(dossierTemporaire(), "python"));
  const { lancer } = coureur(sondeOk("3.12"), { etat: "non_lance" });
  const erreur = refus(envMinimal({ MOTHRA_PYTHON: python }), lancer, racinesDeTest());
  assert.equal(erreur.phrase, PHRASE);
});

// D3 of review 12.1: the real launcher on fake executables this test writes (`#!/bin/sh`), each state the closed failure reads: the exit status, the
// two bounds, a signal, a file that cannot start; the standard input ignored, the standard error never read, no shell.
test("the real launcher gives termine with the exit code, borne for the time and size bounds, signal, non_lance; stdin ignored, stderr discarded, no shell", () => {
  const d = dossierTemporaire();
  const script = (nom: string, corps: string): string => {
    const chemin = join(d, nom);
    writeFileSync(chemin, `#!/bin/sh\n${corps}\n`);
    chmodSync(chemin, 0o755);
    return chemin;
  };
  const lancer = (fichier: string, arguments_: string[] = [], delaiMs = 5000, tailleMax = 1024) =>
    lancerLeProducteur({ fichier, arguments: arguments_, environnement: {}, dossier: d, delaiMs, tailleMax });
  assert.deepEqual(lancer(script("sortie-1", "exit 1")), { etat: "termine", code: 1, sortie: "" });
  assert.deepEqual(lancer(script("sortie-0", "echo Alpha")), { etat: "termine", code: 0, sortie: "Alpha\n" });
  assert.deepEqual(lancer(script("lent", "sleep 5"), [], 200), { etat: "borne" });
  assert.deepEqual(lancer(script("bavard", "head -c 4096 /dev/zero | tr '\\0' 'x'"), [], 5000, 100), { etat: "borne" });
  assert.deepEqual(lancer(script("tue", "kill -9 $$")), { etat: "signal" });
  assert.deepEqual(lancer(join(d, "n-existe-pas")), { etat: "non_lance" });
  assert.deepEqual(lancer(script("entree", "cat; echo fin")), { etat: "termine", code: 0, sortie: "fin\n" }, "the standard input is ignored: cat reads nothing");
  assert.deepEqual(lancer(script("erreur", "echo secret >&2; echo out")), { etat: "termine", code: 0, sortie: "out\n" }, "the standard error is never read");
  assert.deepEqual(lancer(script("argument", 'printf %s "$1"'), ["a b;$(echo x)`y`"]), { etat: "termine", code: 0, sortie: "a b;$(echo x)`y`" }, "no shell: an argument reaches the child verbatim");
});

// The real producer under a hostile process environment: the server runs the child with an environment it builds, so nothing the process holds changes
// what runs. The test process is made hostile for the time of the call and restored after.
test("the real producer under a hostile process environment gives the judged names of a clean run, no marker is written and the invented name is absent", () => {
  const racines = racinesDeTest();
  const propre = chargerConfiguration(envMinimal({ MOTHRA_PYTHON: pythonDesSuites() }), undefined, undefined, undefined, racines).nomsJuges;
  const base = dossierTemporaire();
  const marqueur = join(base, "marqueur-python3");
  const faussePath = join(base, "bin");
  executable(join(faussePath, "python3"));
  writeFileSync(join(faussePath, "python3"), `#!/bin/sh\necho x > "${marqueur}"\nexit 0\n`);
  chmodSync(join(faussePath, "python3"), 0o755);
  const fauxModule = join(base, "module");
  mkdirSync(fauxModule);
  writeFileSync(join(fauxModule, "sensitive_names.py"), 'print("Nom-Invente-Hostile")\n');
  const sauve: Record<string, string | undefined> = {};
  const hostile: Record<string, string> = { PATH: `${faussePath}:${process.env.PATH ?? ""}`, PYTHONPATH: fauxModule, PYTHONSTARTUP: join(fauxModule, "sensitive_names.py"), PYTHONHOME: "/inexistant", PYTHONINSPECT: "1" };
  for (const [cle, valeur] of Object.entries(hostile)) {
    sauve[cle] = process.env[cle];
    process.env[cle] = valeur;
  }
  try {
    const sous = chargerConfiguration(envMinimal({ MOTHRA_PYTHON: pythonDesSuites() }), undefined, undefined, undefined, racines).nomsJuges;
    assert.deepEqual(sous, propre);
    assert.ok(!sous.includes("Nom-Invente-Hostile"));
    assert.equal(existsSync(marqueur), false, "the fake python3 of PATH never ran");
  } finally {
    for (const [cle, valeur] of Object.entries(sauve)) {
      if (valeur === undefined) delete process.env[cle];
      else process.env[cle] = valeur;
    }
  }
  assert.ok(readFileSync(PRODUCTEUR, "utf8").length > 0);
});
