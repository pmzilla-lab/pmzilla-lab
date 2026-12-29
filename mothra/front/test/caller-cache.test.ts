// Unit test of the change of identifier (R-1112), invented name only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";

import { dropPreviousCallerAnswers } from "../src/api/callerCache.ts";

test("after a change of identifier, no answer of the previous caller stays: a shown one is emptied and read again, an unused one is removed", async () => {
  const client = new QueryClient();
  let name: string | undefined = "Atelier Test";
  const options = { queryKey: ["sheets", "published", "lead_cycle_h1"], queryFn: async () => name ?? "Team 1" };
  const shown = new QueryObserver(client, options);
  const leave = shown.subscribe(() => undefined);
  await client.fetchQuery(options);
  client.setQueryData(["organisation"], "Atelier Test");
  name = undefined;
  dropPreviousCallerAnswers(client);
  assert.notEqual(shown.getCurrentResult().data, "Atelier Test");
  assert.equal(client.getQueryData(["organisation"]), undefined);
  await client.ensureQueryData(options);
  assert.equal(shown.getCurrentResult().data, "Team 1");
  leave();
});
