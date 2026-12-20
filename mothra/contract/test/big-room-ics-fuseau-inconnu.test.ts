// Defect 2 of slice G (change mothra-bigroom-slice-g-fixes; requirement "A calendar file whose time zone the browser does not know is refused with its own
// message", scenario "Unknown zone signalled by the composition"): written first by the tester agent. Level U, invented values only. Red until composerIcs checks
// the zone before composing. Assumption of the tester, not settled by the spec (the design leaves "typed result or typed error" to the task): the case may be
// signalled by a thrown error or by a returned object, provided the code `TIME_ZONE_UNSUPPORTED` is the `code`, `error` or `message` of it; what is never accepted
// is a raw RangeError of the date library, or a file composed.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SENTINELLE, catalogue, donnees, fonction } from "./big-room-documents-aide.ts";

const CODE = "TIME_ZONE_UNSUPPORTED";
// A zone of the right form (Area/Location) that no date library knows.
const FUSEAU_INCONNU = "Zz/Fuseau_Inconnu_Synthetique";

type Issue = { levee: unknown } | { retour: unknown };
function essayer(d: Record<string, any>, quoi: "invitations" | "annual-calendar"): Issue {
  try {
    return { retour: fonction("composerIcs")(d, catalogue("en"), quoi) };
  } catch (erreur) {
    return { levee: erreur };
  }
}
function codeSignale(i: Issue): string | undefined {
  const v = "levee" in i ? i.levee : i.retour;
  if (typeof v === "string") return undefined; // a composed file
  if (v !== null && typeof v === "object") {
    const o = v as Record<string, unknown>;
    for (const cle of ["code", "error", "message"]) if (o[cle] === CODE) return CODE;
  }
  return undefined;
}

for (const quoi of ["invitations", "annual-calendar"] as const) {
  test(`Unknown zone signalled by the composition (${quoi}): the code ${CODE} is signalled, no raw RangeError escapes, no file is composed`, () => {
    const i = essayer(donnees({ timeZone: FUSEAU_INCONNU }), quoi);
    if ("levee" in i) assert.ok(!(i.levee instanceof RangeError), "a raw RangeError of the date library escapes");
    assert.equal(codeSignale(i), CODE, `the composition must signal ${CODE}, got ${JSON.stringify("levee" in i ? String(i.levee) : i.retour)?.slice(0, 120)}`);
    if ("retour" in i) assert.notEqual(typeof i.retour, "string", "a calendar file was composed for an unknown zone");
  });
}

test("a known zone is unchanged: the file is composed, times converted to UTC, and the sentinel never appears", () => {
  const i = essayer(donnees({ timeZone: "Europe/Paris" }), "invitations");
  assert.ok("retour" in i && typeof i.retour === "string", "a known zone must give a file");
  assert.match(i.retour as string, /DTSTART:20270308T080000Z/);
  assert.ok(!(i.retour as string).includes(SENTINELLE));
});

test("the zone UTC is known: the file is composed", () => {
  const i = essayer(donnees({ timeZone: "UTC" }), "annual-calendar");
  assert.ok("retour" in i && typeof i.retour === "string");
});
