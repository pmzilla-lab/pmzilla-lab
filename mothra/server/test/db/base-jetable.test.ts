// The helper refuses before any connection: every refused environment leaves the client factory untouched. Needs no database, but it
// imports the helper, so the runner of group 3 counts it with the database tests (the pure rule is tested in ../garde-base-jetable.test.ts).
import assert from "node:assert/strict";
import { existsSync, mkdtempSync, rmSync, writeFileSync, chmodSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import type { Environnement } from "../../src/config/index.ts";
import { RefusBaseJetable, creerBaseJetable } from "./base-jetable.ts";

const MOT_DE_PASSE_SENTINELLE = "mot-de-passe-sentinelle";   // fictive value held in a constant: the secret scanner refuses a literal assigned to a lab variable
const base: Environnement = { DBTEST_PORT: "55432", PMZILLA_LAB_DB_PORT: "55432", PMZILLA_LAB_DB_PASSWORD: MOT_DE_PASSE_SENTINELLE };

test("a refused environment opens no connection at all", async () => {
  const cas: Environnement[] = [
    { ...base, DBTEST_PORT: "5432", PMZILLA_LAB_DB_PORT: "5432" },
    { ...base, PMZILLA_LAB_DB_PORT: "6000" },
    { ...base, DBTEST_PORT: "05432" },
    { ...base, MOTHRA_DB_HOST: "db.example.invalid" },
    { ...base, PMZILLA_LAB_DB_PASSWORD: "" },
  ];
  for (const env of cas) {
    let appels = 0;
    const creerClient = () => {
      appels += 1;
      throw new Error("no client should be created");
    };
    await assert.rejects(creerBaseJetable(env, creerClient), (erreur: unknown) => erreur instanceof RefusBaseJetable);
    assert.equal(appels, 0);
  }
});

// Change test-strategy-test-database-mark-helpers (Q-M2 a): the helper reads the mark of the server's database "pmzilla" (one read-only catalog
// query) BEFORE it creates its own database, and marks only the database it created. A recording client double, no connection, no real step:
// the step interpreter "uv" is a fake script of a temporary folder (it records its calls and fails), the only one the helper can find.
const MESSAGE_PILOTE = "message-du-pilote-a-ne-jamais-repeter";
const MESSAGE_REFUS = "base jetable refusée : marque de la base du serveur";

interface Instruction {
  base: string;
  texte: string;
}

function doublure(reponseMarque: "aucune" | "une" | "panne") {
  const instructions: Instruction[] = [];
  let ouvertures = 0;
  const creerClient = (parametres: { database?: string }) => {
    ouvertures += 1;
    const base = parametres.database ?? "";
    return {
      connect: async () => undefined,
      end: async () => undefined,
      query: async (texte: string) => {
        instructions.push({ base, texte: String(texte) });
        if (/pg_db_role_setting/.test(String(texte))) {
          if (reponseMarque === "panne") {
            throw new Error(MESSAGE_PILOTE);
          }
          return { rows: reponseMarque === "une" ? [{ "?column?": 1 }] : [], rowCount: reponseMarque === "une" ? 1 : 0 };
        }
        return { rows: [], rowCount: 0 };
      },
    };
  };
  return { instructions, creerClient: creerClient as never, ouvertures: () => ouvertures };
}

function fauxUv(): { env: Environnement; appels: () => boolean; nettoyer: () => void } {
  const dossier = mkdtempSync(join(tmpdir(), "faux-uv-"));
  const trace = join(dossier, "appel");
  writeFileSync(join(dossier, "uv"), `#!/bin/sh\necho appel > "${trace}"\nexit 1\n`);
  chmodSync(join(dossier, "uv"), 0o755);
  return { env: { ...base, PATH: dossier }, appels: () => existsSync(trace), nettoyer: () => rmSync(dossier, { recursive: true, force: true }) };
}

const sansMarque = (i: Instruction) => !/pmzilla_lab\.base_jetable/.test(i.texte);

test("a server at the right port without the mark is refused by the helper: nothing created, nothing marked, no step", async () => {
  const faux = fauxUv();
  try {
    const d = doublure("aucune");
    await assert.rejects(creerBaseJetable(faux.env, d.creerClient), (erreur: unknown) => erreur instanceof RefusBaseJetable && erreur.message === MESSAGE_REFUS);
    assert.ok(d.instructions.some((i) => /pg_db_role_setting/.test(i.texte)), "the mark of the server was read");
    assert.equal(d.instructions.filter((i) => /CREATE DATABASE/i.test(i.texte)).length, 0);
    assert.equal(d.instructions.filter((i) => /ALTER/i.test(i.texte)).length, 0);
    assert.equal(faux.appels(), false, "no step process spawned");
  } finally {
    faux.nettoyer();
  }
});

test("a failed read of the server mark refuses the same way and does not echo the driver's message", async () => {
  const faux = fauxUv();
  try {
    const d = doublure("panne");
    await assert.rejects(creerBaseJetable(faux.env, d.creerClient), (erreur: unknown) => {
      assert.ok(erreur instanceof RefusBaseJetable);
      assert.equal(erreur.message, MESSAGE_REFUS);
      assert.ok(!String(erreur.stack ?? "").includes(MESSAGE_PILOTE));
      return true;
    });
    assert.equal(d.instructions.filter((i) => /CREATE DATABASE/i.test(i.texte)).length, 0);
    assert.equal(d.instructions.filter((i) => /ALTER/i.test(i.texte)).length, 0);
    assert.equal(faux.appels(), false, "no step process spawned");
  } finally {
    faux.nettoyer();
  }
});

test("the helper reads the server mark in a read-only transaction before it creates, then marks only the database it created", async () => {
  const faux = fauxUv();
  try {
    const d = doublure("une");
    await assert.rejects(creerBaseJetable(faux.env, d.creerClient));   // the fake step fails after the posing: only the order of the statements is judged
    const textes = d.instructions.map((i) => i.texte);
    const debutLecture = textes.findIndex((t) => /^\s*BEGIN READ ONLY/i.test(t));
    const requete = textes.findIndex((t) => /pg_db_role_setting/.test(t));
    const fin = textes.findIndex((t) => /^\s*COMMIT/i.test(t));
    const creation = textes.findIndex((t) => /CREATE DATABASE/i.test(t));
    const marque = textes.findIndex((t) => /^\s*ALTER DATABASE.*pmzilla_lab\.base_jetable/i.test(t));
    assert.ok(debutLecture >= 0 && requete === debutLecture + 1 && fin === requete + 1, "BEGIN READ ONLY, the catalog query alone, COMMIT");
    assert.equal(d.instructions[requete]?.base, "pmzilla", "the read is made in the server's database pmzilla");
    assert.ok(creation > fin, "CREATE DATABASE comes after the read");
    assert.ok(marque > creation, "the mark is posed after the creation");
    const nomCree = /CREATE DATABASE "(pmzilla_test_[0-9a-f]+)"/i.exec(textes[creation] ?? "")?.[1];
    assert.ok(nomCree !== undefined, "a pmzilla_test_<hex> name");
    assert.ok((textes[marque] ?? "").includes(`"${nomCree}"`), "the mark goes on that same database");
    assert.equal(d.instructions.filter((i) => !sansMarque(i) && /ALTER DATABASE\s+"?pmzilla"?(?![\w])/i.test(i.texte)).length, 0, "never pmzilla");
  } finally {
    faux.nettoyer();
  }
});
