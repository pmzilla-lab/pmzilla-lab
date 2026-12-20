// Review 253 (P5): the documents route no longer sends a level on a milestone (D2, R-20261216-74); the front client must accept such an answer. Level U with an
// injected fetch, no network. Red until the client stops requiring the level of a milestone.
import assert from "node:assert/strict";
import { test } from "node:test";

import { sourceEvenementHttp } from "../src/api/bigRoom.ts";

const json = (corps: unknown, status = 200) => new Response(JSON.stringify(corps), { status, headers: { "content-type": "application/json" } });

const REPONSE = {
  release: { id: "12" },
  eventDate: "2028-05-08",
  sequence: 0,
  timeZone: "UTC",
  mode: null,
  rules: [],
  days: [],
  milestones: [{ milestone: "announcement", role: "organiser", date: "2028-04-10", necessity: "mandatory", code: null }],
  syncs: [],
  readiness: { date: "2028-05-01", criteria: [] },
  roles: ["organiser"],
};

test("the documents answer is accepted when a milestone carries no level", async () => {
  const appeler = (async () => json(REPONSE)) as unknown as typeof fetch;
  const issue = await sourceEvenementHttp(() => "lead-a", appeler).lireDocuments!("12", "guide");
  assert.equal(issue.ok, true, JSON.stringify(issue));
});
