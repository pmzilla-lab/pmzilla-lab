// Unit test: the review action sends the content the reviewer read (R-912, droits B3).
import assert from "node:assert/strict";
import { test } from "node:test";

import { sourceCycleFicheHttp } from "../src/api/http.ts";

test("the review source sends the content read", async () => {
  const sent: unknown[] = [];
  const call = (async (_url: unknown, init?: RequestInit) => {
    sent.push(JSON.parse(String(init?.body)));
    return new Response("{}", { status: 200 });
  }) as typeof fetch;
  const read = { managementQuestion: "predictability" as const, effect: { text: "Effect.", lang: "en" as const }, cause: { text: "Cause.", lang: "en" as const } };
  assert.deepEqual(await sourceCycleFicheHttp(() => "agile-lead-2", call).relire("1", read), { ok: true });
  assert.deepEqual(sent, [read]);
});
