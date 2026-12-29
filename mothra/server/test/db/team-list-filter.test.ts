// jira-flow-team-list-filter (R-833, spec mothra-server « A team of a forbidden project only is absent from Mothra »): the organisation page, team
// names shown, never holds the fictitious team « Équipe SUPX » (tickets of the forbidden project SUPX only, planted by
// tests/mothra_donnees/supx.py), and a listed team that also carries SUPX tickets is listed once with unchanged figures. The teams are the ones
// read from the served views, as at start-up (demarrage.ts). Throwaway databases only, one after the other; skipped without tools/dbtest.sh.
// The organisation page is reserved to the designated administrator; the names need the role agile_lead: admin-a is given both here.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";
import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesPostgres } from "../../src/db/base.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { nomsDEquipes } from "../../src/fiches/equipes.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { verifierServeurJetable } from "../garde-base-jetable.ts";
import { motifsNoms } from "../organisation-aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
const EQUIPES_DU_JEU = ["équipe A", "équipe B", "équipe C", "équipe D"];

interface Lecture {
  // The teams of the organisation page, by name.
  noms: string[];
  // Every answer of every GET route that needs no parameter, keyed by route.
  reponses: Map<string, string>;
}

async function lire(avecSupx: boolean, planter?: (c: pg.Client) => Promise<void>): Promise<Lecture> {
  const env = lireEnvironnement();
  const base = await creerBaseJetable(env, undefined, { avecSupx });
  const { hote, port, motDePasseSuper } = verifierServeurJetable(env);
  const admin = new pg.Client({ host: hote, port, user: "postgres", password: motDePasseSuper, database: base.nom });
  await admin.connect();
  const acces = creerAccesPostgres(base.configuration());
  const equipes = new Map<string, string>();
  const depot = creerAccesStockage(base.configuration(), async () => [...equipes.keys()]);
  try {
    await admin.query("INSERT INTO mothra.user_roles (user_id, role) VALUES ('admin-a', 'agile_lead') ON CONFLICT DO NOTHING");
    await planter?.(admin);
    for (const nom of await nomsDEquipes(acces, contrat)) equipes.set(identifiantEquipe(nom), nom);
    // mothra-bigroom-team-labels (R-1114): the order of the organisation page follows the stored team numbers, drawn at random in each database;
    // every database starts from the same ones, so that the answers compared below do not depend on the draw.
    for (const [rang, nom] of EQUIPES_DU_JEU.entries()) {
      await admin.query("INSERT INTO mothra.team_numbers (team_id, number) VALUES ($1, $2)", [identifiantEquipe(nom), rang + 1]);
    }
    const options = {
      contrat,
      acces,
      lireSeuil: async () => 5,
      journal: false,
      administrateur: "admin-a",
      fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => "2026-12-24" },
      organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => true, nom: (id: string) => equipes.get(id) } },
      bigRoom: { depot, motifsNoms },
      afficherNoms: true,
    };
    const { app, routes } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
    const reponses = new Map<string, string>();
    for (const route of routes) {
      if (route.method !== "GET") continue;
      const urls = route.url.includes(":view") ? contrat.views.map((v) => route.url.replace(":view", v.name)) : [route.url];
      for (const url of urls) {
        if (url.includes(":") || url.includes("*")) continue;
        const r = await app.inject({ method: "GET", url, headers: { "x-mothra-user": "admin-a" } });
        reponses.set(url, `${r.statusCode} ${r.body}`);
      }
    }
    await app.close();
    const page = reponses.get("/api/organisation") ?? "";
    assert.ok(page.startsWith("200 "), "the organisation page does not answer 200");
    const corps = JSON.parse(page.slice(4)) as { teams: Array<{ name?: string }> };
    return { noms: corps.teams.map((t) => t.name ?? "(sans nom)").sort(), reponses };
  } finally {
    await admin.end().catch(() => undefined);
    await depot.fermer();
    await acces.fermer();
    await base.supprimer();
  }
}

test("Forbidden team in Mothra: the organisation page lists the 4 teams of the dataset and no answer holds SUPX", { skip: saut }, async () => {
  const sans = await lire(false);
  const avec = await lire(true);
  assert.deepEqual(sans.noms, EQUIPES_DU_JEU);
  assert.deepEqual(avec.noms, EQUIPES_DU_JEU);
  for (const [url, corps] of avec.reponses) {
    assert.ok(!/supx/i.test(corps), `the answer of ${url} holds the forbidden project`);
  }
  // Not vacuous: one kept ticket in that team makes it listed.
  const garde = await lire(true, async (c) => {
    await c.query(
      "INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, team_id) " +
        "SELECT 'SYN-9000', 'SYN', 'Story', 'Open', 'To Do', now(), now(), id FROM flow.teams WHERE name = 'Équipe SUPX'",
    );
    await c.query("INSERT INTO flow.issue_teams (issue_key, team_id, position) SELECT 'SYN-9000', id, 1 FROM flow.teams WHERE name = 'Équipe SUPX'");
  });
  assert.equal(garde.noms.length, 5);
});

test("Mixed team in Mothra: a listed team that also carries SUPX tickets is listed once, with the same figures", { skip: saut }, async () => {
  const sans = await lire(false);
  const avec = await lire(true, async (c) => {
    // The twelve SUPX tickets copied from the dataset move to team A, already listed.
    await c.query("UPDATE flow.issue_teams SET team_id = (SELECT id FROM flow.teams WHERE name = 'équipe A') " +
      "WHERE issue_key IN (SELECT 'SUPX-' || n FROM generate_series(1, 12) n)");
    await c.query("UPDATE flow.issues SET team_id = (SELECT id FROM flow.teams WHERE name = 'équipe A') " +
      "WHERE key IN (SELECT 'SUPX-' || n FROM generate_series(1, 12) n)");
    const n = await c.query("SELECT count(*)::int AS n FROM flow.issue_teams WHERE issue_key LIKE 'SUPX-%' " +
      "AND team_id = (SELECT id FROM flow.teams WHERE name = 'équipe A')");
    assert.equal(n.rows[0].n, 12);
  });
  assert.equal(avec.noms.filter((n) => n === "équipe A").length, 1);
  assert.deepEqual(avec.noms, sans.noms);
  assert.deepEqual([...avec.reponses.keys()], [...sans.reponses.keys()]);
  for (const [url, corps] of avec.reponses) {
    assert.equal(corps, sans.reponses.get(url), `the answer of ${url} changes with the SUPX tickets`);
  }
});
