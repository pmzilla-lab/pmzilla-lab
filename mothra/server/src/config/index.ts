// Typed configuration module (mothra-slices D17): the closed list of settings and secrets of the server, validated at start-up before
// listening and before any connection. It is the ONLY module of the server that reads the environment (a static test checks it): every
// other module receives the typed, validated object.
// A refusal names the variable, never its value and never the content of a secret file. Unknown variables are ignored, never echoed.
import { execFileSync } from "node:child_process";
import { accessSync, constants, lstatSync, readFileSync, realpathSync, statSync } from "node:fs";
import { tmpdir, userInfo } from "node:os";
import { dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { PLANCHER } from "@mothra/contract";
import Type from "typebox";
import Value from "typebox/value";

import { RefusDemarrage } from "../refus.ts";

export type Environnement = Record<string, string | undefined>;

export const VARIABLES = {
  hote: "MOTHRA_HOST",
  port: "MOTHRA_PORT",
  seuil: "MOTHRA_THRESHOLD",
  jeu: "MOTHRA_DATASET",
  baseHote: "MOTHRA_DB_HOST",
  baseNom: "MOTHRA_DB_NAME",
  basePort: "PMZILLA_LAB_DB_PORT",
  basePortJetable: "DBTEST_PORT",
  // The secret of Mothra's own views role (audit #629 A-80, decision R-20261107-26 (3a)): no longer the secret of pmzilla_flow_views, which stays
  // the role of tools/flow_views.py.
  secretBase: "PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS",
  secretBaseFichier: "PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS_FILE",
  // Second secret (task 16.1, ADR 0006): the storage role of the schema mothra, same sources as the first.
  secretStockage: "PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA",
  secretStockageFichier: "PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_FILE",
  // The two lists of names a written text is checked against (task 18.3, design D17, D20, ADR 0007): paths read once at start-up, by the
  // server only. On the Mac the author's launch sets them to the files the pre-commit hook reads; hosted, to mounted files.
  nomsSensibles: "MOTHRA_SENSITIVE_NAMES_FILE",
  nomsEquipes: "MOTHRA_TEAM_NAMES_FILE",
  // The team-name display (D17, D35, R-20261104-33 and -35): off by default; falls with single sign-on (R-20261104-36, N3 (a)).
  afficherNomsEquipes: "MOTHRA_SHOW_TEAM_NAMES",
  // Audit #629, A-67 (b), R-20261107-30: the path of flux.yaml, read at start-up for its `flow_views_min_cell` only, to refuse a threshold that
  // differs from the Python one. Optional on the synthetic dataset (absent: no comparison); required on the real one (R-20261122-39).
  // Remplace / retrait : tombe au désherbage d'Hydra (flux.yaml source unique, MOTHRA_THRESHOLD retiré).
  reglagesFlux: "MOTHRA_FLUX_SETTINGS_FILE",
  // The administrator (design L5, task 5.4): optional, the identifier of the user designated as administrator. Wired to the guard by task 9.1
  // (D-W2-2 applied). Removal: with single sign-on (slice 5, D18), like MOTHRA_SHOW_TEAM_NAMES. Replaces: nothing.
  admin: "MOTHRA_ADMIN_USER",
  // The interpreter of the producer of the judged names (design L14, R-20261116-01): mandatory, no default, never read from PATH; the only setting that
  // chooses an executable, and it chooses the interpreter only. Task 9.4 reads it and uses its real path; the other checks of the setting are task 16.4.
  // Removal: with the producer (the setting falls with it, or by a decision of the author). Replaces: nothing.
  interprete: "MOTHRA_PYTHON",
  // The two data files of the big room planning (mothra-bigroom-event-plan, BR9, BR25): the big room model of the organisation and the holiday calendars.
  // Paths only, optional: read at start by the routes' own readers; a missing or invalid model makes the routes of the event plan answer 500.
  modeleBigRoom: "MOTHRA_BIG_ROOM_MODEL_FILE",
  feriesBigRoom: "MOTHRA_HOLIDAY_CALENDARS_FILE",
  marqueurSession: "CLAUDECODE",
} as const;

// The only role the server connects under for the views: Mothra's own views role, limited to the views of contrats/vues.json (invariant 1,
// audit #629 A-80). It is not pmzilla_flow_views, the role shared with tools/flow_views.py. Not a setting.
export const ROLE_DES_VUES = "pmzilla_mothra_views";
// The only role of the server's second connection: the storage role, limited to the schema mothra (ADR 0006). Not a setting.
export const ROLE_DE_STOCKAGE = "pmzilla_mothra";

const SchemaHote = Type.String({ pattern: "^[A-Za-z0-9._:-]{1,255}$" });
// Strict decimal form, as tests/db/garde_base_jetable.py: no sign, no space, no leading zero, 1 to 5 digits (the bound 65535 is checked after).
const SchemaPort = Type.String({ pattern: "^[1-9][0-9]{0,4}$" });
const SchemaNomDeBase = Type.String({ pattern: "^[a-z][a-z0-9_]{0,62}$" });
const SchemaSeuil = Type.String({ pattern: "^[0-9]{1,9}$" });
// The identifier pattern of `mothra.users` (the same as MOTIF_UTILISATEUR of the sheet routes, kept here so that the configuration module
// imports no route).
const SchemaUtilisateur = Type.String({ pattern: "^[a-z0-9][a-z0-9_-]{0,63}$" });

export type JeuDeDonnees = "synthetic" | "real";
const JEUX: readonly string[] = ["synthetic", "real"];

export interface Configuration {
  ecoute: { hote: string; port: number };
  base: { hote: string; port: number; nom: string; utilisateur: string; motDePasse: () => string };
  // The second connection: same server and database, the storage role and its own secret.
  stockage: { hote: string; port: number; nom: string; utilisateur: string; motDePasse: () => string };
  seuil: number | null;
  // The judged names of the single source (`load_judged_names` of tools/sensitive_names.py), served by the producer at start (design L14, task 9.4):
  // the names of the list then the distinctive names of its neighbouring extract. Never empty. The identifier judge of the account routes reads
  // them and nothing else.
  nomsJuges: string[];
  // The dataset setting (design D17, D34): mandatory, no default.
  jeu: JeuDeDonnees;
  // The team-name display setting (D35): false when absent or `false`, true for `true`; any other value is refused at start.
  afficherNomsEquipes: boolean;
  // The administrator setting (design L5): the identifier designated, or null when absent. The stored role confirms it at start.
  admin: string | null;
  // The lab connection port variable (PMZILLA_LAB_DB_PORT) when it is set, null otherwise.
  portLab: number | null;
  // The paths of the two data files of the big room planning: the variable, else the synthetic example file on the synthetic dataset, else null.
  bigRoom: { fichierModele: string | null; fichierFeries: string | null };
  // The Claude Code session marker is set.
  session: boolean;
  // The throwaway database port variable is set.
  baseJetable: boolean;
}

type LireFichier = (chemin: string) => string;

// The producer run (design L14, "Launch"): one call, no shell. `etat`: `termine` (the child ran and ended with `code`, `sortie` its standard output),
// `non_lance` (the run failed before the child started: ENOENT, EACCES, the file removed or changed after the checks), `borne` (a bound of time or
// size exceeded) or `signal` (the child was killed by a signal). The child's standard error is discarded, never read.
export interface LancementProducteur {
  fichier: string;
  arguments: readonly string[];
  environnement: Readonly<Record<string, string>>;
  dossier: string;
  delaiMs: number;
  tailleMax: number;
}
export type ResultatProducteur = { etat: "termine"; code: number; sortie: string } | { etat: "non_lance" } | { etat: "borne" } | { etat: "signal" };
export type LancerProducteur = (lancement: LancementProducteur) => ResultatProducteur;

// The repository root, resolved from this module (mothra/server/src/config/): the working folder of the producer and the place of its script. A
// constant, never a setting.
const RACINE_DU_DEPOT = resolve(dirname(fileURLToPath(import.meta.url)), "../../../..");
const PRODUCTEUR_DES_NOMS = join(RACINE_DU_DEPOT, "tools", "judged_names_feed.py");
const DELAI_PRODUCTEUR_MS = 10_000;
const TAILLE_MAX_PRODUCTEUR = 1024 * 1024;
const ECHECS_DE_LANCEMENT = ["ENOENT", "EACCES", "EPERM", "ENOTDIR"];
// The real run, the only call to `node:child_process` of the server (a static test): `execFileSync`, never `exec` and never a shell
// (`shell: false`), an ignored standard input, the standard error discarded, the two bounds of the launch. Replaces: nothing. Removal: with the
// producer (design L14).
export const lancerLeProducteur: LancerProducteur = (lancement) => {
  try {
    const sortie = execFileSync(lancement.fichier, [...lancement.arguments], {
      shell: false,
      env: { ...lancement.environnement },
      cwd: lancement.dossier,
      stdio: ["ignore", "pipe", "ignore"],
      timeout: lancement.delaiMs,
      maxBuffer: lancement.tailleMax,
      encoding: "utf8",
    });
    return { etat: "termine", code: 0, sortie };
  } catch (erreur) {
    const e = erreur as { code?: string; status?: number | null; signal?: string | null; stdout?: string };
    if (e.code !== undefined && ECHECS_DE_LANCEMENT.includes(e.code)) return { etat: "non_lance" };
    if (e.code === "ETIMEDOUT" || e.code === "ENOBUFS") return { etat: "borne" };
    if (typeof e.status === "number") return { etat: "termine", code: e.status, sortie: typeof e.stdout === "string" ? e.stdout : "" };
    return e.signal ? { etat: "signal" } : { etat: "borne" };
  }
};

// The refused roots (design L14, "Refused roots", R-20261116-01, -05, -06): an interpreter whose real path lies under one of them is refused. One
// function derives the eight from four inputs, whose defaults are the server's location, the home folder of the account database (`os.userInfo()`,
// never HOME), the system's temporary folder and the two fixed temporary roots; no setting chooses, adds or removes a root. The home folder holds
// four lab folders as constants; `PMZilla-Lab` itself and its other sub-folders are not roots. A root that does not exist refuses nothing.
export interface EntreesDesRacines {
  depot: string;
  maison: string;
  temporaire: string;
  temporairesFixes: readonly string[];
}
const DOSSIERS_DU_LAB = ["workspace", "worktrees", "brouillons", "etapes"] as const;
const TEMPORAIRES_FIXES = ["/tmp", "/private/tmp"] as const;

export function racinesRefusees(entrees: Partial<EntreesDesRacines> = {}): string[] {
  const depot = entrees.depot ?? RACINE_DU_DEPOT;
  const maison = entrees.maison ?? userInfo().homedir;
  const temporaire = entrees.temporaire ?? tmpdir();
  const fixes = entrees.temporairesFixes ?? TEMPORAIRES_FIXES;
  return [depot, ...DOSSIERS_DU_LAB.map((nom) => join(maison, "PMZilla-Lab", nom)), temporaire, ...fixes];
}

// Whether a real path lies under a root (equal to it, or beginning with it and the separator), the root's own real path compared; an absent root
// refuses nothing.
function sousUneRacine(reel: string, racines: readonly string[]): boolean {
  return racines.some((racine) => {
    let reelleRacine: string;
    try {
      reelleRacine = realpathSync(racine);
    } catch {
      return false;
    }
    return reel === reelleRacine || reel.startsWith(reelleRacine.endsWith(sep) ? reelleRacine : `${reelleRacine}${sep}`);
  });
}

// The version probe: a constant program that prints `<major>.<minor>` (design L14, check 6). Run by the same real path, with the launch's bounds.
const PROGRAMME_DE_SONDE = "import sys; print('%d.%d' % sys.version_info[:2])";
const VERSION_MINIMALE: readonly [number, number] = [3, 10];

// The judged names, from the producer (design L14). The six checks of the interpreter setting, in order, each failure `NAMES_INTERPRETER_MISSING`
// without a path: (1) absent or empty, (2) not an absolute path, (3) no real path, (4) under a refused root, (5) not a regular file the server's
// user may execute, (6) the version probe fails or gives a pair below (3, 10). Nothing is run before check 6. Then the run of the producer by the
// same real path with the fixed launch. Closed failure: any failure stops the start, never an empty list or the list alone. A refusal names the
// variable of the list for an exit 3 or 4 of the producer, never a path or a name.
function nomsJugesDuProducteur(env: Environnement, lancer: LancerProducteur, session: boolean, racines: readonly string[]): string[] {
  const refuse = (): never => {
    throw new RefusDemarrage("NAMES_INTERPRETER_MISSING");
  };
  const valeur = present(env, VARIABLES.interprete);
  if (valeur === undefined || !isAbsolute(valeur)) {
    return refuse();
  }
  let interprete: string;
  try {
    interprete = realpathSync(valeur);
  } catch {
    return refuse();
  }
  if (sousUneRacine(interprete, racines)) {
    return refuse();
  }
  try {
    if (!statSync(interprete).isFile()) return refuse();
    accessSync(interprete, constants.X_OK);
  } catch {
    return refuse();
  }
  const sonde = lancer({
    fichier: interprete,
    arguments: ["-I", "-c", PROGRAMME_DE_SONDE],
    environnement: session ? { CLAUDECODE: "1" } : {},
    dossier: RACINE_DU_DEPOT,
    delaiMs: DELAI_PRODUCTEUR_MS,
    tailleMax: TAILLE_MAX_PRODUCTEUR,
  });
  const version = sonde.etat === "termine" && sonde.code === 0 ? /^(\d+)\.(\d+)\n?$/.exec(sonde.sortie) : null;
  if (version === null || Number(version[1]) < VERSION_MINIMALE[0] || (Number(version[1]) === VERSION_MINIMALE[0] && Number(version[2]) < VERSION_MINIMALE[1])) {
    return refuse();
  }
  // The real path of the list, so that it never begins with a hyphen; a path that does not resolve is passed as it is and the producer refuses it.
  let liste = resolve(present(env, VARIABLES.nomsSensibles) ?? "");
  try {
    liste = realpathSync(liste);
  } catch {
    // the producer answers (exit 3)
  }
  const resultat = lancer({
    fichier: interprete,
    arguments: ["-I", "-X", "utf8", PRODUCTEUR_DES_NOMS, liste],
    // The environment is built here, never the process's: empty, but the session marker when the configuration says the server runs in a session.
    environnement: session ? { CLAUDECODE: "1" } : {},
    dossier: RACINE_DU_DEPOT,
    delaiMs: DELAI_PRODUCTEUR_MS,
    tailleMax: TAILLE_MAX_PRODUCTEUR,
  });
  if (resultat.etat === "non_lance") throw new RefusDemarrage("NAMES_INTERPRETER_MISSING");
  if (resultat.etat !== "termine") throw new RefusDemarrage("NAMES_SOURCE_UNAVAILABLE");
  if (resultat.code === 3 || resultat.code === 4) invalide(VARIABLES.nomsSensibles);
  if (resultat.code === 5) invalide(VARIABLES.nomsEquipes);
  if (resultat.code !== 0) throw new RefusDemarrage("NAMES_SOURCE_UNAVAILABLE");
  const noms = resultat.sortie.split("\n").map((ligne) => ligne.replace(/\r$/, "")).filter((ligne) => ligne.trim() !== "");
  if (noms.length === 0) throw new RefusDemarrage("NAMES_SOURCE_UNAVAILABLE");
  return noms;
}

function present(env: Environnement, nom: string): string | undefined {
  const valeur = env[nom];
  return valeur === undefined || valeur === "" ? undefined : valeur;
}

function invalide(variable: string): never {
  throw new RefusDemarrage("SETTING_INVALID", variable);
}

function texte(env: Environnement, variable: string, schema: typeof SchemaHote, parDefaut?: string): string {
  const valeur = present(env, variable) ?? parDefaut;
  if (valeur === undefined) {
    throw new RefusDemarrage("SETTING_MISSING", variable);
  }
  if (!Value.Check(schema, valeur)) {
    return invalide(variable);
  }
  return valeur;
}

function port(env: Environnement, variable: string, parDefaut?: string): number {
  const nombre = Number(texte(env, variable, SchemaPort, parDefaut));
  return nombre <= 65535 ? nombre : invalide(variable);
}

// One secret: from the mounted file named by `<NAME>_FILE` when that variable is set, else from the per-role variable. A refusal names the
// variable it read (the file variable when the file is the source), never a value and never a path.
function secret(env: Environnement, lireFichier: LireFichier, variable: string, variableFichier: string): string {
  const fichier = present(env, variableFichier);
  if (fichier !== undefined) {
    let contenu: string;
    try {
      contenu = lireFichier(fichier);
    } catch {
      throw new RefusDemarrage("SECRET_MISSING", variableFichier);
    }
    const valeur = contenu.replace(/\r?\n$/, "");
    if (valeur === "") {
      throw new RefusDemarrage("SECRET_MISSING", variableFichier);
    }
    return valeur;
  }
  const direct = present(env, variable);
  if (direct === undefined) {
    throw new RefusDemarrage("SECRET_MISSING", variable);
  }
  return direct;
}

function lire(lireFichier: LireFichier, variable: string, chemin: string): string {
  try {
    return lireFichier(chemin);
  } catch {
    return invalide(variable);
  }
}

// The two settings of the names lists, read as PATHS only (design L14, task 16.2b, R-20261115-87 S1, R-20261115-89, R-20261116-02): the server opens
// neither file, the producer does; the existence of the neighbouring extract is read by a status call, never by an open. The list missing is
// SETTING_MISSING; `MOTHRA_TEAM_NAMES_FILE` must designate the extract that neighbours the list (`equipes-lisibles.yaml`, in the folder of the real path
// of the list): absent while that extract exists, SETTING_MISSING; absent while no extract neighbours the list, accepted (the server then starts with
// the names of the list alone); set to any other file, or to the neighbour while no file is there, SETTING_INVALID. A refusal names the variable only.
const NOM_DE_L_EXTRAIT = "equipes-lisibles.yaml";
function reglesDesListes(env: Environnement): void {
  const liste = present(env, VARIABLES.nomsSensibles);
  if (liste === undefined) {
    throw new RefusDemarrage("SETTING_MISSING", VARIABLES.nomsSensibles);
  }
  let reelleDeLaListe = resolve(liste);
  try {
    reelleDeLaListe = realpathSync(reelleDeLaListe);
  } catch {
    // a list that does not resolve: the producer refuses it (exit 3), the neighbour is looked up beside the normalised path
  }
  const voisin = join(dirname(reelleDeLaListe), NOM_DE_L_EXTRAIT);
  let existe = true;
  try {
    lstatSync(voisin);
  } catch {
    existe = false;
  }
  const reglage = present(env, VARIABLES.nomsEquipes);
  if (reglage === undefined) {
    if (existe) {
      throw new RefusDemarrage("SETTING_MISSING", VARIABLES.nomsEquipes);
    }
    return;
  }
  if (!existe) {
    return invalide(VARIABLES.nomsEquipes);
  }
  try {
    if (realpathSync(resolve(reglage)) !== realpathSync(voisin)) {
      invalide(VARIABLES.nomsEquipes);
    }
  } catch (erreur) {
    if (erreur instanceof RefusDemarrage) throw erreur;
    invalide(VARIABLES.nomsEquipes);
  }
}

// The folder of the fictitious lists (mothra/server/test/listes/), resolved from this module (mothra/server/src/config/).
const DOSSIER_LISTES_FICTIVES = resolve(dirname(fileURLToPath(import.meta.url)), "../../test/listes");

// The synthetic example files of the big room planning (mothra/server/exemples/), resolved from this module. They are the default of the two
// big room variables on the synthetic dataset only (the demo and the e2e server): the real dataset never defaults, an absent variable stays null.
// Replaces: the two variables posed by tools/e2e_steps.sh. Removal: with the synthetic demo.
const DOSSIER_EXEMPLES = resolve(dirname(fileURLToPath(import.meta.url)), "../../exemples");
const MODELE_BIG_ROOM_EXEMPLE = join(DOSSIER_EXEMPLES, "big-room-modele-exemple.json");
const FERIES_BIG_ROOM_EXEMPLE = join(DOSSIER_EXEMPLES, "big-room-feries-exemple.json");

// Whether a path, once normalised (dot segments removed), lies inside the folder of the fictitious lists. A symbolic link is resolved
// when the file exists; a path that does not resolve is judged on its normalised text.
function dansListesFictives(chemin: string): boolean {
  let reel = resolve(chemin);
  try {
    reel = realpathSync(reel);
  } catch {
    // not resolvable: the normalised text decides
  }
  const dossier = (() => {
    try {
      return realpathSync(DOSSIER_LISTES_FICTIVES);
    } catch {
      return DOSSIER_LISTES_FICTIVES;
    }
  })();
  const rel = relative(dossier, reel);
  if (rel === "" || rel === ".." || rel.startsWith(`..${sep}`) || isAbsolute(rel)) {
    return false;
  }
  // A hard link placed under test/listes/ to a file elsewhere would pass the path test: a file with several links is refused.
  // Remplace : rien. Retrait : permanent tant que les sessions ne lisent aucune donnée réelle (avec A-62).
  try {
    if (statSync(reel).nlink > 1) {
      return false;
    }
  } catch {
    // absent file: the normalised text decided above
  }
  return true;
}

// The `flow_views_min_cell` of flux.yaml, read by one regular expression, without YAML (A-67 (b)). A missing key is the floor, as in
// `seuil_configure` of tools/flow_views.py; a value that is not a plain integer is SETTING_INVALID naming the file variable.
// Limits of the reading by regular expression, against the YAML reader of Python: a quoted value (`"5"`) is not a plain integer, so it is
// refused (closed); a key written twice gives the first one (Python's YAML would refuse the duplicate or keep the last); a broken YAML
// elsewhere in the file does not stop the start-up, where Python refuses the file. In each case the effect is closed or leaks nothing:
// the threshold read is never below the floor, and a wrong value only raises or keeps the masking.
// Remplace / retrait : tombe au désherbage d'Hydra (flux.yaml source unique, MOTHRA_THRESHOLD retiré).
const MOTIF_SEUIL_FLUX = /^flow_views_min_cell:[ \t]*([^\s#]*)[ \t]*(?:#.*)?$/m;

function seuilDeFlux(lireFichier: LireFichier, variable: string, fichier: string): number {
  const correspondance = MOTIF_SEUIL_FLUX.exec(lire(lireFichier, variable, fichier));
  if (correspondance === null) {
    return PLANCHER;
  }
  if (!Value.Check(SchemaSeuil, correspondance[1])) {
    return invalide(variable);
  }
  return Math.max(PLANCHER, Number(correspondance[1]));
}

// Validates the whole closed list; the first failing item stops, in the fixed order below.
// `lireFichier` reads the secret files; `lireListe` reads the two lists of names (a separate reader, so that a test that fakes the secret
// files does not have to serve the lists).
export function chargerConfiguration(
  env: Environnement,
  lireFichier: LireFichier = (chemin) => readFileSync(chemin, "utf8"),
  lireListe: LireFichier = (chemin) => readFileSync(chemin, "utf8"),
  // The run of the producer of the judged names (design L14): a parameter, as the readers of files are, its default being the real run.
  lancerProducteur: LancerProducteur = lancerLeProducteur,
  // The refused roots of the interpreter (design L14): a parameter, its default the derivation function on its defaults; a test gives roots that do
  // not cover its own temporary folder. Never a setting.
  racines: readonly string[] = racinesRefusees(),
): Configuration {
  const hote = texte(env, VARIABLES.hote, SchemaHote, "127.0.0.1");
  const portEcoute = port(env, VARIABLES.port, "3000");
  const reglage = present(env, VARIABLES.seuil);
  if (reglage !== undefined && !Value.Check(SchemaSeuil, reglage)) {
    invalide(VARIABLES.seuil);
  }
  // The dataset setting: no default; missing is SETTING_MISSING, any other value than the two is SETTING_INVALID (the value is never echoed).
  const jeu = present(env, VARIABLES.jeu);
  if (jeu === undefined) {
    throw new RefusDemarrage("SETTING_MISSING", VARIABLES.jeu);
  }
  if (!JEUX.includes(jeu)) {
    invalide(VARIABLES.jeu);
  }
  // The team-name display: a closed boolean, off by default; any other text is SETTING_INVALID naming the variable only.
  const noms = present(env, VARIABLES.afficherNomsEquipes);
  if (noms !== undefined && noms !== "true" && noms !== "false") {
    invalide(VARIABLES.afficherNomsEquipes);
  }
  // The administrator: optional (absent, no caller is administrator); a value that is not an identifier of mothra.users is SETTING_INVALID
  // naming the variable only.
  const admin = present(env, VARIABLES.admin) ?? null;
  if (admin !== null && !Value.Check(SchemaUtilisateur, admin)) {
    invalide(VARIABLES.admin);
  }
  const baseJetable = present(env, VARIABLES.basePortJetable) !== undefined;
  const baseHote = texte(env, VARIABLES.baseHote, SchemaHote, "127.0.0.1");
  // No default database name: without MOTHRA_DB_NAME the server refuses to start (SETTING_MISSING naming the variable).
  const baseNom = texte(env, VARIABLES.baseNom, SchemaNomDeBase);
  const portLab = present(env, VARIABLES.basePort) === undefined ? null : port(env, VARIABLES.basePort);
  const portBase = baseJetable ? port(env, VARIABLES.basePortJetable) : port(env, VARIABLES.basePort);
  const mot = secret(env, lireFichier, VARIABLES.secretBase, VARIABLES.secretBaseFichier);
  const motStockage = secret(env, lireFichier, VARIABLES.secretStockage, VARIABLES.secretStockageFichier);
  // After the secrets: the earlier refusals keep their order.
  // A-62 (audit 629, L3-03): in a session the sensitive-names list can only be a fictitious list of mothra/server/test/listes/ (the 422
  // answer of a sheet text confirms a name: with a free path, the real closed list would be probed). Checked on the path text, before
  // any read; the refusal names the variable only. Replaces: nothing. Removal: permanent while sessions never read real data.
  if (present(env, VARIABLES.marqueurSession) !== undefined) {
    const liste = present(env, VARIABLES.nomsSensibles);
    if (liste !== undefined && !dansListesFictives(liste)) {
      invalide(VARIABLES.nomsSensibles);
    }
    // Same control for the team-names extract (R-20261107-27, decision 5): in a session only a fictitious list (realpath, hard link).
    // Replaces: nothing. Removal: permanent while sessions never read real data (with A-62).
    const extrait = present(env, VARIABLES.nomsEquipes);
    if (extrait !== undefined && !dansListesFictives(extrait)) {
      invalide(VARIABLES.nomsEquipes);
    }
  }
  reglesDesListes(env);
  // A-67 (b): when the path of flux.yaml is given, both thresholds (the setting absent counting as the floor) must be equal; the refusal names
  // the two variables, never a value.
  // R-20261122-39 (option C1): on the real dataset the path is required (SETTING_MISSING naming the variable), so that MOTHRA_THRESHOLD is
  // always compared with the threshold of flux.yaml on real data; the synthetic dataset keeps the path optional.
  // Remplace / retrait : tombe au désherbage d'Hydra (flux.yaml source unique, MOTHRA_THRESHOLD retiré).
  const fichierFlux = present(env, VARIABLES.reglagesFlux);
  if (fichierFlux === undefined && jeu === "real") {
    throw new RefusDemarrage("SETTING_MISSING", VARIABLES.reglagesFlux);
  }
  if (fichierFlux !== undefined) {
    const seuilFlux = seuilDeFlux(lireListe, VARIABLES.reglagesFlux, fichierFlux);
    if (Math.max(PLANCHER, reglage === undefined ? PLANCHER : Number(reglage)) !== seuilFlux) {
      throw new RefusDemarrage("SETTING_INVALID", `${VARIABLES.seuil} ${VARIABLES.reglagesFlux}`);
    }
  }
  // Last of the configuration checks: the judged names of the single source, once, before listening (design L14). Nothing is run before.
  const session = present(env, VARIABLES.marqueurSession) !== undefined;
  const nomsJuges = nomsJugesDuProducteur(env, lancerProducteur, session, racines);
  return {
    nomsJuges,
    ecoute: { hote, port: portEcoute },
    base: { hote: baseHote, port: portBase, nom: baseNom, utilisateur: ROLE_DES_VUES, motDePasse: () => mot },
    stockage: { hote: baseHote, port: portBase, nom: baseNom, utilisateur: ROLE_DE_STOCKAGE, motDePasse: () => motStockage },
    seuil: reglage === undefined ? null : Number(reglage),
    jeu: jeu as JeuDeDonnees,
    afficherNomsEquipes: noms === "true",
    bigRoom: {
      fichierModele: present(env, VARIABLES.modeleBigRoom) ?? (jeu === "synthetic" ? MODELE_BIG_ROOM_EXEMPLE : null),
      fichierFeries: present(env, VARIABLES.feriesBigRoom) ?? (jeu === "synthetic" ? FERIES_BIG_ROOM_EXEMPLE : null),
    },
    admin,
    portLab,
    session,
    baseJetable,
  };
}

// The one place where the process environment is read.
export function lireEnvironnement(): Environnement {
  return process.env;
}
