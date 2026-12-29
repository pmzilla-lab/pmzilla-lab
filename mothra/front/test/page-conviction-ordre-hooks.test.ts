// The conviction page calls every hook before any return (rules of hooks): the loading state of the search of the newest published sheet
// must not skip the second query, or the next render counts one hook more and React throws. Server rendering without a browser: the number of
// queries built in the cache is the number of useQuery calls of the render, and it must be the same while loading and once loaded.
// Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { CLE_LISTES_FICHES } from "../src/api/cycleFiche.ts";
import type { ListeurFiches } from "../src/api/cycleFiche.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { rendre } from "./rendu.ts";

const jamais: ListeurFiches = () => new Promise(() => {});
const lire = (() => new Promise(() => {})) as never;

function rendreAvec(client: QueryClient, listerFiches: ListeurFiches): string {
  return rendre(h(QueryClientProvider, { client }, h(PageConviction, { conviction: { genre: "lead_cycle_h1" }, lire, listerFiches })), "en");
}

test("loading then loaded: the same number of hooks, and the loading state is shown while the list is pending", () => {
  const enChargement = new QueryClient();
  const html = rendreAvec(enChargement, jamais);
  assert.ok(html.includes(catalogues.en["page.loading"]), "loading state while the list is pending");
  const requetes = enChargement.getQueryCache().getAll().length;

  const charge = new QueryClient();
  charge.setQueryData([...CLE_LISTES_FICHES, "published", "lead_cycle_h1"], []);
  const htmlCharge = rendreAvec(charge, jamais);
  assert.ok(!htmlCharge.includes(catalogues.en["page.loading"]), "no loading state once the list is there");
  assert.equal(requetes, charge.getQueryCache().getAll().length, "the loading render calls the same hooks as the loaded one");
});
