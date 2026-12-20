// Amendment of the spec of need 1a (Q10; design, section "Exit codes, messages and labels"): the label of RELEASE_START_NO_FRIDAY, exact texts of the design
// table, in both catalogues; the page can show the code of a refusal of the proposal and of the write route. Written first by the tester agent.
import assert from "node:assert/strict";
import { test } from "node:test";

import { catalogues } from "../src/i18n/langue.ts";

// Review 251-1a, delta (point 2): the two messages raised by the page itself, exact texts, both catalogues.
test("bigRoom.error.RELEASE_DATES_MISSING and bigRoom.error.PROPOSAL_EMPTY hold their texts in both catalogues", () => {
  assert.equal(catalogues.en["bigRoom.error.RELEASE_DATES_MISSING"], "Give the start and the end of the release.");
  assert.equal(catalogues.fr["bigRoom.error.RELEASE_DATES_MISSING"], "Indiquez le début et la fin de la release.");
  assert.equal(catalogues.en["bigRoom.error.PROPOSAL_EMPTY"], "The release is too short for one whole iteration: no iteration is proposed.");
  assert.equal(catalogues.fr["bigRoom.error.PROPOSAL_EMPTY"], "La release est trop courte pour une itération entière : aucune itération n'est proposée.");
});

test("bigRoom.error.RELEASE_START_NO_FRIDAY holds the exact texts of the design, in both catalogues", () => {
  assert.equal(catalogues.en["bigRoom.error.RELEASE_START_NO_FRIDAY"], "No Friday falls between this start and the planned end of the first iteration: choose another start.");
  assert.equal(catalogues.fr["bigRoom.error.RELEASE_START_NO_FRIDAY"], "Aucun vendredi entre ce début et la fin prévue de la première itération : choisissez un autre début.");
});
