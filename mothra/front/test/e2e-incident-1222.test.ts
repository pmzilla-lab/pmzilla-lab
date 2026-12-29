// Incident of 22/12 (red e2e on main): the three product defects of the WIP-age sheet, caught at unit level.
// 2: its reading tables sit in the named, keyboard-reachable scroll container (WCAG 2.2 AA, 1.4.10 and 4.1.2); 3: the life cycle screen renders a
// wip_age body (which has no `method`) instead of failing on it; 4: the open method face bears the catalogue title fiche.method.title.
// The body is produced by the contract on synthetic rows, one month end added so that reading 2 is drawn. Invented figures, no team, no key.
// Replaces: nothing. Removal: permanent while the kind `wip_age` is served.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import type { LigneReponse, ReponseVue } from "@mothra/contract";
import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours } from "@mothra/contract";

import { optionsFiche } from "../src/api/ficheLecture.ts";
import type { LecteurFiche } from "../src/api/ficheLecture.ts";
import { FicheAgeTravail } from "../src/composants/FicheAgeTravail.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { PageFiche } from "../src/pages/PageFiche.ts";
import { rendre } from "./rendu.ts";

const masque = { state: "masked" as const, threshold: 5 };
// The seven thresholds the contract requires for the kind (design D6): without them the body is refused.
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
];

function fiche() {
  const rows = [{ week: "2026-W40", started_n: { state: "value", value: 12 }, finished_n: { state: "value", value: 9 }, abandoned_n: masque }] as unknown as LigneReponse[];
  const vue = { view: "v_wip_flow_weekly", threshold: 5, columns: [], rows, sources: ["flow"] } as unknown as ReponseVue;
  const corps = corpsAgeTravailEnCours({ chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null, historique: SEPT.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })), vue, empreinte: "f".repeat(64) });
  const ageSnapshot = { ...corps.ageSnapshot, monthEnds: [{ monthEnd: "2026-11-30", wip: masque, atypical: masque, dormant: masque, startUnknown: masque, defectsWip: masque, medianAge: masque, p85Age: masque, medianAgeWithoutAtypical: masque }] };
  return { ...corps, ageSnapshot, id: "1", state: "draft" as const, dataset: "synthetic", chart: "wip_age", scope: "product" };
}

test("each reading table of the WIP-age sheet sits in a scroll container, focusable and named", () => {
  for (const langue of ["en", "fr"] as const satisfies readonly Langue[]) {
    const html = rendre(h(FicheAgeTravail as never, { fiche: fiche() }), langue).replaceAll("&#x27;", "'");
    const noms = new Set<string>();
    for (const lecture of ["wip_inflow_outflow", "wip_age_snapshot"]) {
      const avant = new RegExp('<div\\b([^>]*)><table\\b[^>]*data-lecture="' + lecture + '"').exec(html)?.[1] ?? "";
      assert.match(avant, /class="tableau-conteneur"/, langue + " " + lecture + ": container");
      assert.match(avant, /tabindex="0"/, langue + " " + lecture + ": focusable");
      assert.match(avant, /role="region"/, langue + " " + lecture + ": region");
      // Each region is named by the caption of its own table, so two regions of the sheet never share a name.
      const nom = (catalogues[langue] as Record<string, string>)["fiche.wip.reading." + lecture];
      assert.ok(avant.includes('aria-label="' + nom + '"'), langue + " " + lecture + ": name");
      noms.add(nom);
    }
    assert.equal(noms.size, 2, langue + ": two different names");
  }
});

test("the life cycle screen of a WIP-age sheet renders its body, never an empty page or a failure", async () => {
  const client = new QueryClient();
  const lire = (async () => fiche()) as unknown as LecteurFiche;
  await client.prefetchQuery(optionsFiche(lire, "1"));
  const cycle = {} as never;
  const html = rendre(h(QueryClientProvider, { client }, h(PageFiche, { id: "1", lire, cycle })), "en");
  assert.match(html, /data-lecture="wip_inflow_outflow"/);
  assert.match(html, /data-etat="insufficient_data"/);
  assert.match(html, /data-state="masked"/, "a masked cell stays masked on this screen");
  // mothra-pmzilla-identity I5: one band holding the one h1, first child of `main` (the page is the whole content of `main`).
  assert.equal((html.match(/<h1\b/g) ?? []).length, 1, "one h1");
  assert.equal((html.match(/class="bandeau-marque\b/g) ?? []).length, 1, "one band");
  assert.match(html, /^<div class="bandeau-marque\b/, "the band comes first");
});

test("the open method face of the WIP-age sheet bears the title of the method", () => {
  for (const langue of ["en", "fr"] as const) {
    const html = rendre(h(FicheAgeTravail as never, { fiche: fiche(), methodeOuverte: true }), langue);
    // The section title carries the motif (an svg) before its text: it is taken out before reading the title.
    const face = (/<section class="fiche-methode"[\s\S]*?<\/section>/.exec(html)?.[0] ?? "").replace(/<svg[\s\S]*?<\/svg>/g, "");
    const titre = (catalogues[langue] as Record<string, string>)["fiche.method.title"];
    assert.match(face, new RegExp("<h[2-6][^>]*>(?:<[^/][^>]*>|</span>)*" + titre + "(?:</span>)*</h[2-6]>"), langue);
  }
});
