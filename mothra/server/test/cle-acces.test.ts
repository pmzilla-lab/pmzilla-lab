// masking-optional D5: on real data every /api/ route answers 401 ACCESS_KEY_REQUIRED before any read without the key of this start.
// Fake access, no database. The terminal is a double given by the option writeTerminal of demarrer: the real one is never opened.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ACCESS_KEY_HEADER, accessKeyMatches, accessKeyMessage, createAccessKey } from "../src/cle-acces.ts";
import { demarrer, preparer } from "../src/demarrage.ts";
import { RefusDemarrage } from "../src/refus.ts";
import { ROUTES_DU_BUNDLE } from "../src/routes/bundle.ts";
import { MATRICE_DROITS } from "../src/routes/serveur.ts";
import { AccesFictif, CHEMIN_CONTRAT, envMinimal, ligneStatut } from "./aide.ts";

// The storage of a start with no recorded setting of the small numbers: no row, so masking is off. Without this double the real storage is
// mounted, and with no database the setting is unreadable (503, masking-optional D6).
const noSetting = () => ({ readSmallNumbers: async () => null, writeSmallNumbers: async () => {}, fermer: async () => {} }) as never;

function monter(jeu: "real" | "synthetic") {
  const acces = new AccesFictif([ligneStatut("Team A", 12)]);
  const { app } = preparer(envMinimal({ MOTHRA_DATASET: jeu }), { cheminContrat: CHEMIN_CONTRAT, creerAcces: () => acces, ...(jeu === "synthetic" ? { creerStockage: noSetting } : {}), journal: false, avertir: () => {} });
  return { app, acces };
}

for (const [cas, headers] of [["no key", {}], ["another value", { "x-mothra-key": "A".repeat(43) }], ["an empty value", { "x-mothra-key": "" }]] as const) {
  for (const url of ["/api/views/v_team_status", "/%61pi/views/v_team_status", "/api/views/unknown"]) {
    test(`real data, ${cas}, ${url}: 401, nothing read`, async () => {
      const { app, acces } = monter("real");
      const reponse = await app.inject({ method: "GET", url, headers });
      await app.close();
      assert.equal(reponse.statusCode, 401);
      assert.deepEqual(reponse.json(), { error: "ACCESS_KEY_REQUIRED" });
      assert.deepEqual(acces.appels, []);
    });
  }
}

// Scenario "Every route and encoded address": every registered route but the bundle's, then each with its first letter encoded. The storage
// double answers any function it is asked for, so that every route is registered, and records every call.
test("real data, no key: every registered route answers 401, plain and encoded, nothing read", async () => {
  const acces = new AccesFictif([ligneStatut("Team A", 12)]);
  const read: string[] = [];
  // The two keys are kept when the start copies the storage (a spread of the double).
  const storage = new Proxy({ creerRelease: null, lireOrganisation: null } as Record<string, unknown>, {
    get: (_target, name) => (name === "then" || typeof name !== "string" ? undefined : async () => void (name !== "fermer" && read.push(name))),
  });
  const { app, routes } = preparer(envMinimal({ MOTHRA_DATASET: "real" }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => acces,
    creerStockage: () => storage as never,
    journal: false,
    avertir: () => {},
  });
  const guarded = routes.filter((r) => !ROUTES_DU_BUNDLE.includes(`${r.method} ${r.url}`));
  // Every route of the rights matrix is there: a route left unregistered by this set-up would not be tried.
  assert.deepEqual(guarded.map((r) => `${r.method} ${r.url}`).sort(), Object.keys(MATRICE_DROITS).filter((k) => !ROUTES_DU_BUNDLE.includes(k)).sort());
  for (const route of guarded) {
    const url = route.url.replace(/:[A-Za-z]+/g, "x");
    for (const tried of [url, url.replace("/api/", "/%61pi/")]) {
      const response = await app.inject({ method: route.method as "GET", url: tried });
      assert.equal(response.statusCode, 401, `${route.method} ${tried}: ${response.body}`);
      assert.deepEqual(response.json(), { error: "ACCESS_KEY_REQUIRED" }, `${route.method} ${tried}`);
    }
  }
  await app.close();
  assert.deepEqual(acces.appels, []);
  assert.deepEqual(read, []);
});

test("synthetic dataset: no key is asked", async () => {
  const { app, acces } = monter("synthetic");
  const reponse = await app.inject({ method: "GET", url: "/api/views/v_team_status" });
  await app.close();
  assert.equal(reponse.statusCode, 200);
  assert.deepEqual(acces.appels, ["v_team_status"]);
});

// ---- the key and the terminal

async function demarrage(jeu: "real" | "synthetic", writeTerminal: (text: string) => void, log: string[] = []) {
  const acces = new AccesFictif([ligneStatut("Team A", 12)]);
  const serveur = await demarrer(envMinimal({ MOTHRA_DATASET: jeu }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => acces,
    creerStockage: () => ({ roleCourant: async () => "x", fermer: async () => {} }),
    lireMarqueur: async () => jeu === "synthetic",
    journal: { level: "trace", stream: { write: (m: string) => void log.push(m) } },
    avertir: (m: string) => void log.push(m),
    writeTerminal,
  });
  return { serveur, acces };
}

async function lancer() {
  const ecrits: string[] = [];
  const log: string[] = [];
  const monte = await demarrage("real", (t) => void ecrits.push(t), log);
  const cle = /#key=([A-Za-z0-9_-]+)/.exec(ecrits.join(""))?.[1] ?? "";
  return { ...monte, ecrits, log, cle };
}

const lire = (app: Awaited<ReturnType<typeof lancer>>["serveur"]["app"], cle: string) =>
  app.inject({ method: "GET", url: "/api/views/v_team_status", headers: { [ACCESS_KEY_HEADER]: cle } });

test("a key is 32 random bytes in base64url, matched exactly", () => {
  const cle = createAccessKey();
  assert.match(cle, /^[A-Za-z0-9_-]{43}$/);
  assert.notEqual(createAccessKey(), cle);
  assert.equal(accessKeyMatches(cle, cle), true);
  for (const autre of [undefined, "", cle.slice(1), `${cle}x`, [cle]]) assert.equal(accessKeyMatches(cle, autre), false);
});

test("the terminal gets the address with the key, then the warning, once", async () => {
  const { serveur, ecrits, cle } = await lancer();
  await serveur.app.close();
  assert.equal(cle.length, 43);
  assert.deepEqual(ecrits, [accessKeyMessage(serveur.config.ecoute.port, cle)]);
  assert.equal(ecrits[0], `Mothra : http://127.0.0.1:${serveur.config.ecoute.port}/#key=${cle}\nNe collez pas cette adresse dans une session.\n`);
});

test("the right key is answered; the key is in no log, no answer and not in the returned server", async () => {
  const { serveur, log, cle } = await lancer();
  const bonne = await lire(serveur.app, cle);
  const mauvaise = await lire(serveur.app, createAccessKey());
  await serveur.app.close();
  assert.equal(bonne.statusCode, 200);
  assert.equal(mauvaise.statusCode, 401);
  assert.ok(log.length > 0);
  for (const sortie of [log.join(""), bonne.body, mauvaise.body, Object.keys(serveur).join()]) assert.ok(!sortie.includes(cle));
  assert.ok(!("accessKey" in serveur));
});

test("the key of an earlier start is refused", async () => {
  const premier = await lancer();
  const second = await lancer();
  const reponse = await lire(second.serveur.app, premier.cle);
  await premier.serveur.app.close();
  await second.serveur.app.close();
  assert.notEqual(second.cle, premier.cle);
  assert.equal(reponse.statusCode, 401);
  assert.deepEqual(second.acces.appels, []);
});

test("no terminal: ACCESS_KEY_NO_TERMINAL, exit 4", async () => {
  await assert.rejects(
    demarrage("real", () => {
      throw new Error("ENXIO");
    }),
    (erreur: unknown) => erreur instanceof RefusDemarrage && erreur.code === "ACCESS_KEY_NO_TERMINAL" && erreur.sortie === 4,
  );
});

test("synthetic dataset: nothing is written on the terminal", async () => {
  const ecrits: string[] = [];
  const { serveur } = await demarrage("synthetic", (t) => void ecrits.push(t));
  await serveur.app.close();
  assert.deepEqual(ecrits, []);
});
