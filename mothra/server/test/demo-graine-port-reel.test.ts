// Point D1 of the review of 15/12 (mothra-public-demo-local, slice 1): the seed of the local demo refuses a DBTEST_PORT equal to the port of the real database,
// as tests/run_e2e.sh does (lines 23-29: the port must be plain digits 1 to 65535, not 5432, not PMZILLA_LAB_DB_PORT, read from the environment with 5432 as default).
// Refusal before any connection: exit 2, the sentence « graine de démo : base jetable absente », no request sent. A test port is accepted (the run reaches the request).
// The real port is read from the environment, as run_e2e reads it; no real configuration is read, no value is written here.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const GRAINE = fileURLToPath(new URL("../../outils/graine.ts", import.meta.url));

function lancer(env: Record<string, string>): Promise<{ status: number | null; sortie: string }> {
  return new Promise((ok, ko) => {
    const enfant = spawn(process.execPath, [GRAINE], { env, stdio: ["ignore", "pipe", "pipe"] });
    let sortie = "";
    enfant.stdout.on("data", (d) => (sortie += String(d)));
    enfant.stderr.on("data", (d) => (sortie += String(d)));
    const minuteur = setTimeout(() => enfant.kill("SIGKILL"), 30000);
    enfant.on("error", ko);
    enfant.on("close", (status) => {
      clearTimeout(minuteur);
      ok({ status, sortie });
    });
  });
}

async function avecServeur(corps: (adresse: string, requetes: () => number) => Promise<void>): Promise<void> {
  let n = 0;
  const serveur = createServer((_q, r) => {
    n++;
    r.statusCode = 200;
    r.end("{}");
  });
  await new Promise<void>((ok) => serveur.listen(0, "127.0.0.1", ok));
  try {
    await corps("http://127.0.0.1:" + (serveur.address() as AddressInfo).port, () => n);
  } finally {
    serveur.close();
  }
}

test("a DBTEST_PORT equal to the real database port (PMZILLA_LAB_DB_PORT) is refused before any request: exit 2, base jetable absente", async () => {
  await avecServeur(async (adresse, requetes) => {
    const r = await lancer({ DBTEST_PORT: "5999", PMZILLA_LAB_DB_PORT: "5999", MOTHRA_E2E_URL: adresse });
    assert.equal(r.status, 2, r.sortie);
    assert.ok(r.sortie.includes("graine de démo : base jetable absente"), r.sortie);
    assert.equal(requetes(), 0, "no request is sent");
  });
});

test("a DBTEST_PORT of 5432 is refused before any request, with or without PMZILLA_LAB_DB_PORT (default real port)", async () => {
  await avecServeur(async (adresse, requetes) => {
    const envs: Record<string, string>[] = [{}, { PMZILLA_LAB_DB_PORT: "5999" }];
    for (const env of envs) {
      const r = await lancer({ ...env, DBTEST_PORT: "5432", MOTHRA_E2E_URL: adresse });
      assert.equal(r.status, 2, r.sortie);
      assert.ok(r.sortie.includes("graine de démo : base jetable absente"), r.sortie);
    }
    assert.equal(requetes(), 0, "no request is sent");
  });
});

test("an unreadable DBTEST_PORT (letters, leading zero, above 65535, signed) is refused before any request", async () => {
  await avecServeur(async (adresse, requetes) => {
    for (const port of ["abc", "05432", "70000", "-1", "55 432"]) {
      const r = await lancer({ DBTEST_PORT: port, MOTHRA_E2E_URL: adresse });
      assert.equal(r.status, 2, port + ": " + r.sortie);
      assert.ok(r.sortie.includes("graine de démo : base jetable absente"), port + ": " + r.sortie);
    }
    assert.equal(requetes(), 0, "no request is sent");
  });
});

test("a test port, different from the real database port, is accepted: the seed reaches the server", async () => {
  await avecServeur(async (adresse, requetes) => {
    const r = await lancer({ DBTEST_PORT: "55432", PMZILLA_LAB_DB_PORT: "5999", MOTHRA_E2E_URL: adresse });
    assert.ok(!r.sortie.includes("base jetable absente"), r.sortie);
    assert.ok(requetes() > 0, "the seed sent a request: " + r.sortie);
  });
});
