// Tranche 0 of mothra-bigroom-preparation (task 5.2), second file of the tester agent of #722, added after the Opus review of the code, which found two
// defects the first file did not catch. The spec does not say how an invalid iteration length or a malformed date is refused: the strictest behaviour
// is written here (never to weaken). (1) proposerIterations never loops without end: a length that is absent, not an integer, or too short to give an
// iteration whose end (start + length - 3 days) is not before its start (so 2 or less) throws an Error whose message holds ITERATION_LENGTH_INVALID.
// (2) verifierCalendrier never returns { ok: true } on a malformed date (NaN, a format other than YYYY-MM-DD, an impossible date such as 2027-02-30),
// in the release or in an iteration: it answers { ok: false, reason } or throws, never ok. Each case runs in a child process with a short delay, so an
// endless loop fails the test with a timeout instead of blocking the suite.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { test } from "node:test";

const MODULE = new URL("../src/big-room/pur.ts", import.meta.url).href;

function executer(corps: string, delaiMs = 4000): { sortie: string; expire: boolean } {
  const script = `import * as m from ${JSON.stringify(MODULE)};\n${corps}`;
  const r = spawnSync(process.execPath, ["--input-type=module", "-e", script], { timeout: delaiMs, encoding: "utf8" });
  const expire = r.error !== undefined && (r.error as NodeJS.ErrnoException).code === "ETIMEDOUT";
  return { sortie: `${r.stdout}${r.stderr}`, expire };
}

const LONGUEURS: [string, string][] = [
  ["zero", "0"],
  ["negative", "-7"],
  ["two", "2"],
  ["one", "1"],
  ["not an integer", "1.5"],
  ["NaN", "NaN"],
  ["absent", "undefined"],
  ["a string", '"14"'],
];

for (const [nom, valeur] of LONGUEURS) {
  test(`proposal: an invalid length (${nom}) is refused with ITERATION_LENGTH_INVALID and never loops without end`, () => {
    const { sortie, expire } = executer(
      `try { m.proposerIterations({ debut: "2027-01-04", fin: "2027-02-12", longueur: ${valeur} }); console.log("RETURNED"); }` +
        ` catch (e) { console.log("THROWS:" + (e instanceof Error ? e.message : String(e))); }`,
    );
    assert.equal(expire, false, "proposerIterations did not return within the delay: endless loop");
    assert.match(sortie, /THROWS:.*ITERATION_LENGTH_INVALID/);
  });
}

const DATES_MAL_FORMEES: [string, string][] = [
  ["impossible date 2027-02-30", '"2027-02-30"'],
  ["month 13", '"2027-13-01"'],
  ["slashes", '"2027/01/04"'],
  ["day-first format", '"04-01-2027"'],
  ["no zero padding", '"2027-1-4"'],
  ["with a time", '"2027-01-04T00:00:00Z"'],
  ["empty string", '""'],
  ["text", '"NaN"'],
  ["undefined", "undefined"],
  ["a number", "20270104"],
];

function verdict(cas: string): { sortie: string; expire: boolean } {
  return executer(`try { const r = m.verifierCalendrier(${cas}); console.log(r.ok === true ? "OK" : "REFUSED"); } catch (e) { console.log("THROWS"); }`);
}

for (const [nom, d] of DATES_MAL_FORMEES) {
  test(`check: a malformed release start (${nom}) is never accepted`, () => {
    const { sortie, expire } = verdict(`{ debut: ${d}, fin: "2027-01-15", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }] }`);
    assert.equal(expire, false);
    assert.doesNotMatch(sortie, /^OK$/m);
  });
  test(`check: a malformed release end (${nom}) is never accepted`, () => {
    const { sortie, expire } = verdict(`{ debut: "2027-01-04", fin: ${d}, iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }] }`);
    assert.equal(expire, false);
    assert.doesNotMatch(sortie, /^OK$/m);
  });
  test(`check: a malformed iteration start (${nom}) is never accepted`, () => {
    const { sortie, expire } = verdict(`{ debut: "2027-01-04", fin: "2027-01-15", iterations: [{ debut: ${d}, fin: "2027-01-15" }] }`);
    assert.equal(expire, false);
    assert.doesNotMatch(sortie, /^OK$/m);
  });
  test(`check: a malformed iteration end (${nom}) is never accepted`, () => {
    const { sortie, expire } = verdict(`{ debut: "2027-01-04", fin: "2027-01-15", iterations: [{ debut: "2027-01-04", fin: ${d} }] }`);
    assert.equal(expire, false);
    assert.doesNotMatch(sortie, /^OK$/m);
  });
}

test("check: the control case of the child process accepts a well-formed calendar", () => {
  const { sortie, expire } = verdict(`{ debut: "2027-01-04", fin: "2027-01-15", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }] }`);
  assert.equal(expire, false);
  assert.match(sortie, /^OK$/m);
});