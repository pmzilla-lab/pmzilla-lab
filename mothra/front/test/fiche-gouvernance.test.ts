// The convictions Jira of Mothra (#695), slice 0, task 5.1: the page of conviction 2, the governance wait. Every sheet answer comes from
// `corpsGouvernance` of the contract on synthetic rows of the view (test/fiches-gouvernance.ts), reduced by `reduceToStatistics` for the real-data
// case; the page shows what it is given and computes nothing. Design D1, D7, D7b, D9, D11. The labels are the proposals of design D11, which the
// author validates before the train (task 1.4): the tests compare them to the table of that design, they do not change them.
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { optionsFiche } from "../src/api/ficheLecture.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import type { CodeLimite } from "@mothra/contract/listes-fiche";

import { FicheGouvernance } from "../src/composants/FicheGouvernance.ts";
import { CLES_LIMITE } from "../src/composants/FicheMethode.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { genreDeFiche } from "../src/convictions.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { CAS_GOUVERNANCE, S_EPICS, S_PASSES, S_TRONQUES, SENTINELLES_STATUT, ficheGouvernance } from "./fiches-gouvernance.ts";
import type { CasGouvernance } from "./fiches-gouvernance.ts";
import { rendre, texte } from "./rendu.ts";

const en = catalogues.en;
const fr = catalogues.fr;

function propre(html: string): string {
  return html.replaceAll("&#x27;", "'");
}

function page(f: ReponseFiche, props: Partial<Parameters<typeof FicheGouvernance>[0]> = {}, langue: Langue = "en"): string {
  return propre(rendre(h(FicheGouvernance, { fiche: f, ...props }), langue));
}

// ---- the five display states --------------------------------------------------------------------------------------------------------------
test("the fixtures give the verdict each display state must show (the fixture is checked, not trusted)", () => {
  for (const cas of CAS_GOUVERNANCE) {
    const f = ficheGouvernance(cas);
    assert.equal(f.verdict, cas);
    assert.equal(f.method.hypothesis, "h1_first_half");
    assert.deepEqual(f.method.scope, { level: "product", id: "product" });
  }
});

test("the page shows the badge of each of the five display states, and the figures of the three states that have a verdict only", () => {
  for (const cas of CAS_GOUVERNANCE) {
    const html = page(ficheGouvernance(cas));
    assert.match(html, new RegExp(`<span class="badge[^"]*" data-etat="${cas}"`), cas);
    const avecVerdict = cas === "confirmed" || cas === "refuted" || cas === "not_settled";
    for (const code of ["governance_median_days", "governance_p85_days", "governance_median_share", "governance_p85_share"]) {
      assert.equal(html.includes(`data-chiffre="${code}"`), avecVerdict, `${cas} ${code}`);
    }
    if (!avecVerdict) {
      assert.ok(texte(html).includes(en[cas === "masked" ? "conviction.finding.masked" : "conviction.finding.insufficient_sample"]), cas);
      assert.doesNotMatch(html, /data-compte=/, cas);
    }
  }
});

test("the figures are those the contract served, written by the catalogue's own units, in both languages", () => {
  const f = ficheGouvernance("refuted");
  const annee = f.governance?.pooledYear;
  assert.equal(annee?.medianDays.state, "value");
  const html = page(f);
  assert.ok(texte(html).includes(en["conviction.chart.days"].replace("{days}", "12")));
  assert.ok(texte(html).includes(en["conviction.chart.days"].replace("{days}", "20")));
  assert.ok(texte(html).includes("20%"));
  assert.ok(texte(html).includes("30%"));
  assert.ok(texte(page(f, {}, "fr")).includes(fr["conviction.chart.days"].replace("{days}", "12")));
});

test("the page is marked as product level, with no team selector and no team", () => {
  for (const cas of CAS_GOUVERNANCE) {
    const html = page(ficheGouvernance(cas));
    assert.match(html, /data-niveau="product_level"/, cas);
    assert.ok(texte(html).includes(en["fiche.mention.product_level"]), cas);
    assert.doesNotMatch(html, /<select|data-equipe|name="team"|type="radio"/, cas);
  }
});

test("a mapping validated inside the window shows its reason next to the fallback badge, and no figure", () => {
  const html = page(ficheGouvernance("not_settled", { mappingValidatedOn: "2026-02-10" }));
  assert.match(html, /data-etat="unknown"/);
  assert.match(html, /data-raison="mapping_changed_in_window"/);
  assert.ok(texte(html).includes(en["fiche.reason.mapping_changed_in_window"]));
  assert.doesNotMatch(html, /data-chiffre=/);
});

// R-20261125-02 B1 (a): no validation date is a state without a verdict, shown by the fallback badge with the reason; no sixth display state.
test("a sheet without a mapping validation date shows the fallback badge with its reason, no figure, no masked cell, and the three explanations not measurable", () => {
  for (const langue of ["en", "fr"] as const) {
    for (const cas of CAS_GOUVERNANCE) {
      const f = ficheGouvernance(cas, { mappingValidatedOn: null });
      assert.equal(f.verdict, "not_measurable", cas);
      const html = page(f, {}, langue);
      assert.match(html, /data-etat="unknown"/, cas);
      assert.match(html, /data-raison="mapping_not_validated"/, cas);
      assert.ok(texte(html).includes(catalogues[langue]["fiche.reason.mapping_not_validated"]), `${langue} ${cas}`);
      assert.doesNotMatch(html, /data-chiffre=|data-state="masked"|data-etat="masked"|data-raison="mapping_changed_in_window"/, cas);
      assert.equal(html.match(/data-etat-explication="not_measurable"/g)?.length, 3, cas);
    }
  }
});

// ---- the three competing explanations next to the verdict ----------------------------------------------------------------------------
test("the three explanations are on the management face with their catalogue label, their state and their reason, and no attachment signal row", () => {
  for (const cas of CAS_GOUVERNANCE) {
    for (const langue of ["en", "fr"] as const) {
      const c = catalogues[langue];
      const html = page(ficheGouvernance(cas), {}, langue);
      for (const nom of ["external_wait", "parking_status", "downstream_capacity"]) {
        const ligne = new RegExp(`<li class="explication-ligne" data-explication="${nom}" data-etat-explication="not_measurable">[\\s\\S]*?</li>`).exec(html)?.[0] ?? "";
        assert.ok(ligne !== "", `${cas} ${nom}`);
        assert.ok(texte(ligne).includes(c[`fiche.explanation.${nom}`]), `${langue} ${nom}`);
        assert.ok(texte(ligne).includes(c["fiche.explanationState.not_measurable"]), `${langue} ${nom}`);
        assert.ok(texte(ligne).includes(c["fiche.reason.no_measure_available"]), `${langue} ${nom}`);
      }
      assert.doesNotMatch(html, /data-signal=/);
      assert.ok(!texte(html).includes(c["fiche.explanation.tasks_attachment"]));
    }
  }
});

test("the explanations come before the method face and after the badge, on a page that is not settled", () => {
  const html = page(ficheGouvernance("not_settled"));
  assert.ok(html.indexOf('data-etat="not_settled"') < html.indexOf('data-explication="external_wait"'));
  assert.ok(html.indexOf('data-explication="downstream_capacity"') < html.indexOf(`>${en["fiche.method.show"]}<`));
});

// ---- the limits ----------------------------------------------------------------------------------------------------------------------
const LIMITES = ["governance_sum_only", "entry_date_not_decision_date", "truncated_history_left_out", "thresholds_set_after_reading_real_values"];

test("every page lists the limits of the sheet, whatever the display state and the form", () => {
  for (const cas of CAS_GOUVERNANCE) {
    for (const jeu of ["synthetic", "real"] as const) {
      const html = page(ficheGouvernance(cas, { jeu }));
      for (const limite of LIMITES) {
        assert.match(html, new RegExp(`data-limite="${limite}"`), `${cas} ${jeu} ${limite}`);
        assert.ok(texte(html).includes(en[CLES_LIMITE[limite as CodeLimite]]), `${cas} ${jeu} ${limite}`);
      }
    }
  }
});

test("the limit of the truncated histories carries its share, as the contract computed it, never computed in the front", () => {
  const f = ficheGouvernance("refuted");
  const part = f.governance?.truncatedShare;
  assert.equal(part?.state, "value");
  const attendu = new Intl.NumberFormat("en", { maximumFractionDigits: 1 }).format(part?.state === "value" ? part.value : 0);
  const ligne = /<li data-limite="truncated_history_left_out">[\s\S]*?<\/li>/.exec(page(f))?.[0] ?? "";
  assert.match(ligne, /data-part="value"/);
  assert.ok(texte(ligne).includes(`${attendu}%`), ligne);
});

test("a masked share is shown as the masked word with its reason, never a value, the limit still there", () => {
  const f = ficheGouvernance("refuted", { comptes: { tronques: { state: "masked", threshold: 5 } } });
  assert.equal(f.governance?.truncatedShare?.state, "masked");
  const ligne = /<li data-limite="truncated_history_left_out">[\s\S]*?<\/li>/.exec(page(f))?.[0] ?? "";
  assert.match(ligne, /data-part="masked"/);
  assert.ok(texte(ligne).includes(en["cellState.masked"]));
  assert.ok(texte(ligne).includes(en["fiche.reason.masked"]));
  assert.doesNotMatch(texte(ligne), /\d+(\.\d+)?%/);
  assert.ok(texte(ligne).includes(en["fiche.limit.truncated_history_left_out"]));
});

test("in the reduced form on real data the limit is shown without its share and the method face carries reduced_form", () => {
  for (const cas of CAS_GOUVERNANCE) {
    const f = ficheGouvernance(cas, { jeu: "real" });
    assert.equal(f.governance?.truncatedShare, undefined, cas);
    const html = page(f, { methodeOuverte: true });
    const ligne = /<li data-limite="truncated_history_left_out">[\s\S]*?<\/li>/.exec(html)?.[0] ?? "";
    assert.ok(ligne !== "", cas);
    assert.doesNotMatch(ligne, /data-part=|\d+(\.\d+)?%/, cas);
    assert.match(html, /data-limite="reduced_form"/, cas);
    const methode = /<section class="fiche-methode"[\s\S]*<\/section>/.exec(html)?.[0] ?? "";
    assert.ok(texte(methode).includes(en["fiche.limit.reduced_form"]), cas);
    // No count at any place of the page: the sentinels of the complete answer are absent, the line of the skipped epics too.
    for (const sentinelle of [S_EPICS, S_PASSES, S_TRONQUES]) assert.ok(!html.includes(String(sentinelle)), `${cas} ${String(sentinelle)}`);
    assert.doesNotMatch(html, /data-compte=/, cas);
  }
});

test("the complete form shows the committed epics without a governance stay as context, with the counts of the answer", () => {
  const html = page(ficheGouvernance("refuted"));
  const ligne = /<p class="fiche-note" data-compte="skipped_governance">[\s\S]*?<\/p>/.exec(html)?.[0] ?? "";
  assert.ok(texte(ligne).includes(en["fiche.measure.skipped_governance"]));
  assert.ok(texte(ligne).includes(new Intl.NumberFormat("en").format(S_PASSES)));
  const masque = page(ficheGouvernance("refuted", { comptes: { passes: { state: "masked", threshold: 5 } } }));
  assert.ok(texte(/<p class="fiche-note" data-compte="skipped_governance">[\s\S]*?<\/p>/.exec(masque)?.[0] ?? "").includes(en["cellState.masked"]));
});

// ---- the method face -----------------------------------------------------------------------------------------------------------------
test("the method face names hypothesis 1, the thresholds and the product scope, and starts closed", () => {
  const f = ficheGouvernance("refuted");
  assert.doesNotMatch(page(f), /class="fiche-methode"/);
  const ouverte = page(f, { methodeOuverte: true });
  const methode = /<section class="fiche-methode"[\s\S]*<\/section>/.exec(ouverte)?.[0] ?? "";
  assert.ok(texte(methode).includes(en["fiche.link.h1_first_half"]));
  assert.ok(texte(methode).includes(en["fiche.methodName.governance_wait_before_commitment"]));
  assert.ok(texte(methode).includes(en["fiche.scope.product"]));
  for (const code of ["c2_governance_days_max", "c2_governance_share_max"]) assert.ok(texte(methode).includes(en[`fiche.threshold.${code}`]), code);
  assert.doesNotMatch(methode, /class="fiche-jeu-synthetique"/);
});

// ---- no status name, no per-status figure, no team ----------------------------------------------------------------------------------
test("no status name and no team appears on any page, whatever the rows the view carried", () => {
  for (const cas of CAS_GOUVERNANCE) {
    for (const jeu of ["synthetic", "real"] as const) {
      const f = ficheGouvernance(cas, { jeu });
      const json = JSON.stringify(f);
      const html = page(f, { methodeOuverte: true });
      for (const s of SENTINELLES_STATUT) {
        assert.ok(!json.includes(s), `${cas} ${jeu} json ${s}`);
        assert.ok(!html.includes(s), `${cas} ${jeu} html ${s}`);
      }
      assert.doesNotMatch(html, /data-statut-nom|data-status=|data-equipe/);
    }
  }
});

// ---- the four words of the catalogue ------------------------------------------------------------------------------------------------
const MOTS_INTERDITS = /approver|approbateur|validator|valideur/i;
const CLES_DE_LA_CONVICTION = /governance|epic_governance_wait|external_wait|parking_status|downstream_capacity|truncated_history|skipped_governance|entry_date|no_measure_available|mapping_changed|thresholds_set_after_reading_real_values/;

test("the catalogue texts of the conviction hold none of the four words, in both languages, and nor does any page", () => {
  const cles = Object.keys(en).filter((k) => CLES_DE_LA_CONVICTION.test(k));
  assert.ok(cles.length >= 15, `les clés de la conviction : ${cles.length}`);
  for (const cle of cles) {
    for (const [langue, catalogue] of [["en", en], ["fr", fr]] as const) {
      assert.doesNotMatch(catalogue[cle], MOTS_INTERDITS, `${langue} ${cle}`);
    }
  }
  for (const cas of CAS_GOUVERNANCE) {
    for (const langue of ["en", "fr"] as const) {
      assert.doesNotMatch(texte(page(ficheGouvernance(cas), { methodeOuverte: true }, langue)), MOTS_INTERDITS, `${cas} ${langue}`);
    }
  }
});

// ---- the keys of design D11, in parity, with the labels of the table -----------------------------------------------------------------
const D11: Array<[string, string, string]> = [
  ["conviction.statement.epic_governance_wait", "Epics wait long in governance before they are committed.", "Les epics attendent longtemps en gouvernance avant leur engagement."],
  ["conviction.governance.path", "governance path (all governance statuses together)", "parcours de gouvernance (tous les statuts de gouvernance ensemble)"],
  ["fiche.limit.governance_sum_only", "measured as one sum over the governance path, never status by status", "mesuré comme une seule somme sur le parcours de gouvernance, jamais statut par statut"],
  ["fiche.measure.skipped_governance", "Committed epics without any governance stay", "Epics engagés sans aucun séjour en gouvernance"],
  [
    "fiche.limit.truncated_history_left_out",
    "share of committed epics left out because the start of their history is missing",
    "part des epics engagés écartés parce que le début de leur historique manque",
  ],
  ["fiche.explanation.external_wait", "The wait may be external", "L'attente peut être externe"],
  ["fiche.explanation.parking_status", "A governance status may be used as a parking place", "Un statut de gouvernance peut servir de parking"],
  ["fiche.explanation.downstream_capacity", "Capacity downstream may hold epics", "La capacité en aval peut retenir les epics"],
  ["fiche.reason.no_measure_available", "no measure of this explanation exists in the data", "aucune mesure de cette explication n'existe dans les données"],
  ["fiche.limit.entry_date_not_decision_date", "the date of entry is not the date of decision", "la date de saisie n'est pas la date de décision"],
  ["fiche.reason.mapping_changed_in_window", "the status mapping changed during the period read", "la correspondance des statuts a changé pendant la période lue"],
];

test("the keys of design D11 used by conviction 2 are in both catalogues, with the proposed labels", () => {
  for (const [cle, anglais, francais] of D11) {
    assert.equal(en[cle], anglais, `en ${cle}`);
    assert.equal(fr[cle], francais, `fr ${cle}`);
  }
});

// ---- the page: which sheet, the kind of the address ---------------------------------------------------------------------------------
function nouveauClient(): QueryClient {
  return new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
}

async function pageDe(genre: "epic_governance_wait" | "lead_cycle_h1", f: ReponseFiche): Promise<string> {
  const client = nouveauClient();
  const lire = async () => f;
  await client.prefetchQuery(optionsFiche(lire, f.id));
  return propre(rendre(h(QueryClientProvider, { client }, h(PageConviction, { conviction: { genre, id: f.id }, lire })), "en"));
}

test("the conviction page of the kind reads the sheet and draws the face of conviction 2; a sheet of another hypothesis gets the empty state", async () => {
  const f: CasGouvernance = "refuted";
  const html = await pageDe("epic_governance_wait", ficheGouvernance(f));
  assert.ok(texte(html).includes(en["conviction.statement.epic_governance_wait"]));
  assert.match(html, /data-niveau="product_level"/);
  assert.match(html, /data-explication="parking_status"/);
  const autre = await pageDe("lead_cycle_h1", ficheGouvernance(f));
  assert.ok(texte(autre).includes(en["conviction.empty"]));
  assert.doesNotMatch(autre, /data-niveau="product_level"/);
});

// The kind of a sheet is read from its method and its hypothesis together, never from the hypothesis alone: conviction 2 shares the hypothesis
// of the first half of hypothesis 1 with the lead time sheets (R-20261124-61 F1 (b)).
test("the kind of a sheet is found by its method and its hypothesis: conviction 2 and the lead time sheets share the hypothesis and never mix", async () => {
  assert.equal(genreDeFiche(ficheGouvernance("refuted")), "epic_governance_wait");
  assert.equal(genreDeFiche(ficheH1("refuted")), "lead_cycle_h1");
  assert.equal(ficheGouvernance("refuted").method.hypothesis, ficheH1("refuted").method.hypothesis);
  const h1SurGouvernance = await pageDe("epic_governance_wait", ficheH1("refuted"));
  assert.ok(texte(h1SurGouvernance).includes(en["conviction.empty"]));
  assert.doesNotMatch(h1SurGouvernance, /data-niveau="product_level"/);
  const gouvernanceSurH1 = await pageDe("lead_cycle_h1", ficheGouvernance("refuted"));
  assert.ok(texte(gouvernanceSurH1).includes(en["conviction.empty"]));
});
