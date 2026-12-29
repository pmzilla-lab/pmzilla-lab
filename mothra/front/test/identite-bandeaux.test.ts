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
import type { SheetChart } from "@mothra/contract/listes-fiche";
import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";

import { optionsFiche } from "../src/api/ficheLecture.ts";
import { optionsLeadCycle } from "../src/api/leadCycle.ts";
import { GabaritFiche } from "../src/gabarits/GabaritFiche.ts";
import { GabaritIndicateurs } from "../src/gabarits/GabaritIndicateurs.ts";
import { PageComptes } from "../src/pages/PageComptes.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { PageFiche } from "../src/pages/PageFiche.ts";
import { PageFiches } from "../src/pages/PageFiches.ts";
import { SOURCE_SIMULEE } from "../src/simule/leadCycle.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { ficheGouvernance } from "./fiches-gouvernance.ts";
import { corpsAgeTravailEnCours, corpsBacklog, identifiantEquipe, scopeFiche, KIND_AGE_TRAVAIL_EN_COURS, wipCycleTimeBody } from "@mothra/contract";
import type { LigneReponse, ReponseVue } from "@mothra/contract";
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

test("the home opens with the brand band, first child of main, with the Mascot, the title in the display family and its lead text", () => {
  const html = rendre(h(QueryClientProvider, { client: client() }, h(Application, { ecranInitial: "squelette" })), "en");
  assert.match(html, /<main id="contenu-principal" tabindex="-1" class="coquille-principal"><div class="bandeau-marque bandeau-accueil">/);
  verifierBandeau(html, "display", "accueil", en["home.title"], "home");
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
  verifierBandeau(accueil, "display", "accueil", en["home.title"], "indicators template");
});

test("the list of sheets, the screen of a sheet and the accounts page open with the band; the list, accounts and the screen of a sheet read the display family", () => {
  const liste = rendre(h(QueryClientProvider, { client: client() }, h(PageFiches, { cycle: { lister: async () => [] } as never })), "en");
  verifierBandeau(liste, "display", "petit", en["fiche.list.title"], "sheets list");
  assert.match(liste, /<section class="page" aria-labelledby="page-titre">/);
  assert.match(liste, /<h1[^>]*id="page-titre"/);
  assert.equal(nombre(liste, /<h2\b[^>]*id="page-titre"/g), 0);
  const fiche = rendre(h(QueryClientProvider, { client: client() }, h(PageFiche, { id: "1", cycle: {} as never })), "en");
  verifierBandeau(fiche, "display", "petit", en["fiche.title"], "sheet screen");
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
// The sheet of the WIP age, from the contract on synthetic rows of the weekly view (as the tests of its page do).
function ficheAge() {
  const v = (x: number) => ({ state: "value" as const, value: x });
  const rows = [["2026-W40", 12, 9, 5], ["2026-W41", 15, 10, 6], ["pooled_year", 125, 100, 30]].map(([week, s, f, a]) => ({ week, started_n: v(s as number), finished_n: v(f as number), abandoned_n: v(a as number) }) as unknown as LigneReponse);
  const vue = { view: "v_wip_flow_weekly", threshold: 5, columns: [], rows, sources: ["flow"] } as unknown as ReponseVue;
  const sept: Array<[string, number]> = [["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]];
  const corps = corpsAgeTravailEnCours({ chart: KIND_AGE_TRAVAIL_EN_COURS, scope: "product", dataDate: "2026-12-14", premiereLecture: null, historique: sept.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })), vue, empreinte: "f".repeat(64) });
  return { ...corps, id: "fiche-age-1", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_age", scope: "product" } as never as ReturnType<typeof ficheGouvernance>;
}

// The sheet of the WIP cycle time, from the contract on synthetic rows of the two month-end views.
function ficheCycle() {
  const v = (x: number) => ({ state: "value" as const, value: x });
  const ends = ["2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"];
  const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as unknown as ReponseVue;
  const history = ([["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]] as const).map(([code, value]) => ({ code, value, setOn: "2026-12-10" }));
  const corps = wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-12-14", firstReading: null, history, fingerprint: "f".repeat(64),
    ageView: view("v_wip_age_monthly", ends.map((month_end, i) => ({ month_end, wip_n: v(10 + i), start_unknown_n: v(0) }))),
    cycleView: view("v_wip_cycle_time_monthly", ends.map((month_end, i) => ({ month_end, finished_n: v(31 + i), median_cycle_days: v(101 + i), p85_cycle_days: v(201 + i) }))),
  });
  return { ...corps, id: "fiche-cycle-1", state: "published", publishedOn: "2026-12-15", dataset: "synthetic", chart: "wip_cycle_time", scope: "product" } as never as ReturnType<typeof ficheGouvernance>;
}

// The sheet of hypothesis 2, from the contract on a synthetic backlog row.
function ficheBacklog() {
  const vue = (name: string, rows: unknown[]) => ({ view: name, threshold: 5, columns: [], rows, sources: ["flow"] }) as unknown as ReponseVue;
  const v = (x: number) => ({ state: "value" as const, value: x });
  const ligne = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items: v(120), age_mean_days: v(200), age_median_days: v(180), items_over_year: v(60), share_percent: v(50) };
  const valeurs: Array<[string, number]> = [["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["sample_median_min_items", 10], ["sample_p85_min_items", 20]];
  const corps = corpsBacklog({ scope: scopeFiche({ kind: "team", team: identifiantEquipe("team-a") }), dataDate: "2026-10-05", premiereLecture: null, historique: valeurs.map(([code, value]) => ({ code, value, setOn: "2026-10-01" })), vues: { backlog: vue("v_team_backlog_age", [ligne]), leadCycle: vue("v_team_lead_time_throughput", []), fileEnAttente: vue("v_team_ready_queue", []), bloque: vue("v_team_blocked_share", []) }, identifiantEquipe, empreinte: "f".repeat(64) });
  return { ...corps, id: "fiche-backlog-1", state: "published", publishedOn: "2026-10-06", dataset: "synthetic", chart: "backlog_h2", scope: scopeFiche({ kind: "team", team: identifiantEquipe("team-a") }) } as never as ReturnType<typeof ficheGouvernance>;
}

async function pageConviction(genre: SheetChart): Promise<string> {
  const f = genre === "backlog_h2" ? ficheBacklog() : (genre as string) === "wip_age" ? ficheAge() : (genre as string) === "wip_cycle_time" ? ficheCycle() : genre === "lead_cycle_h1" ? ficheH1("confirmed", { jeu: "synthetic" }) : genre === "lead_cycle_h5" ? ficheH5("confirmed", { jeu: "synthetic" }) : assert.fail(`no sheet for the kind ${genre}`);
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

// F6: every h2 of an inset or an explanation starts with the motif, hidden from assistive technologies; its text alone is the name.
function verifierTitresDeSection(html: string): void {
  const titres = [...html.matchAll(/<h2\b[^>]*>([\s\S]*?)<\/h2>/g)];
  assert.ok(titres.length >= 1, "au moins un titre de section");
  for (const [, contenu] of titres) {
    assert.match(contenu, /^<svg viewBox="0 0 29 16" aria-hidden="true" focusable="false" class="motif-barres">/, contenu);
    const nom = contenu.replace(/<svg[\s\S]*?<\/svg>/, "").replace(/<[^>]+>/g, "").trim();
    assert.ok(nom.length > 0, "le nom accessible est le texte seul");
  }
}

// R-835 (scenario "Conviction without a calculation"; author's decision of 27/12): the governance wait has no body computed, so its address
// gives the home once the dataset is known. Its page is checked below on the face itself, which the application no longer reaches.
const SANS_CALCUL: SheetChart = "epic_governance_wait";

test("the address of the conviction without a calculation gives the home, on the synthetic dataset then on the real one", async () => {
  const f = ficheGouvernance("confirmed", { jeu: "synthetic" });
  const reponse = await SOURCE_SIMULEE.lire();
  for (const jeu of ["synthetic", "real"] as const) {
    const lire = async () => ({ ...reponse, dataset: jeu });
    const qc = client();
    await qc.prefetchQuery(optionsLeadCycle(lire));
    await qc.prefetchQuery(optionsFiche(async () => f, f.id));
    const html = rendre(h(QueryClientProvider, { client: qc }, h(Application, { tableau: { ...SOURCE_SIMULEE, lire }, lireFiche: async () => f, ecranInitial: "conviction", convictionInitiale: { genre: SANS_CALCUL, id: f.id } })), "en");
    assert.match(html, /<main id="contenu-principal" tabindex="-1" class="coquille-principal"><div class="bandeau-marque bandeau-accueil">/, jeu);
    verifierBandeau(html, "display", "accueil", en["home.title"], jeu);
    assert.ok(!html.includes(en["conviction.statement.epic_governance_wait"]), jeu + ": nothing of the conviction");
  }
});

test("the face of the governance wait keeps one h1 in one band, and section titles that open with the decorative motif", async () => {
  const f = ficheGouvernance("confirmed", { jeu: "synthetic" });
  const lire = async () => f;
  const qc = client();
  await qc.prefetchQuery(optionsFiche(lire, f.id));
  const html = rendre(h(QueryClientProvider, { client: qc }, h(PageConviction, { conviction: { genre: SANS_CALCUL, id: f.id }, lire })), "en");
  verifierBandeau(html, "heading", "petit", en["conviction.statement.epic_governance_wait"], "governance face");
  assert.equal(nombre(html, /class="bandeau-marque/g), 1);
  assert.ok(html.indexOf("bandeau-marque") < html.indexOf("<article"));
  verifierTitresDeSection(html);
});

for (const genre of SHEET_CHARTS.filter((g) => g !== SANS_CALCUL)) {
  test(`conviction page ${genre}: one h1, the band first child of main, section titles open with the decorative motif`, async () => {
    const html = await pageConviction(genre);
    assert.equal(nombre(html, /<h1\b/g), 1, "un seul h1");
    assert.match(html, /<main id="contenu-principal" tabindex="-1" class="coquille-principal"><div class="bandeau-marque bandeau-petit">/, "la bande est le premier enfant de main");
    assert.equal(nombre(html, /class="bandeau-marque/g), 1);
    verifierTitresDeSection(html);
  });
}

test("the section motif is a style of the stylesheet and a section title written outside TitreSection is refused", () => {
  const css = readFileSync(`${FRONT}src/styles/styles.css`, "utf8");
  assert.match(css, /\.motif-barres\s*\{/);
  const titres = sources(FRONT, "src/composants", [".ts"]).filter((s) => /"encart-titre"|"explications-titre"/.test(s.contenu));
  assert.ok(titres.length >= 3);
  for (const s of titres) assert.doesNotMatch(s.contenu, /h\("h2", \{ className: "(?:encart|explications)-titre" \}/, s.nom);
});
