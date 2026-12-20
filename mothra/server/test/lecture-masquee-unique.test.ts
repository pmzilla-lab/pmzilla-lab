// Change mothra-single-masked-read-guard (R-201, tasks 2.1 and 2.2): a static check of the single masked read (ADR 0006 guard 2, ADR 0008).
// It reads the sources of the server and of the contract as text, comments removed, no database. The red cases run on a tree built in a
// throwaway folder; the green case runs on the real tree with the closed list of exceptions held by the check itself. The messages are those
// of design G6, with the paths relative to `mothra/`; the throwaway trees are built under `mothra/` like the real one.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { LISTE_FERMEE, controlerLectureMasquee } from "./controle-lecture-masquee.ts";

const RACINE_REELLE = fileURLToPath(new URL("../../../", import.meta.url));
const SERVEUR = "mothra/server/src/";
const CONTRAT = "mothra/contract/src/";
const BASE = `${SERVEUR}db/base.ts`;
const STOCKAGE = `${SERVEUR}db/stockage.ts`;
// The same paths, relative to `mothra/`, as the messages print them.
const S = "server/src/";
const C = "contract/src/";

const SOURCE_BASE = [
  'import pg from "pg";',
  'export const REQUETE_MARQUEUR = "SELECT to_regprocedure(\'flow.synthetic_dataset_marker()\') IS NOT NULL AS present";',
  "export async function marqueurPostgres(config) {",
  "  const client = new pg.Client(config);",
  "  const resultat = await client.query(REQUETE_MARQUEUR);",
  "  return resultat;",
  "}",
  "export function creerAccesPostgres(config) {",
  "  const pool = new pg.Pool(config);",
  "  return { async lireVue(vue) { return pool.query(vue); } };",
  "}",
  "",
].join("\n");

// A tree that respects every rule: the cases below start from it and add one fault.
function arbreSain(): Record<string, string> {
  return {
    [BASE]: SOURCE_BASE,
    [STOCKAGE]: 'import pg from "pg";\nexport function creerAccesStockage(config) {\n  return new pg.Pool(config);\n}\n',
    [`${SERVEUR}db/acces.ts`]: "export interface AccesVues {\n  lireVue(vue: unknown): Promise<unknown[]>;\n}\n",
    [`${SERVEUR}service.ts`]: "export async function lireVueMasquee(acces) {\n  return acces.lireVue(1);\n}\n",
    [`${SERVEUR}demarrage.ts`]: 'import { creerAccesPostgres } from "./db/base.ts";\nimport { creerAccesStockage } from "./db/stockage.ts";\n',
    [`${SERVEUR}routes/lecteur.ts`]: 'import { lireVueMasquee } from "../service.ts";\nexport const lecteur = lireVueMasquee;\n',
    [`${CONTRAT}index.ts`]: "export const noms = [];\n",
  };
}

// Writes the tree in a throwaway folder (made here, removed at the end), adds `ajouts` (a value replaces the file), removes `retraits`, and
// runs the check.
function controlerArbre(ajouts: Record<string, string> = {}, retraits: string[] = []): string[] {
  const racine = mkdtempSync(join(tmpdir(), "lecture-masquee-"));
  try {
    const fichiers = { ...arbreSain(), ...ajouts };
    for (const retrait of retraits) {
      delete fichiers[retrait];
    }
    for (const [relatif, texte] of Object.entries(fichiers)) {
      const chemin = join(racine, relatif);
      mkdirSync(dirname(chemin), { recursive: true });
      writeFileSync(chemin, texte);
    }
    return controlerLectureMasquee(racine);
  } finally {
    rmSync(racine, { recursive: true, force: true });
  }
}

// The module of the views with `expression` (raw TypeScript text) as the value of REQUETE_MARQUEUR.
function baseAvecMarqueur(expression: string): Record<string, string> {
  return { [BASE]: SOURCE_BASE.replace(/export const REQUETE_MARQUEUR = .*\n/, () => `export const REQUETE_MARQUEUR = ${expression};\n`) };
}

test("the closed list of exceptions is exactly its entries (G3)", () => {
  assert.deepEqual(LISTE_FERMEE, [
    { garanties: ["a"], fichier: "server/src/db/base.ts", permis: "the driver import, used by creerAccesPostgres and marqueurPostgres" },
    { garanties: ["a"], fichier: "server/src/db/stockage.ts", permis: "the driver import of the storage access" },
    { garanties: ["b"], fichier: "server/src/service.ts", permis: "the calls to lireVue inside lireVueMasquee" },
    { garanties: ["b"], fichier: "server/src/db/acces.ts", permis: "the declaration of lireVue in AccesVues" },
    { garanties: ["b"], fichier: "server/src/db/base.ts", permis: "the implementation of lireVue in creerAccesPostgres" },
    { garanties: ["c", "d"], fichier: "server/src/demarrage.ts", permis: "the import of db/base.ts, and of both access modules" },
    { garanties: ["catalogue"], fichier: "server/src/db/base.ts", permis: "REQUETE_MARQUEUR, queried by marqueurPostgres" },
    {
      garanties: ["marqueur"],
      fichier: "server/src/db/base.ts",
      permis: "the exact identifier named in REQUETE_MARQUEUR (R-20261117-24, question B)",
      identifiant: "flow.synthetic_dataset_marker",
    },
  ]);
});

test("an entry of the closed list with no file is red: exception inconnue", () => {
  for (const fichier of [BASE, STOCKAGE, `${SERVEUR}db/acces.ts`, `${SERVEUR}service.ts`, `${SERVEUR}demarrage.ts`]) {
    assert.deepEqual(controlerArbre({}, [fichier]), [`exception inconnue : ${fichier.replace("mothra/", "")}`], fichier);
  }
});

test("a tree that respects every rule gives no finding", () => {
  assert.deepEqual(controlerArbre(), []);
});

test("(a) every import form of the driver outside the two access modules is red, with file, line and package", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/a1.ts`]: 'import pg from "pg";\n',
    [`${SERVEUR}routes/a2.ts`]: '\n\nimport "pg-pool";\n',
    [`${SERVEUR}routes/a3.ts`]: 'export const x = 1;\nconst chargeur = await import("postgres");\n',
    [`${SERVEUR}routes/a4.ts`]: 'const pg = require("pg");\n',
    [`${SERVEUR}routes/a5.ts`]:
      'import { createRequire } from "node:module";\nconst r = createRequire(import.meta.url);\nconst pilote = r("pg-cursor");\n',
    [`${SERVEUR}routes/a6.ts`]: 'export * from "pg";\n',
    [`${CONTRAT}a7.ts`]: 'import type { Pool } from "pg";\n',
    [`${SERVEUR}routes/a8.ts`]: "const x = await import(`pg`);\n",
    [`${SERVEUR}routes/a9.ts`]: 'import { Pool } from "pg/lib/pool";\n',
  });
  const attendus = [
    `pilote de base hors des modules d'accès : ${S}routes/a1.ts:1 (pg)`,
    `pilote de base hors des modules d'accès : ${S}routes/a2.ts:3 (pg-pool)`,
    `pilote de base hors des modules d'accès : ${S}routes/a3.ts:2 (postgres)`,
    `pilote de base hors des modules d'accès : ${S}routes/a4.ts:1 (pg)`,
    `pilote de base hors des modules d'accès : ${S}routes/a5.ts:3 (pg-cursor)`,
    `pilote de base hors des modules d'accès : ${S}routes/a6.ts:1 (pg)`,
    `pilote de base hors des modules d'accès : ${C}a7.ts:1 (pg)`,
    `pilote de base hors des modules d'accès : ${S}routes/a8.ts:1 (pg)`,
    `pilote de base hors des modules d'accès : ${S}routes/a9.ts:1 (pg/lib/pool)`,
  ];
  assert.deepEqual([...constats].sort(), [...attendus].sort());
});

test("(a) a driver name in a comment or in a plain string is not an import", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/neutre.ts`]: '// import pg from "pg";\n/* require("pg") */\nexport const nom = "pg";\nexport const autre = "postgres";\n',
  });
  assert.deepEqual(constats, []);
});

test("(b) a call of lireVue outside the service is red, in every form, with file and line", () => {
  const constats = controlerArbre({
    [`${SERVEUR}fiches/lecteur.ts`]: "export async function lire(acces, vue) {\n  return acces.lireVue(vue);\n}\n",
    [`${SERVEUR}fiches/detruit.ts`]: "export function lire(acces) {\n\n  const { lireVue } = acces;\n  return lireVue;\n}\n",
    [`${CONTRAT}lecteur.ts`]: "export const f = (acces) => acces.lireVue;\n",
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `lecture de vue hors du service : ${S}fiches/lecteur.ts:2`,
      `lecture de vue hors du service : ${S}fiches/detruit.ts:3`,
      `lecture de vue hors du service : ${C}lecteur.ts:1`,
    ].sort(),
  );
});

test("(b) lireVueMasquee, a comment naming lireVue, and the service itself are not findings", () => {
  const constats = controlerArbre({
    [`${SERVEUR}fiches/ok.ts`]: "// acces.lireVue is called by the service only\nimport { lireVueMasquee } from \"../service.ts\";\nexport const a = lireVueMasquee;\n",
  });
  assert.deepEqual(constats, []);
});

test("(c) the module of the views imported outside the start-up is red, in every form, with file and line", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/c1.ts`]: 'import { creerAccesPostgres } from "../db/base.ts";\n',
    [`${SERVEUR}routes/c2.ts`]: '\nconst m = await import("../db/base.ts");\n',
    [`${SERVEUR}routes/c3.ts`]: 'export { creerAccesPostgres } from "../db/base";\n',
    [`${SERVEUR}fiches/c4.ts`]: 'const m = require("../db/base.js");\n',
    [`${SERVEUR}db/c5.ts`]: 'import { DELAI_REQUETE_MS } from "./base.ts";\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `module des vues importé hors du démarrage : ${S}routes/c1.ts:1`,
      `module des vues importé hors du démarrage : ${S}routes/c2.ts:2`,
      `module des vues importé hors du démarrage : ${S}routes/c3.ts:1`,
      `module des vues importé hors du démarrage : ${S}fiches/c4.ts:1`,
      `module des vues importé hors du démarrage : ${S}db/c5.ts:1`,
    ].sort(),
  );
});

test("(c) an unrelated module whose name ends in base is not the module of the views", () => {
  const constats = controlerArbre({
    [`${SERVEUR}fiches/base.ts`]: "export const x = 1;\n",
    [`${SERVEUR}fiches/utilise.ts`]: 'import { x } from "./base.ts";\nexport const y = x;\n',
  });
  assert.deepEqual(constats, []);
});

test("(d) a module outside the start-up that imports both access modules is red, and so is a module with two pools", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/d1.ts`]: 'import { creerAccesPostgres } from "../db/base.ts";\nimport { creerAccesStockage } from "../db/stockage.ts";\n',
    [`${SERVEUR}db/d2.ts`]: "export function deux(c) {\n  const a = new Pool(c);\n  const b = new pg.Pool(c);\n  return [a, b];\n}\n",
  });
  assert.ok(constats.includes(`deux pools dans un module : ${S}routes/d1.ts`), constats.join("\n"));
  assert.ok(constats.includes(`deux pools dans un module : ${S}db/d2.ts`), constats.join("\n"));
  assert.ok(constats.includes(`module des vues importé hors du démarrage : ${S}routes/d1.ts:1`), "the import of the views module is also a finding of (c)");
  assert.equal(constats.length, 3, constats.join("\n"));
});

test("every source extension is scanned: .js, .mjs, .cjs, .mts and .cts are checked like .ts", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/e1.js`]: 'import pg from "pg";\n',
    [`${SERVEUR}routes/e2.mjs`]: 'import { creerAccesPostgres } from "../db/base.ts";\n',
    [`${SERVEUR}routes/e3.cjs`]: 'const pg = require("pg");\n',
    [`${SERVEUR}routes/e4.mts`]: "export const f = (acces) => acces.lireVue;\n",
    [`${CONTRAT}e5.cts`]: 'const m = require("postgres");\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `pilote de base hors des modules d'accès : ${S}routes/e1.js:1 (pg)`,
      `module des vues importé hors du démarrage : ${S}routes/e2.mjs:1`,
      `pilote de base hors des modules d'accès : ${S}routes/e3.cjs:1 (pg)`,
      `lecture de vue hors du service : ${S}routes/e4.mts:1`,
      `pilote de base hors des modules d'accès : ${C}e5.cts:1 (postgres)`,
    ].sort(),
  );
});

test("(c) and (d) the package specifier @mothra/server/... reaches the module of the views like the relative one", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/f1.ts`]: 'import { creerAccesPostgres } from "@mothra/server/src/db/base.ts";\n',
    [`${CONTRAT}f2.ts`]: 'const m = await import("@mothra/server/src/db/base");\n',
    [`${SERVEUR}routes/f3.ts`]: 'import { a } from "@mothra/server/src/db/base.ts";\nimport { b } from "@mothra/server/src/db/stockage.ts";\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `module des vues importé hors du démarrage : ${S}routes/f1.ts:1`,
      `module des vues importé hors du démarrage : ${C}f2.ts:1`,
      `module des vues importé hors du démarrage : ${S}routes/f3.ts:1`,
      `deux pools dans un module : ${S}routes/f3.ts`,
    ].sort(),
  );
});

test("(c) a query, a fragment or a percent-encoding in a specifier does not hide the module of the views", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/g1.ts`]: 'import { a } from "../db/base.ts?x";\n',
    [`${SERVEUR}routes/g2.ts`]: 'import { a } from "../db/base.ts#y";\n',
    [`${SERVEUR}routes/g3.ts`]: 'import { a } from "../db/b%61se.ts";\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `module des vues importé hors du démarrage : ${S}routes/g1.ts:1`,
      `module des vues importé hors du démarrage : ${S}routes/g2.ts:1`,
      `module des vues importé hors du démarrage : ${S}routes/g3.ts:1`,
    ].sort(),
  );
});

test("(c) the start-up re-exporting the module of the views is red: the import is allowed, the re-export is not", () => {
  const constats = controlerArbre({
    [`${SERVEUR}demarrage.ts`]: 'export { creerAccesPostgres } from "./db/base.ts";\nimport { creerAccesStockage } from "./db/stockage.ts";\n',
  });
  assert.deepEqual(constats, [`module des vues importé hors du démarrage : ${S}demarrage.ts:1`]);
  const etoile = controlerArbre({ [`${SERVEUR}demarrage.ts`]: 'import { a } from "./db/base.ts";\nexport * from "./db/base.ts";\n' });
  assert.deepEqual(etoile, [`module des vues importé hors du démarrage : ${S}demarrage.ts:2`]);
});

test("a catalogue lookup outside the marker is red, with file and line; a second client is an unknown exception", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/catalogue.ts`]: 'export const q = "SELECT to_regclass(\'x\')";\n',
    [`${CONTRAT}catalogue.ts`]: '\nexport const q = "SELECT 1 FROM information_schema.tables";\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [`recherche de catalogue hors du marqueur : ${S}routes/catalogue.ts:1`, `recherche de catalogue hors du marqueur : ${C}catalogue.ts:2`].sort(),
  );
  assert.deepEqual(
    controlerArbre({ [STOCKAGE]: 'import pg from "pg";\nexport function a(c) {\n  const p = new pg.Pool(c);\n  const k = new pg.Client(c);\n  return [p, k];\n}\n' }),
    [`exception inconnue : ${S}db/stockage.ts`],
  );
});

test("a second catalogue lookup inside the module of the views is red, with its line; so is a second client", () => {
  const second = SOURCE_BASE.replace(
    "  return resultat;\n}",
    '  await client.query("SELECT to_regclass(\'public.autre\')");\n  return resultat;\n}',
  );
  assert.deepEqual(
    [...controlerArbre({ [BASE]: second })].sort(),
    [`recherche de catalogue hors du marqueur : ${S}db/base.ts:6`, `exception inconnue : ${S}db/base.ts`].sort(),
  );
  const deuxClients = SOURCE_BASE.replace("  return resultat;\n}", "  const encore = new pg.Client(config);\n  return resultat && encore;\n}");
  assert.deepEqual(controlerArbre({ [BASE]: deuxClients }), [`exception inconnue : ${S}db/base.ts`]);
});

test("marqueurPostgres queries REQUETE_MARQUEUR and nothing else: another query, a second query or a missing one is red", () => {
  for (const [remplacement, nom] of [
    ['  const resultat = await client.query("SELECT * FROM flow.v_x");', "another query naming a view"],
    ['  const resultat = await client.query("SELECT 1");', "another plain query"],
    ["  const resultat = await client.query(autre);", "another variable"],
    ["  const resultat = await client.query(REQUETE_MARQUEUR);\n  await client.query(REQUETE_MARQUEUR);", "a second query"],
    ["  const resultat = 1;", "no query"],
  ] as const) {
    const source = SOURCE_BASE.replace("  const resultat = await client.query(REQUETE_MARQUEUR);", () => remplacement);
    const constats = controlerArbre({ [BASE]: source });
    assert.ok(constats.includes(`exception inconnue : ${S}db/base.ts`), `${nom}: ${constats.join("\n")}`);
  }
});

test("marqueurPostgres missing from the module of the views is red", () => {
  const source = SOURCE_BASE.replace("export async function marqueurPostgres", "export async function autreFonction");
  assert.deepEqual(controlerArbre({ [BASE]: source }), [`exception inconnue : ${S}db/base.ts`]);
});

test("the marker lookup is the only catalogue lookup expected and names no view: v_, flow. or quality. makes it red", () => {
  const cas: Array<[string, string[]]> = [
    ["SELECT 1 FROM v_team_weekly_resolved", ["v_"]],
    ["SELECT to_regclass('flow.teams') IS NOT NULL AS present", ["flow."]],
    ["SELECT to_regclass('quality.stories') IS NOT NULL AS present", ["quality."]],
    ["SELECT to_regprocedure('flow.synthetic_dataset_marker()') IS NOT NULL AS present FROM flow.v_autre", ["v_", "flow."]],
    ["SELECT to_regprocedure('flow.autre_fonction()') IS NOT NULL AS present", ["flow."]],
    ["SELECT to_regprocedure('flow.synthetic_dataset_marker_bis()') IS NOT NULL AS present", ["flow."]],
    ["SELECT to_regprocedure('flow.synthetic_dataset_marker()') IS NOT NULL AS present, to_regclass('flow.autre') AS x", ["flow."]],
    ["SELECT to_regprocedure('flow.synthetic_dataset_marker.x()') IS NOT NULL AS present", ["flow."]],
  ];
  for (const [texte, motifs] of cas) {
    const attendus = motifs.map((motif) => `requête du marqueur qui nomme une vue : ${motif}`).sort();
    assert.deepEqual([...controlerArbre(baseAvecMarqueur(JSON.stringify(texte)))].sort(), attendus, texte);
  }
});

test("the exact identifier flow.synthetic_dataset_marker is the one exception allowed in the marker lookup", () => {
  assert.deepEqual(
    controlerArbre(baseAvecMarqueur("\"SELECT to_regprocedure('flow.synthetic_dataset_marker()') IS NOT NULL AS present\"")),
    [],
  );
  assert.deepEqual(
    controlerArbre(baseAvecMarqueur("\"SELECT to_regprocedure('flow.synthetic_dataset_marker()') \" + \"IS NOT NULL AS present\"")),
    [],
  );
});

test("the marker text is judged once resolved: a concatenation, an escaped quote or a \\u escape does not hide a view", () => {
  const marqueur = "SELECT to_regprocedure('flow.synthetic_dataset_marker()') IS NOT NULL AS present";
  const cas: Array<[string, string[]]> = [
    [`"${marqueur}, " + "(SELECT count(*) FROM flow.v_x)"`, ["v_", "flow."]],
    [`"${marqueur}, \\" FROM flow.v_x"`, ["v_", "flow."]],
    [`"${marqueur}" + '; SELECT 1 FROM quality.stories'`, ["quality."]],
    [`"${marqueur}, \\u0066low.teams"`, ["flow."]],
    [`"${marqueur} FROM \\x66low.teams"`, ["flow."]],
  ];
  for (const [expression, motifs] of cas) {
    const attendus = motifs.map((motif) => `requête du marqueur qui nomme une vue : ${motif}`).sort();
    assert.deepEqual([...controlerArbre(baseAvecMarqueur(expression))].sort(), attendus, expression);
  }
});

test("a quoted or spaced schema in the marker text counts as flow.: \"flow\".\"x\" and flow . x", () => {
  const marqueur = "SELECT to_regprocedure('flow.synthetic_dataset_marker()') IS NOT NULL AS present";
  const cas = [`"${marqueur} FROM \\"flow\\".\\"teams\\""`, `"${marqueur} FROM flow . teams"`, `"${marqueur} FROM \\"quality\\" . \\"stories\\""`];
  const attendus = [
    ["requête du marqueur qui nomme une vue : flow."],
    ["requête du marqueur qui nomme une vue : flow."],
    ["requête du marqueur qui nomme une vue : quality."],
  ];
  cas.forEach((expression, i) => {
    assert.deepEqual(controlerArbre(baseAvecMarqueur(expression)), attendus[i], expression);
  });
});

test("a marker that is not a simple literal (variable, call, template with a substitution) is an unknown exception", () => {
  for (const expression of [
    "\"SELECT to_regprocedure('flow.synthetic_dataset_marker()')\" + suffixe",
    "PREFIXE + \"SELECT 1\"",
    "[\"SELECT 1\"].join(\"\")",
    "`SELECT to_regprocedure('flow.synthetic_dataset_marker()') ${schema}`",
  ]) {
    assert.deepEqual(controlerArbre(baseAvecMarqueur(expression)), [`exception inconnue : ${S}db/base.ts`], expression);
  }
});

test("the marker lookup missing from the module of the views is red", () => {
  const source = SOURCE_BASE.replace(/export const REQUETE_MARQUEUR = .*\n/, "");
  assert.deepEqual(controlerArbre({ [BASE]: source }), [`exception inconnue : ${S}db/base.ts`]);
});

test("B1: an escape in a specifier or in a catalogue text is decoded before the checks: \\x70g, \\u{70}g, an escaped base.ts, createRequire", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/h1.ts`]: 'import pg from "\\x70g";\n',
    [`${SERVEUR}routes/h2.ts`]: 'import pg from "\\u{70}g";\n',
    [`${SERVEUR}routes/h3.ts`]: 'import { a } from "../db/b\\x61se.ts";\n',
    [`${SERVEUR}routes/h4.ts`]: 'import { createRequire } from "node:module";\nconst r = createRequire(import.meta.url);\nconst pilote = r("\\x70g-cursor");\n',
    [`${SERVEUR}routes/h5.ts`]: 'import { a } from "../db/b\\u0061se.ts";\nimport { b } from "../db/stockage.ts";\n',
    [`${SERVEUR}routes/h6.ts`]: 'export const q = "SELECT to_\\x72egclass(\'x\')";\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `pilote de base hors des modules d'accès : ${S}routes/h1.ts:1 (pg)`,
      `pilote de base hors des modules d'accès : ${S}routes/h2.ts:1 (pg)`,
      `module des vues importé hors du démarrage : ${S}routes/h3.ts:1`,
      `pilote de base hors des modules d'accès : ${S}routes/h4.ts:3 (pg-cursor)`,
      `module des vues importé hors du démarrage : ${S}routes/h5.ts:1`,
      `deux pools dans un module : ${S}routes/h5.ts`,
      `recherche de catalogue hors du marqueur : ${S}routes/h6.ts:1`,
    ].sort(),
  );
});

test("B2: the catalogue lookup is found whatever the case: INFORMATION_SCHEMA, TO_REGCLASS, PG_CATALOG", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/i1.ts`]: 'export const q = "SELECT * FROM INFORMATION_SCHEMA.TABLES";\n',
    [`${SERVEUR}routes/i2.ts`]: "export const q = \"SELECT TO_REGCLASS('x')\";\n",
    [`${SERVEUR}routes/i3.ts`]: 'export const q = "SELECT * FROM PG_CATALOG.pg_views";\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `recherche de catalogue hors du marqueur : ${S}routes/i1.ts:1`,
      `recherche de catalogue hors du marqueur : ${S}routes/i2.ts:1`,
      // two matches on the line (PG_CATALOG, pg_views): one finding per match, as for the lower case
      `recherche de catalogue hors du marqueur : ${S}routes/i3.ts:1`,
      `recherche de catalogue hors du marqueur : ${S}routes/i3.ts:1`,
    ].sort(),
  );
});

test("B3: the literals under createRequire also count for (c) and (d)", () => {
  const constats = controlerArbre({
    [`${SERVEUR}routes/j1.ts`]:
      'import { createRequire } from "node:module";\nconst r = createRequire(import.meta.url);\nconst b = r("../db/base.ts");\n',
    [`${SERVEUR}routes/j2.ts`]:
      'import { createRequire } from "node:module";\nconst r = createRequire(import.meta.url);\nconst b = r("../db/base.ts");\nconst s = r("../db/stockage.ts");\n',
  });
  assert.deepEqual(
    [...constats].sort(),
    [
      `module des vues importé hors du démarrage : ${S}routes/j1.ts:3`,
      `module des vues importé hors du démarrage : ${S}routes/j2.ts:3`,
      `deux pools dans un module : ${S}routes/j2.ts`,
    ].sort(),
  );
});

test("B3: the start-up never exports a binding imported from the module of the views, in any form", () => {
  const demarrage = (reste: string): Record<string, string> => ({
    [`${SERVEUR}demarrage.ts`]: `import { creerAccesPostgres } from "./db/base.ts";\nimport { creerAccesStockage } from "./db/stockage.ts";\n${reste}`,
  });
  const attendu = [`module des vues importé hors du démarrage : ${S}demarrage.ts:3`];
  assert.deepEqual(controlerArbre(demarrage("export { creerAccesPostgres };\n")), attendu, "export { x }");
  assert.deepEqual(controlerArbre(demarrage("export { creerAccesPostgres as autre };\n")), attendu, "export { x as y }");
  assert.deepEqual(controlerArbre(demarrage("export const creer = creerAccesPostgres;\n")), attendu, "export const y = x");
  assert.deepEqual(controlerArbre(demarrage("export default creerAccesPostgres;\n")), attendu, "export default x");
  assert.deepEqual(
    controlerArbre({
      [`${SERVEUR}demarrage.ts`]: 'import * as b from "./db/base.ts";\nimport { creerAccesStockage } from "./db/stockage.ts";\nexport { b };\n',
    }),
    [`module des vues importé hors du démarrage : ${S}demarrage.ts:3`],
    "import * as b; export { b }",
  );
  assert.deepEqual(controlerArbre(demarrage("export { creerAccesStockage };\nexport const y = 1;\n")), [], "an export of another binding is not a finding");
});

test("the real tree of the server and of the contract is green with the closed list of exceptions", () => {
  assert.deepEqual(controlerLectureMasquee(RACINE_REELLE), []);
});
