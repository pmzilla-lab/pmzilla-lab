// mothra-bigroom-role-notice (R-1113), task 1.1: the navigation names the account role the big room planning needs. One test per scenario of the
// requirement "The navigation names the role the big room planning needs". Written first by the tester agent, red before the front code.
// The whole shell is rendered, so no property name of the navigation is assumed; the class "nav-note" is the one of design D2.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import postcss from "postcss";

import { Application } from "../src/Application.ts";
import { CLE_MOI, lireMoiHttp, optionsMoi } from "../src/api/comptes.ts";
import type { Moi } from "../src/api/comptes.ts";
import type { SourceBigRoom } from "../src/api/bigRoom.ts";
import type { SourceCycleFiche } from "../src/api/cycleFiche.ts";
import type { SourceLeadCycle } from "../src/api/leadCycle.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { rendre } from "./rendu.ts";

const PHRASE: Record<Langue, string> = {
  fr: "Big room planning : rôle Agile Lead nécessaire.",
  en: "Big room planning: Agile Lead role required.",
};
const LIEN = /href="#\/big-room"/;
const NOTE = /<p class="nav-note">([^<]*)<\/p>/g;

// The sources are only given, never called: the server rendering runs no query.
const BIG_ROOM = {} as SourceBigRoom;
const CYCLE = {} as SourceCycleFiche;
const TABLEAU: SourceLeadCycle = { lire: async () => { throw new Error("unused"); }, creer: async () => { throw new Error("unused"); }, simulee: false };

const COMPTES: Record<string, Moi> = {
  "admin-a": { id: "admin-a", roles: ["admin"], admin: true },
  "lead-a": { id: "lead-a", roles: ["agile_lead", "author"], admin: false },
  "guest-a": { id: "guest-a", roles: [], admin: false },
};

const json = (corps: unknown, statut = 200): Response => new Response(JSON.stringify(corps), { status: statut, headers: { "content-type": "application/json" } });

// GET /api/me for the identifier typed: the account, 400 without identifier, 403 for an unknown one.
const serveur = (identifiant: string | undefined): typeof fetch => (async () => {
  if (identifiant === undefined) return json({ error: "INVALID_REQUEST" }, 400);
  const compte = COMPTES[identifiant];
  return compte === undefined ? json({ error: "UNKNOWN_USER" }, 403) : json(compte);
}) as unknown as typeof fetch;

const lecteur = (identifiant: string | undefined, appeler: typeof fetch = serveur(identifiant)) => () => lireMoiHttp(() => identifiant, appeler);

const nouveauClient = (): QueryClient => new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });

function coquille(client: QueryClient, lireMoi: () => Promise<Moi>, langue: Langue, props: Partial<Parameters<typeof Application>[0]> = {}): string {
  return rendre(h(QueryClientProvider, { client }, h(Application, { langueInitiale: langue, ecranInitial: "squelette", lireMoi, bigRoom: BIG_ROOM, tableau: TABLEAU, cycle: CYCLE, ...props })), langue);
}

// The shell once the reading of the caller has ended, well or badly.
async function ecran(identifiant: string | undefined, langue: Langue = "en", props: Partial<Parameters<typeof Application>[0]> = {}): Promise<string> {
  const client = nouveauClient();
  const lireMoi = lecteur(identifiant);
  await client.prefetchQuery(optionsMoi(lireMoi));
  return coquille(client, lireMoi, langue, props);
}

const notes = (html: string): string[] => [...html.matchAll(NOTE)].map((m) => m[1]!);

function laPhrase(html: string, langue: Langue, cas: string): void {
  assert.deepEqual(notes(html), [PHRASE[langue]], `${cas}: the sentence, once`);
  assert.doesNotMatch(html, LIEN, `${cas}: no link to the big room`);
}

test("Administrator without the role: the sentence in French and in English, no link", async () => {
  laPhrase(await ecran("admin-a", "fr"), "fr", "admin-a");
  laPhrase(await ecran("admin-a", "en"), "en", "admin-a");
});

test("Account without any role: the sentence, no link", async () => {
  laPhrase(await ecran("guest-a"), "en", "guest-a");
});

test("No identifier typed (400 INVALID_REQUEST): the sentence, no link", async () => {
  laPhrase(await ecran(undefined), "en", "no identifier");
});

test("Unknown identifier (403 UNKNOWN_USER): the sentence, no link", async () => {
  laPhrase(await ecran("nobody-z"), "en", "nobody-z");
});

test("Role held: the entry, a link, and no sentence", async () => {
  const html = await ecran("lead-a");
  assert.match(html, LIEN);
  assert.deepEqual(notes(html), []);
  assert.ok(!html.includes(PHRASE.en));
});

test("Caller not read (no answer yet, no server, access key, database): neither the sentence nor the entry", async () => {
  const rien = (html: string, cas: string): void => {
    assert.ok(!html.includes(PHRASE.en), `${cas}: no sentence`);
    assert.deepEqual(notes(html), [], cas);
    assert.doesNotMatch(html, LIEN, cas);
  };
  rien(coquille(nouveauClient(), lecteur("guest-a"), "en"), "not answered yet");
  const echecs: Array<[string, typeof fetch]> = [
    ["SERVER_UNREACHABLE", (async () => { throw new TypeError("Failed to fetch"); }) as unknown as typeof fetch],
    ["ACCESS_KEY_REQUIRED", (async () => json({ error: "ACCESS_KEY_REQUIRED" }, 401)) as unknown as typeof fetch],
    ["DATABASE_UNAVAILABLE", (async () => json({ error: "DATABASE_UNAVAILABLE" }, 503)) as unknown as typeof fetch],
  ];
  for (const [code, appeler] of echecs) {
    const client = nouveauClient();
    const lireMoi = lecteur("guest-a", appeler);
    await client.prefetchQuery(optionsMoi(lireMoi));
    // The case is the one the scenario names, not another error.
    assert.equal((client.getQueryState(CLE_MOI)?.error as { code?: string } | null)?.code, code);
    rien(coquille(client, lireMoi, "en"), code);
  }
});

test("Big room not delivered: neither the sentence nor the entry", async () => {
  const html = await ecran("guest-a", "en", { bigRoom: undefined });
  assert.ok(!html.includes(PHRASE.en));
  assert.deepEqual(notes(html), []);
  assert.doesNotMatch(html, LIEN);
});

test("Plain sentence at the place of the entry: a paragraph under Tools, after the sheets, with no link, button or tabindex", async () => {
  const html = await ecran("guest-a");
  const nav = /<nav class="nav-liste"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? "";
  const paragraphe = /<p\b[^>]*class="nav-note"[^>]*>[\s\S]*?<\/p>/.exec(nav)?.[0];
  assert.ok(paragraphe, "a paragraph nav-note in the navigation");
  assert.doesNotMatch(paragraphe, /<a\b|<button\b|tabindex|role="alert"/);
  const titre = nav.indexOf(">Tools</p>");
  const fiches = nav.indexOf('href="#/fiches"');
  assert.ok(titre >= 0 && fiches > titre && nav.indexOf(paragraphe) > fiches, "Tools, then Sheets in progress, then the sentence");
});

test("Plain sentence alone in the group: the heading Tools is still shown (design D1)", async () => {
  const html = await ecran("guest-a", "en", { tableau: undefined, cycle: undefined });
  const titre = html.indexOf(">Tools</p>");
  assert.ok(titre >= 0, "heading Tools");
  assert.ok(html.indexOf('<p class="nav-note">') > titre, "the sentence under it");
});

test("Address typed without the role: the home, with the sentence in the navigation", async () => {
  const html = await ecran("guest-a", "en", { ecranInitial: "bigRoom" });
  assert.match(html, /<a href="#\/" class="nav-entree nav-entree-courante" aria-current="page">/);
  laPhrase(html, "en", "#/big-room");
});

test("Collapsed column: the sentence is hidden by the collapsed class only", () => {
  const feuille = postcss.parse(readFileSync(new URL("../src/styles/styles.css", import.meta.url), "utf8"));
  const caches: string[] = [];
  feuille.walkDecls("display", (d) => {
    const regle = d.parent as unknown as { selectors?: string[] };
    if (d.value === "none") caches.push(...(regle.selectors ?? []).filter((s) => s.includes(".nav-note")));
  });
  assert.deepEqual(caches, [".nav-laterale-repliee .nav-note"]);
});
