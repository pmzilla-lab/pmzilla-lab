// Slice 1 of mothra-public-demo-local (task 4.1; design DM6, rows U of "Tests"; scenarios "Seed outside the throwaway database" and "Refused route"):
// written first by the tester agent, without reading the code. Level U: the seed program with a fake server and a fake client, no database.
// Assumptions of the tester, to confirm and never to weaken: the seed is the module `mothra/outils/graine.ts`, run as a process
// (`node graine.ts`, the address of the server in `MOTHRA_E2E_URL`, the throwaway port in `DBTEST_PORT`) and exporting `semer(client)` where `client` is
// `(requete: { methode: string; url: string; utilisateur: string; corps?: unknown }) => Promise<{ statut: number; corps: unknown }>`; a refused route
// makes `semer` reject with an error carrying `codeSortie` (1), `route` and `codeRefus`; its message names the route and the code and holds no value.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const GRAINE = fileURLToPath(new URL("../../outils/graine.ts", import.meta.url));
const SENTINELLE = "valeur-sentinelle-4242";

// Asynchronous run: the event loop that serves the fake server stays free, so a request sent by the seed is counted.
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

async function importer(): Promise<{ semer: (client: unknown) => Promise<unknown> }> {
  const module = (await import(GRAINE)) as { semer?: unknown };
  assert.equal(typeof module.semer, "function", "semer absent de mothra/outils/graine.ts");
  return module as { semer: (client: unknown) => Promise<unknown> };
}

test("without DBTEST_PORT the seed exits 2 with « graine de démo : base jetable absente » and sends no request", async () => {
  let requetes = 0;
  const serveur = createServer((_q, r) => {
    requetes++;
    r.statusCode = 200;
    r.end("{}");
  });
  await new Promise<void>((ok) => serveur.listen(0, "127.0.0.1", ok));
  try {
    const port = (serveur.address() as AddressInfo).port;
    const r = await lancer({ MOTHRA_E2E_URL: `http://127.0.0.1:${port}` });
    assert.equal(r.status, 2, r.sortie);
    assert.ok(r.sortie.includes("graine de démo : base jetable absente"));
    assert.equal(requetes, 0, "no request is sent");
  } finally {
    serveur.close();
  }
});

test("a refused route stops the seed at the first refusal: exit code 1, the route and the code named, no value printed", async () => {
  const { semer } = await importer();
  const appels: string[] = [];
  const client = async (requete: { methode: string; url: string }) => {
    appels.push(`${requete.methode} ${requete.url}`);
    return { statut: 403, corps: { error: "ROLE_REQUIRED", detail: SENTINELLE } };
  };
  const erreur = (await semer(client).then(
    () => undefined,
    (e: unknown) => e,
  )) as { codeSortie?: number; route?: string; codeRefus?: string; message?: string } | undefined;
  assert.ok(erreur !== undefined, "the seed rejects on a refused route");
  assert.equal(erreur.codeSortie, 1);
  assert.equal(erreur.codeRefus, "ROLE_REQUIRED");
  assert.ok(typeof erreur.route === "string" && erreur.route.startsWith("/api/"), "the route is named");
  assert.ok(String(erreur.message).includes(erreur.route!) && String(erreur.message).includes("ROLE_REQUIRED"));
  assert.ok(!String(erreur.message).includes(SENTINELLE), "no value of the answer is printed");
  assert.equal(appels.length, 1, "the seed stops on the first refused route");
});

test("the seed writes through routes only: every request of the seed is an /api/ route of the server", async () => {
  const { semer } = await importer();
  const urls: string[] = [];
  const client = async (requete: { url: string }) => {
    urls.push(requete.url);
    return { statut: 500, corps: { error: "INTERNAL" } };
  };
  await semer(client).catch(() => undefined);
  assert.ok(urls.length >= 1);
  for (const u of urls) assert.ok(u.startsWith("/api/"), `not a route of the server: ${u}`);
});

test("a refusal on /review or /publish names the route template, never the id answered by the server", async () => {
  const { semer } = await importer();
  for (const refusee of ["review", "publish"]) {
    const client = async (requete: { methode: string; url: string }) => {
      if (requete.methode === "GET") return { statut: 200, corps: { sheets: [] } };
      if (requete.url === "/api/sheets") return { statut: 201, corps: { id: SENTINELLE } };
      if (requete.url.endsWith("/" + refusee)) return { statut: 403, corps: { error: "ROLE_REQUIRED" } };
      return { statut: 200, corps: {} };
    };
    const erreur = (await semer(client).then(
      () => undefined,
      (e: unknown) => e,
    )) as { codeSortie?: number; route?: string; message?: string } | undefined;
    assert.ok(erreur !== undefined, "the seed rejects on a refused " + refusee);
    assert.equal(erreur.codeSortie, 1);
    assert.equal(erreur.route, "/api/sheets/:id/" + refusee);
    assert.ok(!String(erreur.message).includes(SENTINELLE), "the id of the answer is not printed");
  }
});

test("an id outside the closed pattern is refused as INVALID_ANSWER before it is put in a path", async () => {
  const { semer } = await importer();
  const urls: string[] = [];
  const client = async (requete: { methode: string; url: string }) => {
    urls.push(requete.url);
    if (requete.methode === "GET") return { statut: 200, corps: { sheets: [] } };
    return { statut: 201, corps: { id: "../../x?y=" + SENTINELLE } };
  };
  const erreur = (await semer(client).then(
    () => undefined,
    (e: unknown) => e,
  )) as { codeSortie?: number; codeRefus?: string; message?: string } | undefined;
  assert.ok(erreur !== undefined);
  assert.equal(erreur.codeSortie, 1);
  assert.equal(erreur.codeRefus, "INVALID_ANSWER");
  assert.ok(!String(erreur.message).includes(SENTINELLE));
  assert.ok(urls.every((u) => !u.includes(SENTINELLE)), "the odd id is never used in a request");
});

test("the seed refuses an address whose host is not a loopback: exit 2, no request sent", async () => {
  for (const adresse of ["http://192.0.2.1:9", "http://127.0.0.1.example.com:9", "http://localhost.example.com:9"]) {
    const r = await lancer({ DBTEST_PORT: "5999", MOTHRA_E2E_URL: adresse });
    assert.equal(r.status, 2, adresse + ": " + r.sortie);
    assert.ok(r.sortie.trim() !== "", adresse + ": a message names the refusal");
  }
});

test("the seed does not refuse a loopback address on the address check (127.0.0.1, ::1, localhost)", async () => {
  for (const adresse of ["http://127.0.0.1:9", "http://[::1]:9", "http://localhost:9"]) {
    const r = await lancer({ DBTEST_PORT: "5999", MOTHRA_E2E_URL: adresse });
    assert.equal(r.status, 1, adresse + ": reaches the request, unreachable server: " + r.sortie);
  }
});
