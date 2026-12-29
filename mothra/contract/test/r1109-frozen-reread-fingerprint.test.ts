// R-1109, review of 1b2cce4ee: a frozen sheet is stored in jsonb, which orders the keys of an object by their length, then by their bytes. Read again
// with nothing new to mask, it keeps its fingerprint. Also the two verdicts whose reasons of explanations stay empty. Written by the tester before the
// fix. Invented figures; no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import { masquerCorps } from "../src/regle-petits-nombres.ts";

type Body = Parameters<typeof masquerCorps>[0];
const jsonb = (v: unknown): unknown => {
  if (Array.isArray(v)) return v.map(jsonb);
  if (v === null || typeof v !== "object") return v;
  const keys = Object.keys(v).sort((a, b) => a.length - b.length || (a < b ? -1 : 1));
  return Object.fromEntries(keys.map((k) => [k, jsonb((v as Record<string, unknown>)[k])]));
};
const read = (body: unknown, threshold: number) => masquerCorps(jsonb(body) as Body, threshold) as unknown as {
  verdict: string;
  verdictReasons: unknown[];
  explanations: Array<{ state: string; reason?: string }>;
  method: { fingerprint: string };
};
const method = { hypothesis: "h2", thresholds: [], fingerprint: "stored-fingerprint" };
const value = (n: number) => ({ state: "value", value: n, items: n });
const NAMES = ["unplanned_work", "capacity", "dependencies"];
const HIDDEN = { state: "not_measurable", reason: "masked" };

for (const verdict of ["not_settled", "refuted"]) {
  test(verdict + " published at 5 with a masked explanation, stored in jsonb, read at 5: the reason and the fingerprint are unchanged", () => {
    const body = {
      verdict,
      verdictReasons: [{ explanation: "capacity", ...HIDDEN }],
      explanations: [
        { name: "unplanned_work", state: "ruled_out", measure: value(20) },
        { name: "capacity", ...HIDDEN, measure: { state: "masked", threshold: 5 } },
        { name: "dependencies", state: "ruled_out", measure: value(20) },
      ],
      method,
    };
    const answer = read(body, 5);
    assert.equal(answer.method.fingerprint, "stored-fingerprint");
    assert.equal(JSON.stringify(answer), JSON.stringify(jsonb(body)));
  });
}

test("confirmed, a measure masked at reading: the verdict reads masked and the reasons stay empty", () => {
  const explanations = NAMES.map((name) => ({ name, state: "ruled_out", measure: value(name === "capacity" ? 3 : 20) }));
  const answer = read({ verdict: "confirmed", verdictReasons: [], explanations, method }, 5);
  assert.equal(answer.verdict, "masked");
  assert.equal((answer as { verdictHidden?: string }).verdictHidden, "other_masking_setting");
  assert.deepEqual(answer.verdictReasons, []);
  assert.deepEqual([answer.explanations[1]!.state, answer.explanations[1]!.reason], ["not_measurable", "masked"]);
});

test("frozen masked at 5, read at 10: the reasons stay empty, and a ruled out explanation reads as one at the threshold", () => {
  const [out, at] = ["ruled_out", "not_ruled_out"].map((state) =>
    read({ verdict: "masked", verdictReasons: [], explanations: NAMES.map((name) => ({ name, state: name === "capacity" ? state : "ruled_out", measure: value(name === "capacity" ? 7 : 20) })), method }, 10),
  );
  for (const answer of [out!, at!]) {
    assert.equal(answer.verdict, "masked");
    assert.deepEqual(answer.verdictReasons, []);
  }
  assert.deepEqual(out!.explanations, at!.explanations);
});
