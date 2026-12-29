// chimera#18, review of Argus (tour 1) B1: the Retry button is shown TO THE USER on every read page that receives SERVER_UNREACHABLE (render level, not the
// isolated component), and only for that code. The failed read is seeded in the query cache (a server render does not fetch), as the page finds it after a failed
// fetch. The click itself (one new call of the reader, no automatic retry) cannot be run in a server render: it stays covered at component level in
// serveur-injoignable.test.ts, and the browser proof is for the e2e level.
import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import type { ReactElement } from "react";

import { optionsReleases } from "../src/api/bigRoom.ts";
import { optionsComptes } from "../src/api/comptes.ts";
import { optionsListeFiches } from "../src/api/cycleFiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import { optionsLeadCycle } from "../src/api/leadCycle.ts";
import { optionsOrganisation } from "../src/api/organisation.ts";
import { ErreurApi } from "../src/api/vue.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageBigRoom } from "../src/pages/PageBigRoom.ts";
import { PageComptes } from "../src/pages/PageComptes.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { PageFiche } from "../src/pages/PageFiche.ts";
import { PageFiches } from "../src/pages/PageFiches.ts";
import { PageOrganisation } from "../src/pages/PageOrganisation.ts";
import { ContenuVue } from "../src/pages/PageSquelette.ts";
import { PageTableau } from "../src/pages/PageTableau.ts";
import { rendre } from "./rendu.ts";

const jamais = () => new Promise<never>(() => {});

// Seeds a failed read for the options of a page: the cache entry is in the error state with an ErreurApi of the given code.
function semer(client: QueryClient, options: { queryKey: readonly unknown[] }, code: string): void {
  client.getQueryCache().build(client, options as never).setState({
    status: "error",
    error: new ErreurApi(code as never),
    errorUpdateCount: 1,
    errorUpdatedAt: Date.now(),
    fetchStatus: "idle",
  } as never);
}

interface Page {
  nom: string;
  // Seeds the failure with the code and gives the element to render.
  monter: (client: QueryClient, code: string) => ReactElement;
}

const PAGES: Page[] = [
  {
    nom: "PageFiches",
    monter: (client, code) => {
      const lister = jamais as never;
      semer(client, optionsListeFiches(lister, "draft"), code);
      semer(client, optionsListeFiches(lister, "reviewed"), code);
      return h(PageFiches, { cycle: { lister, relire: jamais, publier: jamais } as never });
    },
  },
  {
    nom: "PageFiche",
    monter: (client, code) => {
      semer(client, optionsFiche(jamais as never, "s1"), code);
      return h(PageFiche, { id: "s1", lire: jamais as never, cycle: { lister: jamais, relire: jamais, publier: jamais } as never });
    },
  },
  {
    nom: "PageConviction",
    monter: (client, code) => {
      semer(client, optionsFiche(jamais as never, "s1"), code);
      return h(PageConviction, { conviction: { genre: "lead_cycle_h1", id: "s1" } as never, lire: jamais as never });
    },
  },
  {
    nom: "PageTableau",
    monter: (client, code) => {
      semer(client, optionsLeadCycle(jamais as never), code);
      return h(PageTableau, { source: { lire: jamais, creer: jamais, simulee: false } as never });
    },
  },
  {
    nom: "PageComptes",
    monter: (client, code) => {
      semer(client, optionsComptes(jamais as never), code);
      return h(PageComptes, { source: { lister: jamais } as never });
    },
  },
  {
    nom: "PageOrganisation",
    monter: (client, code) => {
      semer(client, optionsOrganisation(jamais as never), code);
      return h(PageOrganisation, { source: { lire: jamais } as never });
    },
  },
  {
    nom: "PageBigRoom",
    monter: (client, code) => {
      semer(client, optionsReleases(jamais as never), code);
      return h(PageBigRoom, { source: { lister: jamais } as never });
    },
  },
  {
    nom: "ContenuVue (home reader)",
    monter: (_client, code) => h(ContenuVue, { etat: { genre: "erreur", code } }),
  },
];

// Some read options (lead-cycle) have no `retryOnMount: false` of their own: without it the seeded failure is read again on mount and shown as loading.
const nettoyer = (html: string): string => html.replaceAll("&#x27;", "'");

test("each read page shows the Retry button next to the SERVER_UNREACHABLE alert, in both languages", () => {
  for (const page of PAGES) {
    for (const langue of ["en", "fr"] as const) {
      const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } });
      const html = nettoyer(rendre(h(QueryClientProvider, { client }, page.monter(client, "SERVER_UNREACHABLE")), langue));
      const c = catalogues[langue];
      assert.ok(html.includes(c["error.SERVER_UNREACHABLE"]!), `${page.nom} ${langue}: the translated message is shown`);
      assert.match(html, /<button[^>]*type="button"[^>]*>/, `${page.nom} ${langue}: a button`);
      assert.ok(html.includes(`>${c["page.retry"]}</button>`), `${page.nom} ${langue}: the Retry button is shown`);
    }
  }
});

test("each read page shows the Retry button for a failed database and a failed service (R-1108)", () => {
  for (const page of PAGES) {
    for (const code of ["INTERNAL", "DATABASE_UNAVAILABLE"]) {
      const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } });
      const html = nettoyer(rendre(h(QueryClientProvider, { client }, page.monter(client, code)), "en"));
      assert.ok(html.includes(catalogues.en[`error.${code}`]!), `${page.nom} ${code}: the message is shown`);
      assert.ok(html.includes(`>${catalogues.en["page.retry"]}</button>`), `${page.nom} ${code}: the Retry button is shown`);
    }
  }
});

test("no Retry button for a refusal of a right or of an input: it is not cured by trying again", () => {
  for (const page of PAGES) {
    for (const code of ["ROLE_REQUIRED", "INVALID_REQUEST"]) {
      const client = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } });
      const html = nettoyer(rendre(h(QueryClientProvider, { client }, page.monter(client, code)), "en"));
      assert.ok(html.includes(catalogues.en[`error.${code}`]!), `${page.nom} ${code}: the message is shown`);
      assert.ok(!html.includes(`>${catalogues.en["page.retry"]}</button>`), `${page.nom} ${code}: no Retry button`);
    }
  }
});

