// Task 19.5 (A8): the sheet screen renders the reduced form from the catalogues: the throughput positions, the states of the explanations and of
// the signal, the coverage state, the label `reduced_form`, and `synthetic_dataset_notice` when the answer's code `dataset` is synthetic. The body is
// the real output of the contract on synthetic views with sentinel counts, then reduced by the contract: the screen computes nothing.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { reduceToStatistics } from "@mothra/contract";

import type { ReponseFiche } from "../src/api/fiche.ts";
import { Fiche } from "../src/composants/Fiche.ts";
import { ContenuTableau } from "../src/pages/PageTableau.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { choixRadio, rendre, texte as texteDuMarquage } from "./rendu.ts";
import { MODE_REEL_NOMS, MODE_SYNTHETIQUE_NOMS, corpsReel, reponseCompleteDesEquipes, reponseDesEquipes } from "./reponses-contrat.ts";
import type { SpecEquipe } from "./reponses-contrat.ts";

const S = 7919; // sentinel count

// The body is the contract's, from the synthetic rows of the contract module with the sentinel counts (19.9, R-20261105-29): the items of the
// three quarters hold S, the throughput of the judged quarter is `debitJuge`, the ready queue and the blocked count hold 6007.
function fiche(chart: "lead_cycle_h5" | "lead_cycle_h1", dataset: "synthetic" | "real", debitJuge = S): ReponseFiche {
  const corps = corpsReel(chart, { effectifs: [S, S, S], debitJuge, filePrete: 6007, blocage: { effectif: S, bloques: 6007, partPourcent: 30 } });
  const avecJeu = { ...corps, dataset };
  return {
    ...(dataset === "real" ? reduceToStatistics(avecJeu) : avecJeu),
    id: "reduite-1",
    state: "draft",
    managementQuestion: "predictability",
    effect: { text: "Invented effect.", lang: "en" },
    cause: { text: "Invented cause.", lang: "en" },
  } as ReponseFiche;
}

function lu(f: ReponseFiche, langue: Langue): string {
  return texteDuMarquage(rendre(h(Fiche, { fiche: f, methodeOuverte: true }), langue)).replaceAll("&#x27;", "'");
}

const en = catalogues.en;
const fr = catalogues.fr;

// The sentinel counts of `fiche()` (7919 per quarter, 23757 for the pooled year, 6007 for the ready queue and the blocked count), with or without
// a separator of thousands (comma, point, space, thin or no-break space): the display groups the digits, so the raw digits alone would never match.
const COMPTES_SENTINELLES = /7[,.\s  ]?919|23[,.\s  ]?757|6[,.\s  ]?007/;

test("the labels of D29 for the reduced form are in both catalogues, as the design writes them", () => {
  assert.equal(en["fiche.position.throughput_within_band"], "throughput within the band");
  assert.equal(en["fiche.position.throughput_under_floor"], "throughput under the floor");
  assert.equal(en["fiche.position.throughput_under_low_floor"], "throughput under the low floor");
  assert.equal(en["fiche.coverageState.coverage_sufficient"], "coverage sufficient");
  assert.equal(en["fiche.coverageState.coverage_insufficient"], "coverage insufficient");
  assert.equal(en["fiche.coverageState.coverage_masked"], "coverage masked");
  assert.equal(en["fiche.limit.reduced_form"], "reduced form: statistics and states only, no counts");
  assert.equal(en["fiche.signal.notRaised"], "No attachment signal");
  assert.equal(en["fiche.syntheticNotice"], "On the synthetic dataset, not on real data.");
  assert.equal(fr["fiche.position.throughput_under_floor"], "débit sous le plancher");
  assert.equal(fr["fiche.limit.reduced_form"], "forme réduite : statistiques et états seulement, sans effectifs");
  assert.equal(fr["fiche.syntheticNotice"], "Sur le jeu synthétique, pas sur des données réelles.");
});

for (const langue of ["en", "fr"] as const) {
  test(`a reduced F-H5 body rendered in ${langue}: positions, coverage state, reduced form, signal state; no count, no fallback`, () => {
    const t = lu(fiche("lead_cycle_h5", "real"), langue);
    const c = catalogues[langue];
    assert.ok(t.includes(c["fiche.position.throughput_within_band"]));
    assert.ok(t.includes(c["fiche.coverageState.coverage_sufficient"]));
    assert.ok(t.includes(c["fiche.limit.reduced_form"]));
    assert.ok(t.includes(c["fiche.signal.notRaised"]));
    assert.ok(!t.includes(c["fiche.syntheticNotice"]), "no synthetic notice on real data");
    assert.doesNotMatch(t, /7919|6007/);
    assert.doesNotMatch(t, COMPTES_SENTINELLES, "no sentinel count, whatever the grouping of the digits");
    assert.doesNotMatch(t, /not available|non disponible/);
  });

  test(`a reduced F-H5 body with a judged quarter under the floor shows that position in ${langue}`, () => {
    const t = lu(fiche("lead_cycle_h5", "real", 1000), langue);
    assert.ok(t.includes(catalogues[langue]["fiche.position.throughput_under_low_floor"]));
    assert.doesNotMatch(t, /7919|6007/);
    assert.doesNotMatch(t, COMPTES_SENTINELLES, "no sentinel count, whatever the grouping of the digits");
  });

  test(`a synthetic body is complete and carries the notice next to the verdict and on the method face in ${langue}`, () => {
    const f = fiche("lead_cycle_h5", "synthetic");
    const marquage = rendre(h(Fiche, { fiche: f, methodeOuverte: true }), langue);
    const notice = catalogues[langue]["fiche.syntheticNotice"];
    assert.equal(marquage.split(notice).length - 1, 2, "the notice appears twice: next to the verdict and on the method face");
    assert.ok(!lu(f, langue).includes(catalogues[langue]["fiche.limit.reduced_form"]));
    // Witness of the absences above: the complete body shows a sentinel count, in the grouping of the language.
    assert.match(lu(f, langue), COMPTES_SENTINELLES);
  });
}

// Q48 (a) of R-20261031-19: on real data the creation form does not offer the sheet of hypothesis 5, and offers the other; on the synthetic
// dataset it offers both. No raw error: the form simply holds one choice less.
// The answers of the dashboard are those of the contract (19.9, R-20261105-29): one team served on the synthetic dataset or on real data.
const EQUIPE: SpecEquipe = { nom: "team-a", effectifs: [30, 30, 30], statistiques: { lm: 15, lp: 30, cm: 10, cp: 20 } };

function formulaire(dataset: "synthetic" | "real", langue: Langue = "en"): string {
  const donnees = reponseDesEquipes([EQUIPE], dataset === "real" ? MODE_REEL_NOMS : MODE_SYNTHETIQUE_NOMS);
  return rendre(
    h(ContenuTableau, { reponse: donnees, portee: "team-a", surPortee: () => undefined, fiche: { genre: "formulaire" }, surFaire: () => undefined, surCreer: () => undefined, simulee: false }),
    langue,
  ).replaceAll("&#x27;", "'");
}

// R-20261101-40 (lot 3d, D18): hypothesis 5 is shown disabled with its reason on real data instead of hidden; the assertion stays as strict
// (no enabled hypothesis 5 choice on real data).
test("the creation form does not offer hypothesis 5 on real data, and offers both on the synthetic dataset", () => {
  for (const langue of ["en", "fr"] as const) {
    assert.deepEqual(choixRadio(formulaire("real", langue)).filter((c) => !c.desactive).map((c) => c.valeur), ["lead_cycle_h1"], langue);
    assert.ok(formulaire("real", langue).includes(catalogues[langue]["tableau.form.h5RealUnavailable"]), langue);
    assert.ok((/<fieldset[\s\S]*?<\/fieldset>/.exec(formulaire("real", langue))?.[0] ?? "").includes(catalogues[langue]["conviction.nav.lead_cycle_h1"]), langue);
    assert.ok((/<fieldset[\s\S]*?<\/fieldset>/.exec(formulaire("synthetic", langue))?.[0] ?? "").includes(catalogues[langue]["conviction.nav.lead_cycle_h5"]), langue);
  }
});

// Review of 19.5/19.6, B1: the dashboard receives, on real data, what the server really sends: the answer reduced by the contract, whose points
// carry no `items`. The screen renders it without exception, with no Items column, and offers hypothesis 1 only.
test("a really reduced dashboard answer renders without exception: no Items column, hypothesis 1 only", () => {
  const sentinelle: SpecEquipe = { ...EQUIPE, effectifs: [S, S, S] };
  const complet = reponseCompleteDesEquipes([sentinelle], true);
  const reduite = reponseDesEquipes([sentinelle], MODE_REEL_NOMS);
  for (const langue of ["en", "fr"] as const) {
    const c = catalogues[langue];
    const html = rendre(
      h(ContenuTableau, { reponse: reduite, portee: "team-a", surPortee: () => undefined, fiche: { genre: "formulaire" }, surFaire: () => undefined, surCreer: () => undefined, simulee: false }),
      langue,
    ).replaceAll("&#x27;", "'");
    assert.ok(!html.includes(c["tableau.column.items"]), `${langue}: no Items header`);
    assert.doesNotMatch(html, /7919/);
    assert.doesNotMatch(html, /7[,   .]?919|23[,   .]?757/, `${langue}: no count, whatever the grouping of the digits`);
    assert.ok(html.includes(c["tableau.column.lead"]), langue);
    assert.ok((/<fieldset[\s\S]*?<\/fieldset>/.exec(html)?.[0] ?? "").includes(c["conviction.nav.lead_cycle_h1"]), langue);
    // R-20261101-40 (lot 3d): hypothesis 5 is disabled with its reason on real data, never enabled.
    assert.deepEqual(choixRadio(html).filter((x) => !x.desactive).map((x) => x.valeur), ["lead_cycle_h1"], langue);
    assert.ok(html.includes(c["tableau.form.h5RealUnavailable"]), langue);
  }
  // The complete answer keeps its Items column.
  const pleine = rendre(
    h(ContenuTableau, { reponse: complet, portee: "team-a", surPortee: () => undefined, fiche: { genre: "aucune" }, surFaire: () => undefined, surCreer: () => undefined, simulee: false }),
    "en",
  );
  assert.ok(pleine.includes(en["tableau.column.items"]));
  assert.match(pleine, /7,919/); // the count the reduced answer must not show is shown by the complete one
});

test("a reduced F-H1 body shows no position", () => {
  const t = lu(fiche("lead_cycle_h1", "real"), "en");
  assert.ok(!t.includes(en["fiche.positions.title"]));
  assert.ok(t.includes(en["fiche.limit.reduced_form"]));
});
