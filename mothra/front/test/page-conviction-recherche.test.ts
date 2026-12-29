// The conviction page opens on the conviction and its verdict (mothra-conviction-page-published-sheet-fingerprint-e2e, requirement of mothra-front):
// the identifier of the address, else the published sheet that the list of the kind gives, else the explained empty state.
// R-1112 (mothra-conviction-published-sheets): the list is asked for one kind, and the browser remembers no sheet any more.
// Server rendering without a browser, the answers put in the query cache before the render. Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import type { SheetChart } from "@mothra/contract/listes-fiche";

import { ErreurApi } from "../src/api/vue.ts";
import { optionsListeFiches } from "../src/api/cycleFiche.ts";
import type { ListeurFiches, ResumeFiche } from "../src/api/cycleFiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import type { LecteurFiche } from "../src/api/ficheLecture.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { rendre, texte } from "./rendu.ts";

const en = catalogues.en;
const GENRE: SheetChart = "lead_cycle_h1";

function client(): QueryClient {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } });
}

function resume(id: string, chart: SheetChart): ResumeFiche {
  return { id, chart, scope: "team.0123456789abcdef", dataDate: "2026-01-31", state: "published" };
}

// The list of the published sheets of the kind (requirement "The conviction page opens on the conviction and its verdict": "the published one
// that the list of its kind gives"): the kind is part of the options.
function listePubliee(lister: ListeurFiches) {
  return (optionsListeFiches as (...a: unknown[]) => ReturnType<typeof optionsListeFiches>)(lister, "published", GENRE);
}

function enregistreur(reponse: ResumeFiche[] | "refus") {
  const etats: string[] = [];
  const lister: ListeurFiches = async (etat) => {
    etats.push(etat);
    if (reponse === "refus") throw new ErreurApi("INTERNAL");
    return reponse;
  };
  return { lister, etats };
}

function lecteur() {
  const lues: string[] = [];
  const lire: LecteurFiche = async (id) => {
    lues.push(id);
    return ficheH1("confirmed");
  };
  return { lire, lues };
}

function page(c: QueryClient, props: Partial<Parameters<typeof PageConviction>[0]>): string {
  return rendre(h(QueryClientProvider, { client: c }, h(PageConviction, { conviction: { genre: GENRE }, ...props })), "en").replaceAll("&#x27;", "'");
}

function estVide(html: string): boolean {
  const t = texte(html);
  return t.includes(en["conviction.statement.lead_cycle_h1"]) && t.includes(en["conviction.empty"]) && /<a class="lien" href="#\/tableau">/.test(html) && !/class="badge|data-etat-fiche|role="alert"/.test(html);
}

test("Identifier in the address: the page reads that sheet and the lister is never called", async () => {
  const { lister, etats } = enregistreur([resume("fiche-liste", GENRE)]);
  const { lire, lues } = lecteur();
  const c = client();
  await c.prefetchQuery(optionsFiche(lire, "fiche-adresse"));
  const html = rendre(h(QueryClientProvider, { client: c }, h(PageConviction, { conviction: { genre: GENRE, id: "fiche-adresse" }, lire, listerFiches: lister })), "en");
  assert.match(html, /class="badge/);
  assert.deepEqual(etats, []);
  assert.deepEqual(lues, ["fiche-adresse"]);
});

// Changed by mothra-conviction-published-sheets: requirement REMOVED "The browser remembers the last sheet of each conviction until a list route
// exists", scenario "Remembered sheet" (the stored value is erased, that sheet is not opened for it, the page follows the list).
test("Remembered sheet: the value stored by an earlier version is erased and not opened, the page follows the list", async () => {
  const { lister } = enregistreur([resume("fiche-liste", GENRE)]);
  const { lire, lues } = lecteur();
  const c = client();
  await c.prefetchQuery(listePubliee(lister));
  await c.prefetchQuery(optionsFiche(lire, "fiche-liste"));
  const effacees: string[] = [];
  const stockage = { getItem: () => JSON.stringify({ fiches: { [GENRE]: "fiche-memoire" } }), setItem: () => undefined, removeItem: (cle: string) => void effacees.push(cle) };
  const globale = globalThis as unknown as { window?: unknown };
  const avant = globale.window;
  globale.window = { location: { hash: "" }, localStorage: stockage };
  try {
    const html = page(c, { lire, listerFiches: lister });
    assert.match(html, /class="badge/);
  } finally {
    if (avant === undefined) delete globale.window;
    else globale.window = avant;
  }
  assert.ok(effacees.includes("mothra-derniere-fiche"), "the stored value is erased");
  assert.deepEqual(lues, ["fiche-liste"]);
});

test("Newest published sheet of the kind: the lister is called once with published, sheet B is read and shown, sheet C never", async () => {
  const { lister, etats } = enregistreur([resume("fiche-a", "lead_cycle_h5"), resume("fiche-b", GENRE), resume("fiche-c", GENRE)]);
  const { lire, lues } = lecteur();
  const c = client();
  await c.prefetchQuery(listePubliee(lister));
  await c.prefetchQuery(optionsFiche(lire, "fiche-b"));
  const html = page(c, { lire, listerFiches: lister });
  assert.deepEqual(etats, ["published"]);
  assert.match(html, /class="badge/);
  assert.ok(!estVide(html));
  assert.deepEqual(lues, ["fiche-b"]);
  assert.equal(c.getQueryData(["sheet", "fiche-c"]), undefined);
});

test("Published sheets of other kinds only: the empty state, no verdict, no sheet read", async () => {
  const { lister } = enregistreur([resume("fiche-a", "lead_cycle_h5")]);
  const { lire, lues } = lecteur();
  const c = client();
  await c.prefetchQuery(listePubliee(lister));
  const html = page(c, { lire, listerFiches: lister });
  assert.ok(estVide(html));
  assert.deepEqual(lues, []);
});

test("Listing refused: the empty state, no verdict and no error alert", async () => {
  const { lister } = enregistreur("refus");
  const { lire, lues } = lecteur();
  const c = client();
  await c.prefetchQuery(listePubliee(lister));
  const html = page(c, { lire, listerFiches: lister });
  assert.ok(estVide(html));
  assert.deepEqual(lues, []);
});

test("Search in progress: the loading state with the role status, then the sheet once the lister answers, with no render error", async () => {
  const jamais: ListeurFiches = () => new Promise(() => {});
  const { lire } = lecteur();
  const c = client();
  const html = page(c, { lire, listerFiches: jamais });
  assert.ok(texte(html).includes(en["conviction.statement.lead_cycle_h1"]));
  assert.match(html, /<p role="status">Loading/);
  assert.ok(texte(html).includes(en["page.loading"]));
  const { lister } = enregistreur([resume("fiche-b", GENRE)]);
  await c.prefetchQuery(listePubliee(lister));
  await c.prefetchQuery(optionsFiche(lire, "fiche-b"));
  const apres = page(c, { lire, listerFiches: lister });
  assert.match(apres, /class="badge/);
});

test("No lister: the statement, the empty state and the link to the dashboard, no verdict", () => {
  const { lire } = lecteur();
  assert.ok(estVide(page(client(), { lire })));
});

test("No sheet known: an empty list gives the statement, conviction.empty and the link to the dashboard, no verdict", async () => {
  const { lister, etats } = enregistreur([]);
  const { lire } = lecteur();
  const c = client();
  await c.prefetchQuery(listePubliee(lister));
  const html = page(c, { lire, listerFiches: lister });
  assert.ok(estVide(html));
  assert.deepEqual(etats, ["published"]);
});
