// Audit R-912, S-1 / D2-2: every route that can serve a team name (the two dashboards, the views route, the organisation page, the list
// of argument sheets) gives it to the account role agile_lead only, and only with the team-names setting open. Any other caller gets
// the opaque identifier (or the lasting number where the answer already works with it); setting closed, so does every caller.
// The four panel routes, the big room routes and the reach routes hold no team name in their answer schemas. Invented team name only; no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { VARIABLES } from "../src/config/index.ts";
import { BaseIndisponible } from "../src/db/acces.ts";
import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { demarrer } from "../src/demarrage.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, CHEMIN_CONTRAT, contrat, envMinimal, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { DepotOrganisationMemoire, motifsNoms } from "./organisation-aide.ts";

const NOM = "Équipe Exemple";
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const ROUTES = ["/api/dashboards/lead_cycle", "/api/dashboards/backlog_age", "/api/views/v_team_status"];

const APPELANTS: Array<[string, string | undefined]> = [
  ["no identifier", undefined],
  ["unknown user", "inconnu-1"],
  ["author without agile_lead", "auteur-1"],
  ["management", "direction-1"],
  ["reviewer without agile_lead", "relecteur-1"],
  ["known user without any role", "sans-role-1"],
  ["designated administrator without agile_lead", "admin-1"],
];

function ligne(debut: string | null): LigneBase {
  const stats = ["lead_median_days", "lead_p85_days", "cycle_median_days", "cycle_p85_days"];
  return {
    team: NOM,
    period: debut === null ? "pooled_year" : "quarter",
    quarter_start: debut,
    throughput: 40,
    items_lt: 40,
    items_ct: 40,
    items_old: 0,
    items_without_commitment: 40,
    ...Object.fromEntries(stats.flatMap((s) => [[s, 15], [s + "_excl_old", 15]])),
  };
}

class Acces extends AccesFictif implements AccesVues {
  override async lireVue(vue: Vue): Promise<LigneBase[]> {
    if (vue.name === "v_team_backlog_age") {
      return [{ team: NOM, kind: "backlog", quarter_start: DEBUTS[2], items: 40, age_mean_days: 20, age_median_days: 18, items_over_year: 0, share_percent: 0 }];
    }
    if (vue.name === "v_team_status") return [{ team: NOM, quarter_start: DEBUTS[2], ready: 40 }];
    return [...DEBUTS.map(ligne), ligne(null)];
  }
}

async function lire(url: string, appelant: string | undefined, ouvert = true): Promise<{ statut: number; corps: string }> {
  const depot = new DepotMemoire();
  await depot.ajouterSeuil({ code: "sample_median_min_items", value: 10, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  await depot.ajouterSeuil({ code: "sample_p85_min_items", value: 20, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  for (const [id, roles] of [["auteur-1", ["author"]], ["direction-1", ["management"]], ["relecteur-1", ["reviewer"]], ["sans-role-1", []], ["admin-1", ["admin"]], ["agile-lead-1", ["agile_lead"]], ["both-1", ["author", "agile_lead"]]] as const) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, [...roles]);
  }
  const serveur = await demarrer(envMinimal({ [VARIABLES.afficherNomsEquipes]: String(ouvert), MOTHRA_ADMIN_USER: "admin-1" }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => new Acces(),
    creerStockage: () => Object.assign(depot, { roleCourant: async () => "x", fermer: async () => {} }),
    lireMarqueur: async () => true,
    journal: false,
    avertir: () => {},
    aujourdhui: () => "2026-10-05",
  });
  const r = await serveur.app.inject({ method: "GET", url, headers: appelant === undefined ? {} : { "x-mothra-user": appelant } });
  await serveur.app.close();
  return { statut: r.statusCode, corps: r.body };
}

for (const url of ROUTES) {
  for (const [qui, appelant] of APPELANTS) {
    test(`setting on, ${url}, ${qui}: answered by identifier, no team name`, async () => {
      const { statut, corps } = await lire(url, appelant);
      assert.equal(statut, 200);
      assert.ok(!corps.includes(NOM), "the name is not in the answer");
      assert.ok(!corps.includes('"team":'), "no team field");
      if (url.startsWith("/api/dashboards/")) assert.ok(corps.includes(identifiantEquipe(NOM)), "the identifier is served");
      else assert.ok(corps.includes('"kind":"team"'), "each row keeps its kind");
    });
  }
  test(`setting on, ${url}, author and agile_lead: the name is served`, async () => {
    const { statut, corps } = await lire(url, "both-1");
    assert.equal(statut, 200);
    assert.ok(corps.includes(NOM));
  });
  test(`setting on, ${url}, account role agile_lead: the name is served`, async () => {
    const { statut, corps } = await lire(url, "agile-lead-1");
    assert.equal(statut, 200);
    assert.ok(corps.includes(NOM));
  });
}

for (const url of ROUTES) {
  for (const [qui, appelant] of [...APPELANTS, ["account role agile_lead", "agile-lead-1"] as [string, string]]) {
    test(`setting off, ${url}, ${qui}: no team name`, async () => {
      const { statut, corps } = await lire(url, appelant, false);
      assert.equal(statut, 200);
      assert.ok(!corps.includes(NOM), "the name is not in the answer");
      assert.ok(!corps.includes('"team":'), "no team field");
      if (url.startsWith("/api/dashboards/")) assert.ok(corps.includes(identifiantEquipe(NOM)), "the identifier is served");
    });
  }
}

test("setting on, roles unreadable: 503 DATABASE_UNAVAILABLE, no name in the answer nor the log", async () => {
  const depot = new DepotMemoire();
  await depot.ajouterSeuil({ code: "sample_median_min_items", value: 10, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  await depot.ajouterSeuil({ code: "sample_p85_min_items", value: 20, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  depot.utilisateurs.add("agile-lead-1");
  const journal = journalCapture();
  const serveur = await demarrer(envMinimal({ [VARIABLES.afficherNomsEquipes]: "true" }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => new Acces(),
    creerStockage: () => Object.assign(depot, { roleCourant: async () => "x", fermer: async () => {}, rolesDe: async () => Promise.reject(new BaseIndisponible()) }),
    lireMarqueur: async () => true,
    journal: { level: "info", stream: journal.stream },
    avertir: () => {},
    aujourdhui: () => "2026-10-05",
  });
  const r = await serveur.app.inject({ method: "GET", url: "/api/dashboards/lead_cycle", headers: { "x-mothra-user": "agile-lead-1" } });
  await serveur.app.close();
  assert.equal(r.statusCode, 503);
  assert.deepEqual(r.json(), { error: "DATABASE_UNAVAILABLE" });
  assert.ok(!r.body.includes(NOM) && !journal.texte().includes(NOM));
});

// ---- the organisation page and the list of argument sheets --------------------------------------------------------------------

const EQUIPE = identifiantEquipe(NOM);
const TEXTE = { text: "Stored text.", lang: "en" as const };

// `administrateur` is the designated administrator of the instance: the organisation page answers that account only.
async function monter(ouvert: boolean, administrateur: string, rolesAdministrateur: string[]) {
  const depot = new DepotMemoire();
  for (const [id, roles] of [["auteur-1", ["author"]], ["agile-lead-1", ["agile_lead"]], [administrateur, rolesAdministrateur]] as const) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, [...roles]);
  }
  depot.numbers.stored = new Map([[EQUIPE, 7]]);
  const organisation = new DepotOrganisationMemoire();
  organisation.equipesVues = new Set([EQUIPE]);
  organisation.numbers = depot.numbers;
  const nomsEquipes = { ouvert: () => ouvert, nom: (id: string) => (id === EQUIPE ? NOM : undefined) };
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    journal: false,
    lireSeuil: async () => null,
    administrateur,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-12-28", nomsEquipes },
    organisation: { depot: organisation, motifsNoms, nomsEquipes },
  } as never);
  const id = await depot.creer({ chart: "lead_cycle_h1" as never, scope: scopeFiche({ kind: "team", team: EQUIPE }), dataDate: "2026-12-20", createdBy: "auteur-1", managementQuestion: "predictability", effect: TEXTE, cause: TEXTE });
  const fiche = depot.fiches.get(id)!;
  fiche.state = "published";
  const corps = corpsSynthetique({ verdict: "confirmed" });
  fiche.published = { version: 1, publishedOn: "2026-12-21", publishedBy: "auteur-1", fingerprint: corps.method.fingerprint, content: { ...corps, effect: TEXTE, cause: TEXTE, managementQuestion: "predictability" } } as never;
  const lireAvec = async (url: string, appelant: string | undefined) => {
    const r = await app.inject({ method: "GET", url, headers: appelant === undefined ? {} : { "x-mothra-user": appelant } });
    return { statut: r.statusCode, brut: r.body, corps: r.json() as { teams?: Array<Record<string, unknown>>; sheets?: Array<Record<string, unknown>> } };
  };
  return { app, lireAvec };
}

for (const ouvert of [true, false]) {
  for (const avecRole of [true, false]) {
    const nomme = ouvert && avecRole;
    test(`setting ${ouvert ? "on" : "off"}, /api/organisation, designated administrator ${avecRole ? "with" : "without"} agile_lead: ${nomme ? "the name" : "identifier and number, no name"}`, async () => {
      const { app, lireAvec } = await monter(ouvert, "admin-1", avecRole ? ["admin", "agile_lead"] : ["admin"]);
      const r = await lireAvec("/api/organisation", "admin-1");
      assert.equal(r.statut, 200);
      assert.equal(r.corps.teams?.[0]?.id, EQUIPE);
      assert.equal(r.brut.includes(NOM), nomme);
      if (!nomme) assert.equal(r.corps.teams?.[0]?.teamNumber, 7);
      await app.close();
    });
  }
  test(`setting ${ouvert ? "on" : "off"}, /api/organisation, agile_lead who is not the administrator: refused, no team name`, async () => {
    const { app, lireAvec } = await monter(ouvert, "admin-1", ["admin"]);
    const r = await lireAvec("/api/organisation", "agile-lead-1");
    assert.equal(r.statut, 403);
    assert.ok(!r.brut.includes(NOM));
    await app.close();
  });
  for (const [qui, appelant] of [["no identifier", undefined], ["unknown user", "inconnu-1"], ["author without agile_lead", "auteur-1"], ["account role agile_lead", "agile-lead-1"]] as Array<[string, string | undefined]>) {
    const nomme = ouvert && appelant === "agile-lead-1";
    test(`setting ${ouvert ? "on" : "off"}, /api/sheets, ${qui}: ${nomme ? "the name is served" : "the lasting number, no name"}`, async () => {
      const { app, lireAvec } = await monter(ouvert, "admin-1", ["admin"]);
      const r = await lireAvec("/api/sheets?state=published&chart=lead_cycle_h1", appelant);
      assert.equal(r.statut, 200);
      assert.equal(r.brut.includes(NOM), nomme);
      if (nomme) assert.equal(r.corps.sheets?.[0]?.team, NOM);
      else assert.equal(r.corps.sheets?.[0]?.teamNumber, 7);
      await app.close();
    });
  }
}
