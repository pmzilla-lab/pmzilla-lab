// The convictions Jira of Mothra (#695), slice 0, task 4.2 (R-20261124-61): a conviction sheet of the product level colours no link of the home
// and counts in none (design D8, spec "Conviction sheets colour no link of the chain"). The links of the home are its cards and the entries of
// the side navigation. They come from the served kinds only: a sheet, published "refuted" or in any other state, changes none of them, and the home
// asks for no sheet. Every sheet answer comes from `corpsGouvernance` of the contract (test/fiches-gouvernance.ts), never written by hand.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { tableauLeadCycle } from "@mothra/contract";
import type { ReponseLeadCycle } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";
import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";

import { Application, convictionsServies } from "../src/Application.ts";
import { adresseConviction } from "../src/api/adresse.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { optionsLeadCycle } from "../src/api/leadCycle.ts";
import { CAS_GOUVERNANCE, ficheGouvernance } from "./fiches-gouvernance.ts";
import { rendre } from "./rendu.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;

function propre(html: string): string {
  return html.replaceAll("&#x27;", "'");
}

function reponseDe(jeu: "synthetic" | "real"): ReponseLeadCycle {
  const val = (v: number) => ({ state: "value" as const, value: v });
  const ligne = (team: string, debut: string | null) => ({
    team,
    period: debut === null ? "pooled_year" : "quarter",
    quarter_start: debut,
    items_lt: val(30),
    items_ct: val(30),
    lead_median_days: val(40),
    cycle_median_days: val(10),
  });
  const debuts = ["2025-10-01", "2026-01-01", "2026-04-01", "2026-07-01"];
  const rows = ["team-a", "team-b"].flatMap((team) => [...debuts.map((d) => ligne(team, d)), ligne(team, null)]);
  const vue = { view: "v_team_lead_time_throughput", threshold: 5, columns: [], rows, sources: ["flow"] };
  const base = tableauLeadCycle(vue as never, { medianMinItems: 10, p85MinItems: 20 }, "2026-10-05", identifiantEquipe);
  return { ...base, dataset: jeu };
}

// The home as the application draws it, with a reader of sheets that counts what it is asked and answers the given sheet.
async function accueil(jeu: "synthetic" | "real", fiche?: ReponseFiche): Promise<{ html: string; lectures: number }> {
  const reponse = reponseDe(jeu);
  const lireTableau = async () => reponse;
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  await client.prefetchQuery(optionsLeadCycle(lireTableau));
  const source = { lire: lireTableau, creer: async () => ({ id: "x", state: "draft" as const }), simulee: false };
  let lectures = 0;
  const lireFiche =
    fiche === undefined
      ? undefined
      : async () => {
          lectures += 1;
          return fiche;
        };
  const html = propre(rendre(h(QueryClientProvider, { client }, h(Application, { tableau: source, ecranInitial: "squelette", lireFiche })), "en"));
  return { html, lectures };
}

// The links of a markup fragment, in the order they are drawn.
function liens(html: string): string[] {
  return [...html.matchAll(/<a\b[^>]*\bhref="([^"]*)"/g)].map((m) => m[1] ?? "");
}

test("a conviction sheet published refuted, or in any other state, changes no link of the home: the same links, the same markup, no sheet read", async () => {
  for (const jeu of ["synthetic"] as const) {
    const sans = await accueil(jeu);
    assert.ok(!liens(sans.html).includes(adresseConviction("epic_governance_wait")), "the card of conviction 2 is not among the links (R-835 task 4.1: its body is not computed)");
    assert.ok(liens(sans.html).includes(adresseConviction("wip_age")), "positive witness: the card of a product-level conviction still offered is among the links");
    for (const cas of CAS_GOUVERNANCE) {
      for (const etat of ["draft", "reviewed", "published"] as const) {
        const avec = await accueil(jeu, ficheGouvernance(cas, { etat, jeu }));
        assert.deepEqual(liens(avec.html), liens(sans.html), `${cas} ${etat}`);
        assert.equal(avec.html, sans.html, `${cas} ${etat}`);
        assert.equal(avec.lectures, 0, `${cas} ${etat}: the home asks for no sheet`);
      }
    }
  }
});

test("the links of the home are the ones of the served kinds only: one card and one navigation entry each, no colour, no count, no verdict", async () => {
  const { html } = await accueil("synthetic", ficheGouvernance("refuted"));
  const servies = convictionsServies(false, SHEET_CHARTS);
  const attendus = servies.map((g) => adresseConviction(g));
  const cartes = [...html.matchAll(/<a\b[^>]*class="carte-conviction"[^>]*\bhref="([^"]*)"/g)].map((m) => m[1]);
  assert.deepEqual(cartes, attendus);
  for (const adresse of attendus) {
    assert.ok(liens(html).includes(adresse), adresse);
  }
  assert.doesNotMatch(html, /class="badge|data-etat|nav-pastille|data-lien-etat|data-couleur/);
  assert.doesNotMatch(html, /\d+ (confirmed|refuted|not settled)/);
});

test("the home, its cards and the navigation import nothing of the sheets: no reader, no sheet type, so no sheet can reach a link", () => {
  for (const nom of ["src/pages/PageSquelette.ts", "src/composants/CarteConviction.ts", "src/composants/NavigationLaterale.ts"]) {
    const source = sources(FRONT, "src", [".ts", ".tsx"]).find((s) => s.nom === nom);
    assert.ok(source !== undefined, nom);
    assert.doesNotMatch(source.contenu, /ficheLecture|api\/fiche\.ts|ReponseFiche|FeuilleLien|linkColour|epic_governance_wait/, nom);
  }
});
