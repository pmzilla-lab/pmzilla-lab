// Change mothra-curve-gaps, tasks 1.1 and 1.4 (row E1 of "Tests", slice 1) and 4.1 and 4.4 (row E2, slice 2); scenarios "The demo walk opens the dashboard of each gap witness" of mothra-public-demo.
// Written first by the tester agent, without reading the code. The demo walk on the demo dataset (the jeu de démo is loaded beside the dataset of slice 1): the dashboard of the
// three gap witnesses, the masked one, the insufficient one and the no-data one. On each screen exactly one `banner.synthetic`, no `banner.realReduced`, no `real_counts_not_shown`,
// no accessibility violation (axe, WCAG 2.2 AA). One capture per witness, and one of the side column, in the folder that the pass keeps: `mothra/node_modules/.cache/e2e-captures/`
// of the worktree (ignored by Git, the folder of identite-captures.spec.ts), or MOTHRA_E2E_CAPTURES. No capture is taken from real data: the dataset is the synthetic one.
// Assumptions of the tester, to confirm and never to weaken:
//   - the witnesses are found by their shape on the dashboard API, never by their name, among the teams whose name starts with the fiction mark « Démo » (the pass sets
//     MOTHRA_SHOW_TEAM_NAMES): the masked one has a masked quarter and no insufficient sample, the insufficient one has an insufficient sample, the no-data one lacks a quarter
//     of the window (slice 1: two quarter points and the pooled year; slice 2: a point of state `no_data`);
//   - the filter of the dashboard is `select[name="team"]` and its options carry the team name as text, as in demo-parcours.spec.ts;
//   - the chart draws its texts in SVG inside `.graphique`; the masked and insufficient cells of the table carry the classes `cellule-masquee` and `cellule-insuffisante`;
//   - the side column is the navigation (`nav`), captured as `trous-colonne-laterale.png` (design D7; the reading of the three colour filters and of the logo is Athena's, no assertion here).
// Slice 1 is E1 (the three first tests, the third being the no-data witness as it shows today); E2 is red until slice 2 and holds the assertions of the three quarters and of the labels.
import { mkdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const SORTIE = process.env.MOTHRA_E2E_CAPTURES ?? resolve(process.cwd(), "mothra/node_modules/.cache/e2e-captures");
const MARQUE = "Démo ";

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  const texte = catalogue[cle];
  if (typeof texte !== "string" || texte.trim() === "") throw new Error("front catalogue: key absent or empty: " + cle);
  return texte;
}
const sansBalises = (s: string) => s.replace(/<[^>]*>/g, "");

interface Point {
  quarter: string;
  state?: string;
  lead?: { state: string };
  cycle?: { state: string };
}
interface Serie {
  team?: string;
  teamId: string;
  points: Point[];
}

test.beforeEach(() => {
  test.skip(BASE === "", "MOTHRA_E2E_URL is not set: no server, no walk");
  mkdirSync(SORTIE, { recursive: true });
});

async function equipesDeDemo(page: Page): Promise<Serie[]> {
  const reponse = await page.request.get(BASE + "/api/dashboards/lead_cycle");
  expect(reponse.status(), "the dashboard answers").toBe(200);
  const corps = (await reponse.json()) as { teams: Serie[] };
  const demo = corps.teams.filter((s) => (s.team ?? "").startsWith(MARQUE));
  expect(demo.length, "the demo teams are on the dashboard, with their names (the pass sets MOTHRA_SHOW_TEAM_NAMES)").toBeGreaterThan(0);
  return demo;
}

const etats = (s: Serie): string[] => s.points.flatMap((p) => [p.lead?.state ?? "", p.cycle?.state ?? "", p.state ?? ""]);
const trimestres = (s: Serie): Point[] => s.points.filter((p) => p.quarter !== "pooled_year");

function temoinMasque(demo: Serie[]): Serie {
  const trouves = demo.filter((s) => etats(s).includes("masked") && !etats(s).includes("insufficient_sample"));
  expect(trouves.length, "one masked witness among the demo teams: " + demo.map((s) => s.team).join(", ")).toBe(1);
  return trouves[0];
}
function temoinInsuffisant(demo: Serie[]): Serie {
  const trouves = demo.filter((s) => etats(s).includes("insufficient_sample"));
  expect(trouves.length, "one insufficient-sample witness among the demo teams: " + demo.map((s) => s.team).join(", ")).toBe(1);
  return trouves[0];
}
// Slice 1: the quarter without a row is missing from the series (two quarter points); slice 2: it is a point of state no_data.
function temoinSansDonnees(demo: Serie[]): Serie {
  const trouves = demo.filter((s) => etats(s).includes("no_data") || trimestres(s).length === 2);
  expect(trouves.length, "one no-data witness among the demo teams: " + demo.map((s) => s.team + ":" + String(trimestres(s).length)).join(", ")).toBe(1);
  return trouves[0];
}

async function ouvrirTableau(page: Page, equipe: Serie): Promise<void> {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto(BASE + "/#/tableau");
  const selecteur = page.locator('select[name="team"]');
  await expect(selecteur).toBeVisible();
  const options = await selecteur.locator("option").evaluateAll((os) => os.map((o) => ({ valeur: (o as HTMLOptionElement).value, texte: (o as HTMLOptionElement).text })));
  const nom = equipe.team ?? "";
  const option = options.find((o) => nom !== "" && o.texte.includes(nom));
  expect(option, "the filter offers the witness: " + options.map((o) => o.texte).join(", ")).toBeDefined();
  await page.goto(BASE + "/#/tableau?team=" + encodeURIComponent(option?.valeur ?? ""));
  await expect(page.locator('select[name="team"]')).toHaveValue(option?.valeur ?? "");
  await page.waitForLoadState("networkidle");
  await expect(page.locator(".graphique").first(), "the chart is shown").toBeVisible();
}

async function verifierEcran(page: Page, nom: string): Promise<void> {
  const synthetique = sansBalises(libelle("banner.synthetic")).trim();
  await expect(page.getByText(synthetique, { exact: false }), nom + ": exactly one synthetic banner").toHaveCount(1);
  await expect(page.getByText(sansBalises(libelle("banner.realReduced")).trim(), { exact: false }), nom + ": no reduced real banner").toHaveCount(0);
  const corps = await page.locator("body").innerText();
  expect(corps, nom + ": no real_counts_not_shown state").not.toContain("real_counts_not_shown");
  const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(resultat.violations.map((v) => v.id), nom + ": accessibility violations").toEqual([]);
}

// The lead/cycle table only: the dashboard page holds other tables (created against done...) whose masked cells are not the witness's.
const tableauLead = (page: Page) => page.getByRole("table").filter({ has: page.getByRole("columnheader", { name: "Lead time (median, days)" }) });
const graphique = (page: Page, texte: string) => page.locator(".graphique text", { hasText: texte });
const capture = async (page: Page, nom: string): Promise<void> => {
  await page.screenshot({ path: resolve(SORTIE, nom), fullPage: true });
};
// "2026-Q4" as the English front shows it: "Q4 2026".
const etiquette = (brut: string): string => {
  const m = /^(\d{4})-Q([1-4])$/.exec(brut);
  return m === null ? brut : "Q" + m[2] + " " + m[1];
};

// ---- E1 (slice 1) --------------------------------------------------------------------------------------------------------------

test("E1 the dashboard of the masked witness shows the masked label on its masked quarter, with a capture and the side column", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinMasque(await equipesDeDemo(page));
  await ouvrirTableau(page, equipe);
  await expect(tableauLead(page).locator(".cellule-masquee").first(), "a masked cell in the table").toBeVisible();
  await expect(graphique(page, libelle("cellState.masked")).first(), "the masked label on the chart").toBeVisible();
  await verifierEcran(page, "dashboard of the masked witness");
  await capture(page, "trous-temoin-1.png");
  await page.locator("nav").first().screenshot({ path: resolve(SORTIE, "trous-colonne-laterale.png") });
});

test("E1 the dashboard of the insufficient witness shows the insufficient sample label, with a capture", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinInsuffisant(await equipesDeDemo(page));
  await ouvrirTableau(page, equipe);
  await expect(tableauLead(page).locator(".cellule-insuffisante").first(), "an insufficient cell in the table").toBeVisible();
  await expect(graphique(page, libelle("state.insufficient_sample")).first(), "the insufficient label on the chart").toBeVisible();
  await verifierEcran(page, "dashboard of the insufficient witness");
  await capture(page, "trous-temoin-2.png");
});

test("E1 the dashboard of the no-data witness opens, as it shows today, with a capture", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinSansDonnees(await equipesDeDemo(page));
  await ouvrirTableau(page, equipe);
  await expect(tableauLead(page), "the lead/cycle table is shown, once").toHaveCount(1);
  await expect(tableauLead(page), "the lead/cycle table is visible").toBeVisible();
  await expect(tableauLead(page).locator(".cellule-masquee"), "the witness has no masked cell").toHaveCount(0);
  await expect(tableauLead(page).locator(".cellule-insuffisante"), "the witness has no insufficient cell").toHaveCount(0);
  await verifierEcran(page, "dashboard of the no-data witness");
  await capture(page, "trous-temoin-3.png");
});

// ---- E2 (slice 2) --------------------------------------------------------------------------------------------------------------

test("E2 the dashboard of the no-data witness shows three quarters, the middle one with the no-data label on the chart and in its table row, with a capture", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinSansDonnees(await equipesDeDemo(page));
  const quartiers = trimestres(equipe);
  expect(quartiers.map((p) => p.quarter), "the series holds the three quarters of the window").toHaveLength(3);
  expect(quartiers.filter((p) => p.state === "no_data"), "one gap point").toHaveLength(1);
  expect(quartiers[1].state, "the gap is the middle quarter").toBe("no_data");
  const noData = libelle("tableau.noData");
  await ouvrirTableau(page, equipe);
  for (const p of quartiers) {
    await expect(graphique(page, etiquette(p.quarter)).first(), "the axis shows " + etiquette(p.quarter)).toBeVisible();
  }
  await expect(graphique(page, noData).first(), "the no-data label on the chart").toBeVisible();
  const lead = tableauLead(page);
  await expect(lead).toBeVisible();
  await expect(lead.locator("tbody tr"), "three quarters and the pooled year").toHaveCount(4);
  const ligne = lead.getByRole("row").filter({ hasText: etiquette(quartiers[1].quarter) });
  await expect(ligne, "one row for the middle quarter").toHaveCount(1);
  const cellules = await ligne.getByRole("cell").allInnerTexts();
  expect(cellules.slice(1).filter((t) => t.trim() === noData).length, "the label in each measure cell: " + cellules.join(" | ")).toBeGreaterThanOrEqual(2);
  await expect(ligne.locator(".cellule-masquee, .cellule-insuffisante"), "never told as masked or insufficient").toHaveCount(0);
  await verifierEcran(page, "dashboard of the no-data witness (gap)");
  await capture(page, "trous-temoin-3.png");
});
