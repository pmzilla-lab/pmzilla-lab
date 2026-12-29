// Controls with no effect (decision of the author, 26/12): six screens of Golem. One test per advice, server rendering without a browser,
// invented values only. A draft that cannot be reviewed hides the review action and says what is missing (element `data-brouillon-manque`).
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";
import type { ReactElement, ReactNode } from "react";

import { tableauLeadCycle } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";
import type { SheetChart } from "@mothra/contract/listes-fiche";

import { adresseFiche } from "../src/api/adresse.ts";
import type { SourceCycleFiche } from "../src/api/cycleFiche.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import { sourceCycleFicheHttp } from "../src/api/http.ts";
import { ContestSection } from "../src/composants/ContestSection.ts";
import { Fiche } from "../src/composants/Fiche.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { PageConviction } from "../src/pages/PageConviction.ts";
import { ContenuTableau } from "../src/pages/PageTableau.ts";
import { ficheH1 } from "./fiches-h1.ts";
import { ficheSimulee } from "./fiche-simulee.ts";
import { choixRadio, rendre, texte } from "./rendu.ts";

const LANGUES = ["en", "fr"] as const;
const done = async () => ({ ok: true as const });

function propre(html: string): string {
  return html.replaceAll("&#x27;", "'");
}

// ---- 1: an incomplete draft --------------------------------------------------------------------------------------------------------

const EFFET = { text: "Invented effect.", lang: "en" as const };
const CAUSE = { text: "Invented cause.", lang: "en" as const };
const brouillon = (champs: object): ReponseFiche =>
  ({ ...ficheSimulee({ state: "draft" }), managementQuestion: "predictability", effect: EFFET, cause: CAUSE, ...champs }) as ReponseFiche;

const CHAMPS = { managementQuestion: "fiche.form.question", effect: "fiche.form.effect", cause: "fiche.form.cause" } as const;
const INCOMPLETS: Array<[string, object, Array<keyof typeof CHAMPS>]> = [
  ["no question", { managementQuestion: undefined }, ["managementQuestion"]],
  ["no effect", { effect: undefined }, ["effect"]],
  ["blank cause", { cause: { text: "  ", lang: "en" } }, ["cause"]],
  ["nothing", { managementQuestion: undefined, effect: undefined, cause: undefined }, ["managementQuestion", "effect", "cause"]],
];

function manque(html: string): string | undefined {
  const m = /<(\w+)\b[^>]*\bdata-brouillon-manque\b[^>]*>([\s\S]*?)<\/\1>/.exec(html);
  return m === null ? undefined : propre(texte(m[2]!));
}

for (const langue of LANGUES) {
  const mots = catalogues[langue] as Record<string, string>;
  const ecran = (fiche: ReponseFiche) => propre(rendre(h(Fiche, { fiche, onRelire: done }), langue));

  for (const [nom, champs, absents] of INCOMPLETS) {
    test(`incomplete draft, ${nom} (${langue}): no review action, the missing fields are named`, () => {
      const html = ecran(brouillon(champs));
      assert.ok(!texte(html).includes(mots["fiche.action.review"]!), "no review button");
      const dit = manque(html);
      assert.ok(dit !== undefined, "the screen says what is missing");
      for (const [champ, cle] of Object.entries(CHAMPS)) assert.equal(dit.includes(mots[cle]!), absents.includes(champ as keyof typeof CHAMPS), cle);
    });
  }

  test(`complete draft (${langue}): the review action, no missing notice`, () => {
    const html = ecran(brouillon({}));
    assert.ok(texte(html).includes(mots["fiche.action.review"]!));
    assert.equal(manque(html), undefined);
  });
}

// ---- 2: "create a correction" opens the draft it created -----------------------------------------------------------------------------

test("the correction source gives back the identifier of the created draft", async () => {
  const faux = (async () => new Response(JSON.stringify({ id: "new-draft", state: "draft", version: 2, replaces: "7" }), { status: 201, headers: { "content-type": "application/json" } })) as typeof fetch;
  const source = sourceCycleFicheHttp(() => "agile-lead-1", faux);
  assert.deepEqual(await source.correct!("7"), { ok: true, id: "new-draft" });
});

// The element tree the component returns (its hooks run inside the wrapper's render), to press a button without a browser.
function boutons(noeud: ReactNode, vus: Array<{ children?: ReactNode; onClick?: () => void }> = []) {
  if (Array.isArray(noeud)) for (const n of noeud) boutons(n, vus);
  else if (typeof noeud === "object" && noeud !== null && "props" in noeud) {
    const element = noeud as ReactElement<{ children?: ReactNode; onClick?: () => void }>;
    if (element.type === "button") vus.push(element.props);
    boutons(element.props.children, vus);
  }
  return vus;
}

test("pressing 'create a correction' on a contested sheet goes to the screen of the new draft", async () => {
  const cycle: SourceCycleFiche = { lister: async () => [], relire: done, publier: done, correct: async () => ({ ok: true, id: "new-draft" }) as { ok: true } };
  const sheet = { state: "contested", contests: [], method: { version: 1 } } as unknown as ReponseFiche;
  let arbre: ReactNode = null;
  const Temoin = () => {
    arbre = ContestSection({ id: "7", sheet, cycle, after: (a) => a });
    return null;
  };
  rendre(h(Temoin), "en");
  const bouton = boutons(arbre).find((b) => (b.children as unknown) === catalogues.en["fiche.contest.correct"]);
  assert.ok(bouton?.onClick, "the correction button");
  const location = { hash: "#/fiche/7" };
  const globale = globalThis as unknown as { window?: unknown; location?: unknown };
  const avant = { window: globale.window, location: globale.location };
  globale.window = { location };
  globale.location = location;
  try {
    bouton.onClick();
    await new Promise((resolve) => setTimeout(resolve, 0));
    assert.equal(location.hash, adresseFiche("new-draft"));
  } finally {
    globale.window = avant.window;
    globale.location = avant.location;
  }
});

// ---- 3 and 4: the conviction page --------------------------------------------------------------------------------------------------

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });

// The text of each link of the page to the screen of the sheet, where "create a correction" and the withdrawal of a contest are.
async function liensVersLaFiche(etat: string, langue: Langue): Promise<string[]> {
  const fiche = { ...ficheH1("confirmed"), state: etat } as ReponseFiche;
  const c = client();
  const lire = async () => fiche;
  await c.prefetchQuery(optionsFiche(lire, fiche.id));
  const html = propre(rendre(h(QueryClientProvider, { client: c }, h(PageConviction, { conviction: { genre: "lead_cycle_h1", id: fiche.id }, lire, avecCycle: true })), langue));
  assert.match(html, /class="badge/, etat);
  return [...html.matchAll(/<a\b([^>]*)>([\s\S]*?)<\/a>/g)].filter((m) => m[1]!.includes(`href="${adresseFiche(fiche.id)}"`)).map((m) => texte(m[2]!));
}

for (const langue of LANGUES) {
  test(`conviction page (${langue}): the link to the sheet screen and its words follow the state`, async () => {
    const mots = catalogues[langue] as Record<string, string>;
    for (const etat of ["draft", "reviewed"]) assert.deepEqual(await liensVersLaFiche(etat, langue), [mots["fiche.cycle.open"]], etat);
    for (const etat of ["published", "replaced"]) assert.deepEqual(await liensVersLaFiche(etat, langue), [], etat);
    // A contested sheet keeps the way to its correction, under words of its own: there is nothing to review or publish there.
    const libelle = mots["fiche.cycle.contested"];
    assert.ok(libelle !== undefined, "the label of the link of a contested sheet");
    assert.match(libelle, /contest|correct|corrig/i);
    assert.notEqual(libelle, mots["fiche.cycle.open"]);
    assert.deepEqual(await liensVersLaFiche("contested", langue), [libelle]);
  });
}

function vide(genre: SheetChart, langue: Langue): string {
  return propre(rendre(h(QueryClientProvider, { client: client() }, h(PageConviction, { conviction: { genre } })), langue));
}

for (const langue of LANGUES) {
  for (const genre of ["epic_governance_wait", "wip_age", "wip_cycle_time"] as const) {
    test(`no published sheet, ${genre} (${langue}): the statement, no invitation to make one from the dashboard`, () => {
      const html = vide(genre, langue);
      const mots = catalogues[langue] as Record<string, string>;
      assert.ok(texte(html).includes(mots[`conviction.statement.${genre}`]!));
      assert.ok(texte(html).includes(mots["conviction.emptyNoSheet"]!), "the empty state says there is no published sheet");
      assert.ok(!texte(html).includes(mots["conviction.empty"]!), "no sentence inviting to make one");
      assert.doesNotMatch(html, /href="#\/tableau"/);
    });
  }
}

test("no published sheet, a team conviction: the invitation and its link stay", () => {
  const html = vide("lead_cycle_h1", "en");
  assert.ok(texte(html).includes(catalogues.en["conviction.empty"]));
  assert.match(html, /href="#\/tableau"/);
});

// ---- 5: the dashboard form ---------------------------------------------------------------------------------------------------------

function formulaire(jeu: "synthetic" | "real", langue: Langue): string {
  const val = (v: number) => ({ state: "value" as const, value: v });
  const debuts = ["2026-01-01", "2026-04-01", "2026-07-01", null];
  const rows = debuts.map((debut) => ({ team: "team-a", period: debut === null ? "pooled_year" : "quarter", quarter_start: debut, items_lt: val(7919), items_ct: val(7919), lead_median_days: val(40), cycle_median_days: val(10) }));
  const vue = { view: "v_team_lead_time_throughput", threshold: 5, columns: [], rows, sources: ["flow"] };
  const reponse = { ...tableauLeadCycle(vue as never, { medianMinItems: 10, p85MinItems: 20 }, "2026-10-05", identifiantEquipe), dataset: jeu };
  return propre(rendre(h(ContenuTableau, { reponse, portee: "team-a", surPortee: () => undefined, fiche: { genre: "formulaire" }, surFaire: () => undefined, surCreer: () => undefined, simulee: false }), langue));
}

for (const langue of LANGUES) {
  for (const jeu of ["synthetic", "real"] as const) {
    test(`dashboard form, ${jeu} (${langue}): the three product-level radio buttons are not drawn`, () => {
      const html = formulaire(jeu, langue);
      const valeurs = choixRadio(html).map((c) => c.valeur).sort();
      assert.deepEqual(valeurs, ["backlog_h2", "lead_cycle_h1", "lead_cycle_h5"]);
      for (const genre of ["epic_governance_wait", "wip_age", "wip_cycle_time"]) assert.ok(!texte(html).includes((catalogues[langue] as Record<string, string>)[`conviction.nav.${genre}`]!), genre);
    });
  }
}

// ---- 6: a sheet with a method face -------------------------------------------------------------------------------------------------

test("a sheet with a method draws no reserved chart area, and keeps the cycle time mention", () => {
  for (const langue of LANGUES) {
    const html = propre(rendre(h(Fiche, { fiche: ficheSimulee() }), langue));
    assert.doesNotMatch(html, /data-emplacement="graphique"/, langue);
    assert.ok(!texte(html).includes((catalogues[langue] as Record<string, string>)["fiche.chart.reserved"] ?? "Chart area reserved."), langue);
    assert.match(html, /data-mention="cycle_time_includes_ready_queue"/, langue);
  }
});
