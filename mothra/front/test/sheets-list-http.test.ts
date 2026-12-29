// Unit tests of the list of one kind over HTTP (R-1112), invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { EN_TETE_UTILISATEUR, listerFichesHttp } from "../src/api/http.ts";

const entry = { id: "4", chart: "lead_cycle_h1", scope: "team.0123456789abcdef", dataDate: "2026-12-20", state: "published", verdict: "confirmed", teamNumber: 1 };

async function list(genre: "lead_cycle_h1" | undefined, body: unknown) {
  const calls: Array<{ url: string; user: string | undefined }> = [];
  const fake = (async (url: string, init: { headers: Record<string, string> }) => {
    calls.push({ url, user: init.headers[EN_TETE_UTILISATEUR] });
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  }) as unknown as typeof fetch;
  return { entries: await listerFichesHttp("published", fake, genre, () => "lead-a"), calls };
}

test("a list of one kind sends the kind and the caller, and keeps the verdict, the number and the mention of older sheets", async () => {
  const { entries, calls } = await list("lead_cycle_h1", { sheets: [entry], more: true });
  assert.deepEqual(calls, [{ url: "/api/sheets?state=published&chart=lead_cycle_h1", user: "lead-a" }]);
  assert.deepEqual([...entries], [entry]);
  assert.equal(entries.more, true);
});

test("a list of a state sends neither a kind nor the caller", async () => {
  const { entries, calls } = await list(undefined, { sheets: [] });
  assert.deepEqual(calls, [{ url: "/api/sheets?state=published", user: undefined }]);
  assert.equal(entries.more, undefined);
});
