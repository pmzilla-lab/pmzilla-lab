// The check of a free name of the big room planning (ADR 0011, BR50): the same refusals as a written text, then the bound counted in characters after trimming.
import assert from "node:assert/strict";
import { test } from "node:test";

import { motifsDeNoms, verifierNomLibre } from "../src/index.ts";

const motifs = motifsDeNoms(["Zorglub Martin"]);

test("a name within its bound is accepted, spaces at both ends not counted", () => {
  assert.deepEqual(verifierNomLibre("  " + "N".repeat(40) + "  ", motifs, 40), { ok: true });
});

test("a name over its bound is refused with the count and the limit, counted in characters", () => {
  assert.deepEqual(verifierNomLibre("N".repeat(41), motifs, 40), { ok: false, reason: "too_long", count: 41, limit: 40 });
  assert.deepEqual(verifierNomLibre("😀".repeat(41), motifs, 40), { ok: false, reason: "too_long", count: 41, limit: 40 });
  assert.deepEqual(verifierNomLibre("😀".repeat(40), motifs, 40), { ok: true });
});

test("a sensitive name, a ticket key and an e-mail address are refused with their reason only", () => {
  assert.deepEqual(verifierNomLibre("Equipe Zorglub Martin", motifs, 60), { ok: false, reason: "sensitive_name" });
  assert.deepEqual(verifierNomLibre("release PROJ-1234", motifs, 60), { ok: false, reason: "ticket_key" });
  assert.deepEqual(verifierNomLibre("agnes.dupont@example.org", motifs, 60), { ok: false, reason: "email" });
});

test("a text longer than the written-text bound is refused with the bound of the name, not that of the text", () => {
  assert.deepEqual(verifierNomLibre("N".repeat(600), motifs, 60), { ok: false, reason: "too_long", count: 600, limit: 60 });
});
