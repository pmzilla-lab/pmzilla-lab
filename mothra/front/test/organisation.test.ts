// Unit tests of the organisation page of the front (mothra-bigroom-release-calendar, need 1b, task 3.17; BR45): the address, the link under the Settings entry,
// the client of the six routes (a fake fetch, no network), the text of a refused name, and the page in its first render. Own tests of the code of the task.
import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import { createIntl } from "react-intl";

import { ecranDuHash } from "../src/Application.ts";
import { ADRESSE_ORGANISATION } from "../src/api/adresse.ts";
import { sourceOrganisationHttp } from "../src/api/organisation.ts";
import { messageDuRefus } from "../src/i18n/bigRoom.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageOrganisation } from "../src/pages/PageOrganisation.ts";
import { LIENS_REGLAGES } from "../src/pages/PageReglages.ts";
import { cleTitreEcran } from "../src/titreDocument.ts";
import { rendre } from "./rendu.ts";

const reponse = (corps: unknown, statut = 200): Response => new Response(JSON.stringify(corps), { status: statut, headers: { "content-type": "application/json" } });

test("the organisation address is a screen of its own, titled by the page heading, listed under the Settings entry", () => {
  assert.equal(ecranDuHash(ADRESSE_ORGANISATION), "organisation");
  assert.equal(cleTitreEcran("organisation"), "bigRoom.admin.products.title");
  assert.deepEqual(LIENS_REGLAGES.map((l) => l.adresse), [ADRESSE_ORGANISATION, "#/comptes", "#/reglages/petits-nombres"]);
});

test("the source reads the page and keeps the team name only when the server gave it", async () => {
  const appeler = (async () =>
    reponse({
      products: [{ id: "1", name: "P1", retired: false, valueStreams: [{ id: "2", name: "VS1", retired: false, teams: ["team-a"] }] }],
      teams: [{ id: "team-b", teamNumber: 1, valueStreamId: null }, { id: "team-a", name: "A", valueStreamId: "2" }],
    })) as typeof fetch;
  const lue = await sourceOrganisationHttp(() => "admin-a", appeler).lire();
  assert.equal(lue.products[0]?.valueStreams[0]?.teams[0], "team-a");
  assert.equal(lue.teams[0]?.name, undefined);
  assert.equal(lue.teams[1]?.name, "A");
  // mothra-bigroom-team-labels (R-1114): a team without a name keeps its number, a named one has none.
  assert.deepEqual(lue.teams[0], { id: "team-b", teamNumber: 1, valueStreamId: null });
  assert.deepEqual(lue.teams[1], { id: "team-a", name: "A", valueStreamId: "2" });
});

test("the source writes with the caller header and the body of the route, and returns the code of a refusal with the detail of a refused name", async () => {
  const appels: Array<{ url: string; init: RequestInit }> = [];
  let suite: Response = reponse({ id: "7" });
  const appeler = (async (url: string, init: RequestInit) => {
    appels.push({ url, init });
    return suite;
  }) as unknown as typeof fetch;
  const source = sourceOrganisationHttp(() => "admin-a", appeler);
  assert.deepEqual(await source.creerProduit("P1"), { ok: true });
  assert.equal(appels[0]?.url, "/api/organisation/products");
  assert.equal(appels[0]?.init.body, JSON.stringify({ name: "P1" }));
  assert.equal((appels[0]?.init.headers as Record<string, string>)["x-mothra-user"], "admin-a");
  await source.rattacher("team-a", "2");
  assert.equal(appels[1]?.url, "/api/organisation/teams/team-a");
  assert.equal(appels[1]?.init.body, JSON.stringify({ valueStreamId: "2" }));
  await source.retirerValueStream("2");
  assert.equal(appels[2]?.init.body, JSON.stringify({ retired: true }));
  suite = reponse({ error: "TEXT_REFUSED", field: "name", reason: "too_long", count: 61, limit: 60 }, 400);
  assert.deepEqual(await source.creerProduit("x"), { ok: false, code: "TEXT_REFUSED", reason: "too_long", count: 61, limit: 60 });
  suite = reponse({ error: "PRODUCT_NAME_EXISTS" }, 409);
  assert.deepEqual(await source.creerValueStream("1", "x"), { ok: false, code: "PRODUCT_NAME_EXISTS" });
});

test("the text of a refusal: a refused name by its reason with the count and the limit, a code by its label, an unknown code as the internal error", () => {
  const intl = createIntl({ locale: "en", messages: catalogues.en });
  assert.equal(messageDuRefus(intl, { code: "TEXT_REFUSED", reason: "too_long", count: 61, limit: 60 }), "Text refused: 61 characters, 60 at most.");
  assert.equal(messageDuRefus(intl, { code: "PRODUCT_NAME_EXISTS" }), catalogues.en["bigRoom.error.PRODUCT_NAME_EXISTS"]);
  assert.equal(messageDuRefus(intl, { code: "SOMETHING_ELSE" }), catalogues.en["error.INTERNAL"]);
});

test("the page shows one level-one heading, the two forms and the teams heading, in each language", () => {
  for (const langue of ["en", "fr"] as const) {
    const client = new QueryClient();
    const source = { lire: () => new Promise<never>(() => {}) } as unknown as Parameters<typeof PageOrganisation>[0]["source"];
    const html = rendre(h(QueryClientProvider, { client }, h(PageOrganisation, { source })), langue);
    const c = catalogues[langue];
    assert.equal((html.match(/<h1\b/g) ?? []).length, 1, langue);
    for (const cle of ["bigRoom.admin.products.title", "bigRoom.admin.product.name", "bigRoom.admin.valueStream.name", "bigRoom.admin.teams.heading"]) {
      assert.ok(html.replaceAll("&#x27;", "'").includes(c[cle]!), `${langue} ${cle}`);
    }
  }
});
