// Task 5.4 (mothra-pmzilla-identity, design I5 and I3): every screen of the shell opens with one brand band, which holds the page h1, is the first
// child of `main`, has no landmark role and carries the Mascot on the home only and the small silhouette elsewhere; the title reads the family of its screen; the
// information banner stays the one note, and the section titles of a sheet carry the motif. Static render, no browser.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { Application } from "../src/Application.ts";
import { EtatVide } from "../src/composants/EtatVide.ts";
import type { GraphiqueDeFiche } from "@mothra/contract/listes-fiche";
import { GRAPHIQUES_DE_FICHE } from "@mothra/contract/listes-fiche";

import { optionsFiche } from "../src/api/ficheLecture.ts";
import { GabaritFiche } from "../src/gabarits/GabaritFiche.ts";
import { GabaritIndicateurs } from "../src/gabarits/GabaritIndicateurs.ts";
import { PageComptes } from "../src/pages/PageComptes.ts";
import { PageFiche } from "../src/pages/PageFiche.ts";
import { PageFiches } from "../src/pages/PageFiches.ts";
import { SOURCE_SIMULEE } from "../src/simule/leadCycle.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { ficheGouvernance } from "./fiches-gouvernance.ts";
import { rendre } from "./rendu.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const en = catalogues.en;
const BANDE = /<div class="bandeau-marque bandeau-(accueil|petit)">/;
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const nombre = (html: string, motif: RegExp) => (html.match(motif) ?? []).length;

// What every screen shares: one h1, in the band; no landmark role on the band; the silhouette decorative.
function verifierBandeau(html: string, famille: "heading" | "display", taille: "accueil" | "petit", titre: string, etiquette: string): void {
  assert.equal(nombre(html, /<h1\b/g), 1, `${etiquette} : un seul h1`);
  assert.match(html, BANDE, etiquette);
  assert.equal(BANDE.exec(html)?.[1], taille, etiquette);
  assert.match(html, new RegExp(`<h1[^>]*class="bandeau-titre bandeau-titre-${famille}"[^>]*>${titre}</h1>`), etiquette);
  // I14 (R-20261213): the Mascot replaces the large silhouette on the home; the large silhouette no longer exists in a band.
  assert.equal(nombre(html, /class="silhouette silhouette-grande/g), 0, `${etiquette} : grande silhouette`);
  assert.equal(nombre(html, /class="[^"]*\bmascotte(?![-\w])/g), taille === "accueil" ? 1 : 0, `${etiquette} : mascotte`);
  assert.equal(nombre(html, /class="silhouette silhouette-petite/g), taille === "accueil" ? 0 : 1, `${etiquette} : petite silhouette`);
  const bandeau = html.slice(html.search(BANDE), html.indexOf("</svg>", html.search(BANDE)));
  assert.doesNotMatch(bandeau, /role=|<button|<a\b/, etiquette);
}

test("the home opens with the brand band, first child of main, with the Mascot, the title in Plex Serif and its lead text", () => {
  const html = rendre(h(QueryClientProvider, { client: client() }, h(Application, { ecranInitial: "squelette" })), "en");
  assert.match(html, /<main id="contenu-principal" tabindex="-1" class="coquille-principal"><div class="bandeau-marque bandeau-accueil">/);
  verifierBandeau(html, "heading", "accueil", en["home.title"], "home");
  assert.match(html, new RegExp(`<p class="bandeau-secondaire">${en["home.intro"]}</p>`));
});

test("the dashboard opens with the band in the display family, first child of main, small silhouette", () => {
  const html = rendre(h(QueryClientProvider, { client: client() }, h(Application, { tableau: SOURCE_SIMULEE, ecranInitial: "tableau" })), "en");
  assert.match(html, /<main id="contenu-principal" tabindex="-1" class="coquille-principal"><div class="bandeau-marque bandeau-petit">/);
  verifierBandeau(html, "display", "petit", en["tableau.title"], "dashboard");
});

test("the three templates of the sheet page: the statement is the h1 of the band in Plex Serif, the small silhouette, the band before the article", () => {
  const html = rendre(h(GabaritFiche, { enonce: "conviction.statement.lead_cycle_h1", preuve: h(EtatVide, { phrase: "tableau.form.teamRequired" }) }), "en");
  verifierBandeau(html, "heading", "petit", en["conviction.statement.lead_cycle_h1"], "sheet template");
  assert.ok(html.indexOf("bandeau-marque") < html.indexOf("<article"));
  const accueil = rendre(h(GabaritIndicateurs, { titre: "home.title", introduction: "home.intro", cartes: null }), "en");
  verifierBandeau(accueil, "heading", "accueil", en["home.title"], "indicators template");
});

test("the list of sheets, the screen of a sheet and the accounts page open with the band; the list and accounts read the display family, a sheet Plex Serif", () => {
  const liste = rendre(h(QueryClientProvider, { client: client() }, h(PageFiches, { cycle: { lister: async () => [] } as never })), "en");
  verifierBandeau(liste, "display", "petit", en["fiche.list.title"], "sheets list");
  assert.match(liste, /<section class="page" aria-labelledby="page-titre">/);
  assert.match(liste, /<h1[^>]*id="page-titre"/);
  assert.equal(nombre(liste, /<h2\b[^>]*id="page-titre"/g), 0);
  const fiche = rendre(h(QueryClientProvider, { client: client() }, h(PageFiche, { id: "1", cycle: {} as never })), "en");
  verifierBandeau(fiche, "heading", "petit", en["fiche.title"], "sheet screen");
  const comptes = rendre(h(QueryClientProvider, { client: client() }, h(PageComptes, { source: { lister: async () => [] } as never })), "en");
  verifierBandeau(comptes, "display", "petit", en["accounts.title"], "accounts");
});

test("no page or template writes its own h1 or page title: the band is the only place", () => {
  const trouves = sources(FRONT, "src", [".ts", ".tsx"])
    .filter((s) => s.nom !== "src/composants/BandeauMarque.ts")
    .flatMap((s) => s.contenu.split("\n").map((ligne, i) => (/h\("h1"|"page-titre"\s*\}?,?\s*intl/.test(ligne) ? `${s.nom}:${i + 1}` : "")).filter((x) => x !== ""));
  assert.deepEqual(trouves, []);
});

// The three conviction pages of the closed list, each rendered in the shell with the sheet in the query cache (the dataset code of the sheet is
// known, so the information banner is rendered).
async function pageConviction(genre: GraphiqueDeFiche): Promise<string> {
  const f = genre === "lead_cycle_h1" ? ficheH1("confirmed", { jeu: "synthetic" }) : genre === "lead_cycle_h5" ? ficheH5("confirmed", { jeu: "synthetic" }) : ficheGouvernance("confirmed", { jeu: "synthetic" });
  const lireFiche = async () => f;
  const qc = client();
  await qc.prefetchQuery(optionsFiche(lireFiche, f.id));
  const html = rendre(h(QueryClientProvider, { client: qc }, h(Application, { tableau: SOURCE_SIMULEE, lireFiche, ecranInitial: "conviction", convictionInitiale: { genre, id: f.id } })), "en");
  return html.replaceAll("&#x27;", "'");
}

test("with the dataset known, the information banner is the one note and the one banner landmark of the screen, outside main", async () => {
  const html = await pageConviction("lead_cycle_h1");
  assert.equal(nombre(html, /role="note"/g), 1, "la bannière doit être rendue, une seule fois");
  assert.equal(nombre(html, /<header>/g), 1);
  assert.ok(html.indexOf("<header>") < html.indexOf("<main"), "la bannière est avant main");
  assert.ok(html.indexOf("</header>") < html.indexOf("<main"), "la bannière est hors de main");
  // The landmark is the `header` outside main (implicit banner role): the band holds none and no element writes a second banner role.
  assert.equal(nombre(html, /role="banner"/g), 0);
  assert.equal(nombre(html, /<h1\b/g), 1);
});

for (const genre of GRAPHIQUES_DE_FICHE) {
  test(`conviction page ${genre}: one h1, the band first child of main, section titles open with the decorative motif`, async () => {
    const html = await pageConviction(genre);
    assert.equal(nombre(html, /<h1\b/g), 1, "un seul h1");
    assert.match(html, /<main id="contenu-principal" tabindex="-1" class="coquille-principal"><div class="bandeau-marque bandeau-petit">/, "la bande est le premier enfant de main");
    assert.equal(nombre(html, /class="bandeau-marque/g), 1);
    // F6: every h2 of an inset or an explanation starts with the motif, hidden from assistive technologies; its text alone is the name.
    const titres = [...html.matchAll(/<h2\b[^>]*>([\s\S]*?)<\/h2>/g)];
    assert.ok(titres.length >= 1, "au moins un titre de section");
    for (const [, contenu] of titres) {
      assert.match(contenu, /^<svg viewBox="0 0 29 16" aria-hidden="true" focusable="false" class="motif-barres">/, contenu);
      const nom = contenu.replace(/<svg[\s\S]*?<\/svg>/, "").replace(/<[^>]+>/g, "").trim();
      assert.ok(nom.length > 0, "le nom accessible est le texte seul");
    }
  });
}

test("the section motif is a style of the stylesheet and a section title written outside TitreSection is refused", () => {
  const css = readFileSync(`${FRONT}src/styles/styles.css`, "utf8");
  assert.match(css, /\.motif-barres\s*\{/);
  const titres = sources(FRONT, "src/composants", [".ts"]).filter((s) => /"encart-titre"|"explications-titre"/.test(s.contenu));
  assert.ok(titres.length >= 3);
  for (const s of titres) assert.doesNotMatch(s.contenu, /h\("h2", \{ className: "(?:encart|explications)-titre" \}/, s.nom);
});
