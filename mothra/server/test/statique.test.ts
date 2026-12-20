// Static checks over the server sources: only the configuration module reads the environment (task 6.8, mothra-server "Direct
// environment read"), and no module makes an outgoing network call (task 6.6, invariant 6). Pure functions over file contents first.
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

interface Source {
  chemin: string; // relative to server/src, "/" separators
  contenu: string;
}

const LECTURE_ENVIRONNEMENT = [
  /\bprocess\s*\.\s*env\b/,
  /\bprocess\s*\[\s*["'`]env["'`]\s*\]/,
  /\bimport\.meta\.env\b/,
  /\bloadEnvFile\b/,
  /\bgetBuiltinModule\b/,
  /\bfrom\s*["'](?:node:)?process["']/,
  /\brequire\s*\(\s*["'](?:node:)?process["']\s*\)/,
];

const APPEL_SORTANT = [
  /\bfetch\s*\(/,
  /\bXMLHttpRequest\b/,
  /\bWebSocket\b/,
  /\bEventSource\b/,
  /\bfrom\s*["'](?:node:)?(?:http|https|http2|net|tls|dgram|dns|dns\/promises|worker_threads|cluster)["']/,
  /\bimport\s*\(\s*["'](?:node:)?(?:http|https|http2|net|tls|dgram|dns)["']\s*\)/,
  /\brequire\s*\(\s*["'](?:node:)?(?:http|https|http2|net|tls|dgram|dns)["']\s*\)/,
  /["']https?:\/\//,
];

// The patterns of `node:child_process` (design L14, task 9.4, R-20261124-44 Q2): the configuration module, and it alone, is spared them, for the one
// call that runs the producer of the judged names; it stays subject to every pattern above (network, worker_threads, cluster). A test below
// holds that module to one call, by `execFileSync`, to the producer.
const PROCESSUS_ENFANT = [
  /\bfrom\s*["'](?:node:)?child_process["']/,
  /\bimport\s*\(\s*["'](?:node:)?child_process["']\s*\)/,
  /\brequire\s*\(\s*["'](?:node:)?child_process["']\s*\)/,
];

export function modulesLisantEnvironnement(sources: Source[]): string[] {
  return sources.filter((s) => s.chemin !== "config/index.ts" && LECTURE_ENVIRONNEMENT.some((m) => m.test(s.contenu))).map((s) => s.chemin);
}

export function modulesAppelantDehors(sources: Source[]): string[] {
  return sources
    .filter((s) => APPEL_SORTANT.some((m) => m.test(s.contenu)) || (s.chemin !== "config/index.ts" && PROCESSUS_ENFANT.some((m) => m.test(s.contenu))))
    .map((s) => s.chemin);
}

// What the configuration module does with `node:child_process` (design L14, "Launch"; R-20261124-44 Q2): the calls that start a process, found in
// the code without its comments, and the shell. Pure over the text.
export interface UsageDesProcessus {
  appels: string[]; // the names of the functions that start a process, in order (`exec`, `execSync`, `execFile`, `execFileSync`, `spawn`, `spawnSync`, `fork`)
  shell: boolean; // `shell: true` or a `shell:` that is not the literal `false`
  importes: string[]; // the names imported from `node:child_process`
  mentions: number; // every mention of the module in the code: static import of any form, `require`, `import(`, `getBuiltinModule`
  appelsMembres: string[]; // the calls through a member (`cp.execSync(`, `require(...).exec(`, `(await import(...)).spawn(`), a regular expression's `.exec(` apart
  identifiantsExecFileSync: number; // the occurrences of the identifier `execFileSync` (the import and the call: two; a third is an alias)
}

export function usageDesProcessus(source: string): UsageDesProcessus {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/^\s*\/\/.*$/gm, "");
  const appels = [...code.matchAll(/(?<![.\w])(exec|execSync|execFile|execFileSync|spawn|spawnSync|fork)\s*\(/g)].map((m) => m[1]);
  const shell = [...code.matchAll(/\bshell\s*:\s*([^,}\s]+)/g)].some((m) => m[1] !== "false");
  const importes = [...code.matchAll(/import\s*\{([^}]*)\}\s*from\s*["'](?:node:)?child_process["']/g)].flatMap((m) => m[1].split(",").map((n) => n.trim()).filter((n) => n !== ""));
  const mentions = [...code.matchAll(/child_process/g)].length;
  // A member `.exec(` right after a regular expression literal (`/…/flags.exec(`) or a constant named in capitals (`MOTIF_SEUIL_FLUX.exec(`) is the
  // RegExp method, not a process call; the mention rule above still names every route to the module.
  const appelsMembres = [...code.matchAll(/(?<!\/[dgimsuvy]*|\b[A-Z][A-Z0-9_]*)\.(exec|execSync|execFile|execFileSync|spawn|spawnSync|fork)\s*\(/g)].map((m) => m[1]);
  const identifiantsExecFileSync = [...code.matchAll(/\bexecFileSync\b/g)].length;
  return { appels, shell, importes, mentions, appelsMembres, identifiantsExecFileSync };
}

// The rule: one call, `execFileSync` (the synchronous `execFile`), imported by name, no shell, the module mentioned once (that import), no member call,
// the identifier `execFileSync` twice (D1 of review 12.1: a namespace, default, `require`, `import(` or `getBuiltinModule` route, or an alias, is a fault).
export function fautesDeProcessus(usage: UsageDesProcessus): string[] {
  const fautes: string[] = [];
  if (usage.appels.length !== 1) fautes.push(`${usage.appels.length} appel(s) de processus au lieu d'un`);
  if (usage.appels.some((a) => a !== "execFileSync")) fautes.push("un appel autre que execFileSync");
  if (usage.importes.some((n) => n !== "execFileSync")) fautes.push("un import autre que execFileSync");
  if (usage.shell) fautes.push("un shell");
  if (usage.mentions !== 1 || usage.importes.length !== 1) fautes.push(`${usage.mentions} mention(s) du module child_process au lieu d'un seul import nommé`);
  if (usage.appelsMembres.length > 0) fautes.push("un appel par membre");
  if (usage.identifiantsExecFileSync !== 2) fautes.push(`${usage.identifiantsExecFileSync} occurrence(s) de execFileSync au lieu de deux`);
  return fautes;
}

function collecter(dossier: string, relatif = ""): Source[] {
  const sources: Source[] = [];
  for (const nom of readdirSync(dossier)) {
    const complet = `${dossier}/${nom}`;
    const rel = relatif === "" ? nom : `${relatif}/${nom}`;
    if (statSync(complet).isDirectory()) {
      sources.push(...collecter(complet, rel));
    } else if (/\.(?:ts|js|mjs)$/.test(nom)) {
      sources.push({ chemin: rel, contenu: readFileSync(complet, "utf8") });
    }
  }
  return sources;
}

const sourcesReelles = collecter(fileURLToPath(new URL("../src", import.meta.url)));

test("the detector names a module that reads the environment, and spares the configuration module", () => {
  const trouves = modulesLisantEnvironnement([
    { chemin: "config/index.ts", contenu: "export const e = process.env;" },
    { chemin: "a.ts", contenu: "const x = process.env.HOME;" },
    { chemin: "b.ts", contenu: 'const y = process["env"];' },
    { chemin: "c.ts", contenu: 'import { env } from "node:process";' },
    { chemin: "d.ts", contenu: "const z = process.argv;" },
  ]);
  assert.deepEqual(trouves, ["a.ts", "b.ts", "c.ts"]);
});

test("only the configuration module of the server reads the environment", () => {
  assert.ok(sourcesReelles.some((s) => s.chemin === "config/index.ts"));
  assert.deepEqual(modulesLisantEnvironnement(sourcesReelles), []);
});

test("the detector names a module that calls outside", () => {
  const trouves = modulesAppelantDehors([
    { chemin: "a.ts", contenu: 'const r = await fetch("x");' },
    { chemin: "b.ts", contenu: 'import http from "node:http";' },
    { chemin: "c.ts", contenu: 'const u = "https://example.invalid";' },
    { chemin: "d.ts", contenu: 'import pg from "pg";' },
  ]);
  assert.deepEqual(trouves, ["a.ts", "b.ts", "c.ts"]);
});

// Task 9.4, R-20261124-44 (Q2). Before: the detector named any module that imports `node:child_process`, the configuration module included. After: the
// configuration module alone is spared that pattern (it runs the producer of the judged names, design L14) and stays subject to the network,
// worker_threads and cluster patterns; any other module that imports `node:child_process` is still named.
test("the detector spares the configuration module for node:child_process only, and names any other module that imports it", () => {
  const trouves = modulesAppelantDehors([
    { chemin: "config/index.ts", contenu: 'import { execFileSync } from "node:child_process";' },
    { chemin: "routes/a.ts", contenu: 'import { execFileSync } from "node:child_process";' },
    { chemin: "routes/b.ts", contenu: 'const c = require("child_process");' },
    { chemin: "routes/c.ts", contenu: 'const c = await import("node:child_process");' },
  ]);
  assert.deepEqual(trouves, ["routes/a.ts", "routes/b.ts", "routes/c.ts"]);
  for (const contenu of [
    'import http from "node:http";',
    'const r = await fetch("x");',
    'import { Worker } from "node:worker_threads";',
    'import cluster from "node:cluster";',
    'const u = "https://example.invalid";',
  ]) {
    assert.deepEqual(modulesAppelantDehors([{ chemin: "config/index.ts", contenu }]), ["config/index.ts"], contenu);
  }
});

test("no module of the server makes an outgoing call (only the database driver reaches the network, locally)", () => {
  assert.deepEqual(modulesAppelantDehors(sourcesReelles), []);
});

test("the detector of the processes of the configuration module: one execFileSync, no shell; any other command or a second call is a fault", () => {
  const bon = 'import { execFileSync } from "node:child_process";\nexecFileSync(f, a, { shell: false });';
  assert.deepEqual(fautesDeProcessus(usageDesProcessus(bon)), []);
  assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\nexecFileSync(g, b);`)).length > 0, "a second call");
  assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\nexec("ls");`)).length > 0, "exec");
  assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\nspawnSync("ls");`)).length > 0, "spawnSync");
  assert.ok(fautesDeProcessus(usageDesProcessus('import { execFileSync } from "node:child_process";\nexecFileSync(f, a, { shell: true });')).length > 0, "shell: true");
  assert.ok(fautesDeProcessus(usageDesProcessus('import { execFileSync } from "node:child_process";\nexecFileSync(f, a, { shell: "/bin/sh" });')).length > 0, "a shell named");
  assert.ok(fautesDeProcessus(usageDesProcessus('import { execFile } from "node:child_process";\nexecFile(f, a);')).length > 0, "execFile asynchronous is not the rule");
  assert.ok(fautesDeProcessus(usageDesProcessus("const x = 1;")).length > 0, "no call at all");
  assert.deepEqual(fautesDeProcessus(usageDesProcessus(`// exec("ls")\n${bon}`)), [], "a comment is not a call");
  assert.deepEqual(fautesDeProcessus(usageDesProcessus(`${bon}\nconst v = /^(\\d+)$/.exec(s);`)), [], "a regular expression's exec is not a process");
  assert.deepEqual(fautesDeProcessus(usageDesProcessus(`${bon}\nconst m = MOTIF_SEUIL.exec(s);`)), [], "the exec of a constant in capitals is a RegExp's");
});

// D1 of review 12.1 (R-20261124-44 Q2: any other command or a second call is red): the five routes that a detector of bare calls and braced imports
// let through, and the alias, each added to an otherwise good module, are a fault.
test("the detector of the processes names a namespace import, a default import, require, a dynamic import, getBuiltinModule and an alias", () => {
  const bon = 'import { execFileSync } from "node:child_process";\nexecFileSync(f, a, { shell: false });';
  const mutations: Array<[string, string]> = [
    ["namespace import and a member call", 'import * as cp from "node:child_process";\ncp.execSync("ls");'],
    ["default import and a member call", 'import cp from "node:child_process";\ncp.exec("ls");'],
    ["require and a member call", 'require("child_process").exec("ls");'],
    ["dynamic import and a member call", '(await import("node:child_process")).spawn("ls");'],
    ["getBuiltinModule and a member call", 'process.getBuiltinModule("node:child_process").execSync("ls");'],
    ["a member call alone (the module imported elsewhere)", "cp.execSync(\"ls\");"],
    ["an alias of execFileSync", "const run = execFileSync;\nrun(g, b);"],
  ];
  for (const [nom, ajout] of mutations) {
    assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\n${ajout}`)).length > 0, nom);
  }
  // Each route is a fault by itself, whatever the call that goes with it.
  assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\nimport * as cp from "node:child_process";`)).length > 0, "a second mention of the module");
  assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\nconst m = process.getBuiltinModule("node:child_process");`)).length > 0, "getBuiltinModule alone");
  assert.ok(fautesDeProcessus(usageDesProcessus(`${bon}\nconst run = execFileSync;`)).length > 0, "an alias alone");
});

test("the configuration module starts one process, by execFileSync, with no shell, and names the producer of design L14 once", () => {
  const config = sourcesReelles.find((s) => s.chemin === "config/index.ts");
  assert.ok(config !== undefined);
  assert.deepEqual(fautesDeProcessus(usageDesProcessus(config.contenu)), []);
  const code = config.contenu.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/^\s*\/\/.*$/gm, "");
  assert.equal(code.split("judged_names_feed.py").length - 1, 1, "the path of the producer is written once");
  assert.match(code, /const PRODUCTEUR_DES_NOMS = join\(RACINE_DU_DEPOT, "tools", "judged_names_feed\.py"\);/);
  assert.match(code, /execFileSync\(lancement\.fichier, \[\.\.\.lancement\.arguments\]/, "the file and the arguments of the call are those of the launch");
  assert.match(code, /arguments: \["-I", "-X", "utf8", PRODUCTEUR_DES_NOMS, liste\]/, "the producer is an argument of the interpreter, never another command");
});

// Task 16.4 (design L14, "Tests of the launch"): the two runs (the version probe and the producer) go through the one call above; the file of a run is
// the checked real path of MOTHRA_PYTHON, the environment an object built in the module, never the process's; the home folder of the lab roots comes
// from the account database (`os.userInfo()`), never from HOME; no string literal names an interpreter in the server's sources.
test("the two runs of the configuration module: the file is the checked real path, the environment is built in the module, the home folder comes from userInfo", () => {
  const config = sourcesReelles.find((s) => s.chemin === "config/index.ts");
  assert.ok(config !== undefined);
  const code = config.contenu.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/^\s*\/\/.*$/gm, "");
  assert.equal([...code.matchAll(/fichier: interprete,/g)].length, 2, "the probe and the producer are run by the same real path");
  assert.equal([...code.matchAll(/environnement: session \? \{ CLAUDECODE: "1" \} : \{\}/g)].length, 2, "an environment built here, in both runs");
  assert.match(code, /arguments: \["-I", "-c", PROGRAMME_DE_SONDE\]/, "the probe is a constant program");
  // D2 of review 12.1: the text of that constant program, word for word, and exactly two launches (the probe, the producer) through the one call.
  assert.match(code, /const PROGRAMME_DE_SONDE = "import sys; print\('%d\.%d' % sys\.version_info\[:2\]\)";/, "the probe's program is fixed");
  assert.equal([...code.matchAll(/\blancer\s*\(/g)].length, 2, "exactly two launches: the version probe and the producer");
  assert.equal([...code.matchAll(/\bexecFileSync\s*\(/g)].length, 1, "one call site for both launches");
  // D3 of review 12.1: the real launcher ignores the standard input and discards the standard error, and never starts a shell.
  assert.match(code, /stdio: \["ignore", "pipe", "ignore"\]/, "standard input ignored, standard error discarded");
  assert.match(code, /shell: false,/, "no shell in the real launcher");
  assert.ok(!/\.\.\.\s*lireEnvironnement\(\)|\.\.\.\s*process\b|env:\s*process\b/.test(code), "the environment of a child never is the process's");
  assert.match(code, /userInfo\(\)\.homedir/);
  assert.ok(!/\bhomedir\s*\(\)/.test(code), "the home folder never comes from os.homedir(), which follows HOME");
  for (const s of sourcesReelles) {
    const sans = s.contenu.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/^\s*\/\/.*$/gm, "");
    assert.ok(!/["'`](?:\/usr\/bin\/|\/usr\/local\/bin\/|\/opt\/)?python3?(?:\.\d+)?["'`]/.test(sans), `${s.chemin} : a string literal names an interpreter`);
  }
});
