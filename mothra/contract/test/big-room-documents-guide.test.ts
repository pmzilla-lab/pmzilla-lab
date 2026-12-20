// Task 5.1 of mothra-bigroom-event-documents (task 5.3; requirements "Generated documents are composed from the release and its model only" and "The readiness review of the first version computes no status"; BR32, BR34): written first by the tester agent, without reading the code. Level U, invented values only (design
// BR35). Red by construction. Assumptions of the tester not settled by the spec, to confirm and never to weaken: the pure functions are exported by
// `contract/src/big-room/pur.ts` (package export `@mothra/contract/big-room`); every input shape is pinned in `big-room-documents-aide.ts`, the one place to
// correct if the closed schema of task 5.4 names a key otherwise.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SENTINELLE, catalogue, donnees, fonction } from "./big-room-documents-aide.ts";

// Assumed names: composerGuide(donnees, role) -> { role, milestones: [{ milestone, date, necessity }], sessions }, composerListeDeControle(donnees) ->
// { criteria: [{ criterion, checked: false }] }; the Markdown renderings take the composed document and one catalogue.

test("Guide of a role: the milestones carried by that role with their dates (a milestone of the model holds no level, D2 of the review of 253), and nothing else", () => {
  const g = fonction("composerGuide")(donnees(), "productLead");
  assert.equal(g.role, "productLead");
  assert.deepEqual(g.milestones.map((m: any) => [m.milestone, m.date, m.necessity]), [["rankedList", "2027-02-15", "mandatory"]]);
  assert.ok(g.milestones.every((m: any) => !("level" in m)), "no level is invented for a milestone");
  assert.ok(!JSON.stringify(g).includes(SENTINELLE));
});

test("Guide: a role with no milestone still gets its sessions of the agenda, and an inactive role is refused as unknown", () => {
  const g = fonction("composerGuide")(donnees(), "teamFacilitator");
  assert.deepEqual(g.milestones, []);
  assert.ok(g.sessions.some((x: any) => x.session === "planReview"));
  const composer = fonction("composerGuide");
  assert.throws(() => composer(donnees(), "groupRepresentative"));
});

test("Checklist template: the criteria of the model with empty boxes, and no count, share or status", () => {
  const l = fonction("composerListeDeControle")(donnees());
  assert.deepEqual(l.criteria.map((c: any) => [c.criterion, c.checked]), [["criterionOne", false], ["criterionTwo", false]]);
  const texte = JSON.stringify(l);
  assert.ok(!/status|share|count|percent|ratio/i.test(texte));
  const md = fonction("listeEnMarkdown")(l, catalogue("en")) as string;
  assert.equal(md.split("\n").filter((x) => /^- \[ \]/.test(x)).length, 2);
  assert.ok(!/\[x\]/i.test(md) && !/\d+\s*%/.test(md));
});

test("One language: the Markdown of the agenda in French holds French texts of the catalogue only, in English English only", () => {
  const d = donnees();
  const fr = fonction("agendaEnMarkdown")(d.agenda, catalogue("fr")) as string;
  const en = fonction("agendaEnMarkdown")(d.agenda, catalogue("en")) as string;
  assert.ok(/fr\|/.test(fr) && !/en\|/.test(fr));
  assert.ok(/en\|/.test(en) && !/fr\|/.test(en));
  assert.match(fr, /09:00/);
});

test("Markdown of the guide and of the annual calendar: dates and catalogue texts, nothing from the sentinel, no team", () => {
  const d = donnees();
  const g = fonction("guideEnMarkdown")(fonction("composerGuide")(d, "productLead"), catalogue("en")) as string;
  assert.match(g, /2027-02-15/);
  const cal = fonction("calendrierAnnuelEnMarkdown")(d, catalogue("en")) as string;
  assert.match(cal, /2027-02-08/);
  assert.ok(!g.includes(SENTINELLE) && !cal.includes(SENTINELLE));
});

test("the functions take the data and one catalogue as arguments: no global state, same answer twice", () => {
  const f = fonction("composerGuide");
  assert.deepEqual(f(donnees(), "organiser"), f(donnees(), "organiser"));
});
