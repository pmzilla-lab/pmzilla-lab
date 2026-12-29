// Unit test of what the page "Small numbers" drops after a save (masking-optional D6): no answer read under the former setting stays shown.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";

import { CLE_MOI } from "../src/api/comptes.ts";
import { dropReadData, SMALL_NUMBERS_KEY } from "../src/api/smallNumbers.ts";

test("after a save, a shown answer is emptied before it is read again, an unshown one is removed", async () => {
  const client = new QueryClient();
  let release: (value: string) => void = () => {};
  let reads = 0;
  const observer = new QueryObserver(client, {
    queryKey: ["shown"],
    queryFn: () => (reads++ === 0 ? Promise.resolve("former") : new Promise<string>((resolve) => (release = resolve))),
  });
  const unsubscribe = observer.subscribe(() => {});
  await observer.refetch({ cancelRefetch: false });
  client.setQueryData(["unshown"], "former");
  client.setQueryData(SMALL_NUMBERS_KEY, "setting");
  client.setQueryData(CLE_MOI, "caller");

  const dropped = dropReadData(client);
  assert.equal(observer.getCurrentResult().data, undefined, "the former answer is not shown while it is read again");
  assert.equal(client.getQueryData(["unshown"]), undefined);
  assert.equal(client.getQueryData(SMALL_NUMBERS_KEY), "setting");
  assert.equal(client.getQueryData(CLE_MOI), "caller");

  release("new");
  await dropped;
  assert.equal(observer.getCurrentResult().data, "new");
  unsubscribe();
  client.clear();
});
