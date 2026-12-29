// Change mothra-team-names-agile-lead: the readings that can carry a team name declare their caller, and nothing read for a former caller stays.
// Invented team name only; the fetch is injected, no network.
import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { QueryClient } from "@tanstack/react-query";

import { dropPreviousCallerAnswers } from "../src/api/callerCache.ts";
import { EN_TETE_UTILISATEUR, lireLeadCycleHttp, readBacklogHttp } from "../src/api/http.ts";
import { CLE_IDENTIFIANT } from "../src/api/identifiant.ts";
import { lireVue } from "../src/api/vue.ts";

const NAME = "Équipe Exemple";
const stored = new Map<string, string>();
(globalThis as { window?: unknown }).window = { localStorage: { getItem: (key: string) => stored.get(key) ?? null } };
afterEach(() => stored.clear());

// A server that names the team to `lead-a` only; it records the header of each request.
const callers: Array<string | undefined> = [];
const server = (async (url: string, options: RequestInit = {}) => {
  const caller = (options.headers as Record<string, string>)[EN_TETE_UTILISATEUR];
  callers.push(caller);
  const team = caller === "lead-a" ? { team: NAME } : {};
  const body = url.startsWith("/api/views/")
    ? { view: "v_x", threshold: null, columns: [], rows: [], sources: [] }
    : { threshold: null, dataDate: "2026-10-05", product: [], teams: [{ ...team, teamId: "t1", points: [] }] };
  return new Response(JSON.stringify(body), { status: 200 });
}) as unknown as typeof fetch;

const readAll = async () => {
  await lireLeadCycleHttp(server);
  await readBacklogHttp({ team: undefined, from: undefined, to: undefined }, server);
  await lireVue("v_x", server);
};

test("an identifier saved in the browser goes with the two dashboards and a view", async () => {
  callers.length = 0;
  stored.set(CLE_IDENTIFIANT, "lead-a");
  await readAll();
  assert.deepEqual(callers, ["lead-a", "lead-a", "lead-a"]);
});

test("no identifier saved: no header is sent", async () => {
  callers.length = 0;
  await readAll();
  assert.deepEqual(callers, [undefined, undefined, undefined]);
});

test("caller changed on the same page: the dashboard is asked again and holds no name", async () => {
  const client = new QueryClient();
  const query = { queryKey: ["lead_cycle"], queryFn: () => lireLeadCycleHttp(server), staleTime: Infinity };
  stored.set(CLE_IDENTIFIANT, "lead-a");
  assert.ok(JSON.stringify(await client.fetchQuery(query)).includes(NAME));
  callers.length = 0;
  stored.set(CLE_IDENTIFIANT, "author-a");
  dropPreviousCallerAnswers(client);
  assert.ok(!JSON.stringify(await client.fetchQuery(query)).includes(NAME));
  assert.deepEqual(callers, ["author-a"]);
  client.clear();
});
