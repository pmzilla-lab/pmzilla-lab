// Change mothra-curve-gaps, tasks 1.1 and 1.4 (row E1 of "Tests", slice 1) and 4.1 and 4.4 (row E2, slice 2); scenarios "The demo walk opens the dashboard of each gap witness" of mothra-public-demo.
// Written first by the tester agent, without reading the code. The demo walk on the demo dataset (the jeu de démo is loaded beside the dataset of slice 1): the dashboard of the
// three gap witnesses, the small-quarter one (masked before masking-optional), the insufficient one and the no-data one. On each screen exactly one `banner.synthetic`, no `banner.real`, no `real_counts_not_shown`,
// no accessibility violation (axe, WCAG 2.2 AA). One capture per witness, and one of the side column, in the folder that the pass keeps: `mothra/node_modules/.cache/e2e-captures/`
// of the worktree (ignored by Git, the folder of identite-captures.spec.ts), or MOTHRA_E2E_CAPTURES. No capture is taken from real data: the dataset is the synthetic one.
// Assumptions of the tester, to confirm and never to weaken:
//   - the witnesses are found by their shape on the dashboard API, never by their name, among the teams whose name starts with the fiction mark « Démo » (the pass sets
//     MOTHRA_SHOW_TEAM_NAMES): the small-quarter one has one quarter of 1 to 4 items, the insufficient one two insufficient quarters or more, the no-data one lacks a quarter
//     of the window (slice 1: two quarter points and the pooled year; slice 2: a point of state `no_data`);
//   - the filter of the dashboard is `select[name="team"]` and its options carry the team name as text, as in demo-parcours.spec.ts;
//   - the chart draws its texts in SVG inside `.graphique`; the masked and insufficient cells of the table carry the classes `cellule-masquee` and `cellule-insuffisante`;
//   - the side column is the navigation (`nav`), captured as `trous-colonne-laterale.png` for the three colour filters only (design D7; the reading of the filters is Athena's, no assertion here);
//     the logo is read on the full-page captures `trous-temoin-1.png` to `trous-temoin-3.png` (design D2 of mothra-curve-gaps-review-points, row E3 of that change: the 320 px pass at the end of this file).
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
  items?: { state: string; value?: number };
}
interface Serie {
  team?: string;
  teamId: string;
  points: Point[];
}

// Audit R-912: team names are served to the account role agile_lead only; the walk is made by the demo Agile Lead lead-a.
test.use({ extraHTTPHeaders: { "x-mothra-user": "lead-a" } });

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

// masking-optional: the quarter of four items is no longer masked; its witness is the team with exactly one quarter of 1 to 4 items, the two
// others having a value. The insufficient witness is the team with two insufficient quarters or more.
const quartsInsuffisants = (s: Serie): Point[] => trimestres(s).filter((p) => p.lead?.state === "insufficient_sample");
const quartsDeQuatre = (s: Serie): Point[] => trimestres(s).filter((p) => p.items?.state === "value" && (p.items.value ?? 0) >= 1 && (p.items.value ?? 0) <= 4);
function temoinPetitTrimestre(demo: Serie[]): Serie {
  const trouves = demo.filter((s) => quartsDeQuatre(s).length === 1 && quartsInsuffisants(s).length === 1 && trimestres(s).filter((p) => p.lead?.state === "value").length === 2);
  expect(trouves.length, "one small-quarter witness among the demo teams: " + demo.map((s) => s.team).join(", ")).toBe(1);
  return trouves[0];
}
function temoinInsuffisant(demo: Serie[]): Serie {
  const trouves = demo.filter((s) => quartsInsuffisants(s).length >= 2);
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
  await expect(page.locator('.banniere[data-jeu="real"]'), nom + ": no real banner").toHaveCount(0);
  await expect(page.getByText(libelle("banner.real"), { exact: true }), nom + ": no real banner text").toHaveCount(0);
  const corps = await page.locator("body").innerText();
  expect(corps, nom + ": no real_counts_not_shown state").not.toContain("real_counts_not_shown");
  const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(resultat.violations.map((v) => v.id), nom + ": accessibility violations").toEqual([]);
}

// The lead/cycle table only: the dashboard page holds other tables (created against done...) whose masked cells are not the witness's.
const tableauLead = (page: Page) => page.getByRole("table").filter({ has: page.getByRole("columnheader", { name: "Lead time (median, days)" }) });
const graphique = (page: Page, texte: string) => page.locator(".graphique text", { hasText: texte });
// A label that zrender wraps is drawn as one <text> per line (design D1): it is found as a contiguous run of the chart's <text> elements whose lines, joined by one space, give exactly the label.
// The indexes of those <text> elements among ".graphique svg text" are returned (empty when the label is absent), so that the caller checks the visibility of each line (T4).
async function etiquetteSurSesLignes(page: Page, texte: string): Promise<number[]> {
  return page.evaluate((attendu: string) => {
    const norme = (s: string): string => s.replace(/\s+/g, " ").trim();
    const lignes = Array.from(document.querySelectorAll(".graphique svg text")).map((t, rang) => ({ texte: norme(t.textContent ?? ""), rang })).filter((t) => t.texte !== "");
    for (let i = 0; i < lignes.length; i++) {
      let joint = "";
      for (let j = i; j < Math.min(lignes.length, i + 8); j++) {
        joint = norme(joint + " " + lignes[j].texte);
        if (joint === norme(attendu)) return lignes.slice(i, j + 1).map((l) => l.rang);
      }
    }
    return [];
  }, texte);
}
const capture = async (page: Page, nom: string): Promise<void> => {
  await page.screenshot({ path: resolve(SORTIE, nom), fullPage: true });
};
// "2026-Q4" as the English front shows it: "Q4 2026".
const etiquette = (brut: string): string => {
  const m = /^(\d{4})-Q([1-4])$/.exec(brut);
  return m === null ? brut : "Q" + m[2] + " " + m[1];
};

// The chart draws the insufficient band as [GLYPHES_ICONES.ellipsis, libelles.insufficient].join(" ") (glyphes.ts: ellipsis = "..."): the glyph, a space, the catalogue label.
const LIBELLE_INSUFFISANT_RENDU = "... " + libelle("state.insufficient_sample");

// ---- E1 (slice 1) --------------------------------------------------------------------------------------------------------------

test("E1 the dashboard of the small-quarter witness shows its count of 4, no masked cell, with a capture and the side column", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinPetitTrimestre(await equipesDeDemo(page));
  const petit = quartsDeQuatre(equipe)[0];
  expect(petit.items?.value, "the witness quarter holds four items").toBe(4);
  await ouvrirTableau(page, equipe);
  const ligne = tableauLead(page).getByRole("row").filter({ hasText: etiquette(petit.quarter) });
  await expect(ligne.getByRole("cell").last(), "the count of 4 is shown as a number").toHaveText("4");
  await expect(ligne.locator(".cellule-insuffisante").first(), "told as an insufficient sample").toBeVisible();
  await expect(tableauLead(page).locator(".cellule-masquee"), "no masked cell while masking is off").toHaveCount(0);
  await expect(graphique(page, libelle("cellState.masked")), "no masked label on the chart").toHaveCount(0);
  await verifierEcran(page, "dashboard of the small-quarter witness");
  await capture(page, "trous-temoin-1.png");
  await page.locator("nav").first().screenshot({ path: resolve(SORTIE, "trous-colonne-laterale.png") });
});

test("E1 the dashboard of the insufficient witness shows the insufficient sample label, with a capture", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinInsuffisant(await equipesDeDemo(page));
  await ouvrirTableau(page, equipe);
  await expect(tableauLead(page).locator(".cellule-insuffisante").first(), "an insufficient cell in the table").toBeVisible();
  await expect.poll(async () => (await etiquetteSurSesLignes(page, LIBELLE_INSUFFISANT_RENDU)).length, { message: "the insufficient label on the chart, on its wrapped lines" }).toBeGreaterThan(0);
  for (const rang of await etiquetteSurSesLignes(page, LIBELLE_INSUFFISANT_RENDU)) {
    await expect(page.locator(".graphique svg text").nth(rang), "the insufficient label on the chart is visible, line " + String(rang)).toBeVisible();
  }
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
  await expect.poll(async () => (await etiquetteSurSesLignes(page, noData)).length, { message: "the no-data label on the chart, on its wrapped lines" }).toBeGreaterThan(0);
  for (const rang of await etiquetteSurSesLignes(page, noData)) {
    await expect(page.locator(".graphique svg text").nth(rang), "the no-data label on the chart is visible, line " + String(rang)).toBeVisible();
  }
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

// ---- E3 (change mothra-curve-gaps-review-points, design D1 and D5, option D of H-1) ------------------------------------------------
// At 320 CSS pixels, on the insufficient and the no-data witnesses, for each gap quarter, one of two outcomes, never a third:
//   (a) its band label is entire in its band: the chart's <text> elements of the label, their lines joined by one space, equal the exact catalogue label (spaces kept, no
//       substring match, no comparison with the spaces removed), and their horizontal bounds lie inside the band (a category, read on the axis labels, same row);
//   (b) no band of the chart carries text and the gap legend, the element right after the chart (class "legende-trous", an assumption of the tester), holds one line for that
//       quarter whose text is exactly "{quarter}: {state}" (catalogue key tableau.chart.gapLegend.item, English), the state being the band label as drawn.
// The legend appears only if a label left its band: with (a) there is no legend. No horizontal scrolling; one capture each. The legend is checked by axe on the screen (WCAG 2.2 AA).
interface Etiquette { texte: string; gauche: number; droite: number; bandeGauche: number; bandeDroite: number }
interface LectureGraphique { largeurCategorie: number; etiquettes: Etiquette[]; textesDesBandes: string[] }
async function lireGraphique(page: Page, libelles: string[]): Promise<LectureGraphique> {
  return page.evaluate((attendus: string[]) => {
    const norme = (s: string): string => s.replace(/\s+/g, " ").trim();
    const elements = Array.from(document.querySelectorAll(".graphique svg text")).map((t) => ({ texte: norme(t.textContent ?? ""), boite: t.getBoundingClientRect() })).filter((t) => t.texte !== "");
    const trimestre = elements.filter((t) => /^Q[1-4] \d{4}$/.test(t.texte));
    const ligne = trimestre.length > 0 ? trimestre[0].boite.top : 0;
    const axe = elements.filter((t) => Math.abs(t.boite.top - ligne) < 2).map((t) => (t.boite.left + t.boite.right) / 2).sort((a, b) => a - b);
    const ecarts = axe.slice(1).map((c, i) => c - axe[i]).filter((d) => d > 1);
    const largeurCategorie = ecarts.length === 0 ? 0 : Math.min(...ecarts);
    const etiquettes: Array<{ texte: string; gauche: number; droite: number; bandeGauche: number; bandeDroite: number }> = [];
    for (const libelle of attendus.map(norme)) {
      for (let i = 0; i < elements.length; i++) {
        let joint = "";
        let trouve = -1;
        for (let j = i; j < Math.min(elements.length, i + 8); j++) {
          joint = norme(joint + " " + elements[j].texte);
          if (joint === libelle) { trouve = j; break; }
        }
        if (trouve < 0) continue;
        const boites = elements.slice(i, trouve + 1).map((t) => t.boite);
        const gauche = Math.min(...boites.map((r) => r.left));
        const droite = Math.max(...boites.map((r) => r.right));
        const centre = (gauche + droite) / 2;
        const proche = axe.length === 0 ? centre : axe.reduce((m, c) => (Math.abs(c - centre) < Math.abs(m - centre) ? c : m), axe[0]);
        etiquettes.push({ texte: libelle, gauche, droite, bandeGauche: proche - largeurCategorie / 2, bandeDroite: proche + largeurCategorie / 2 });
        i = trouve;
      }
    }
    // A band text is any chart text that is one word of a gap label (the axis holds quarters, numbers and the axis name only).
    const mots = new Set(attendus.flatMap((l) => norme(l).split(" ")).filter((m) => /[A-Za-z]{3,}/.test(m)));
    const textesDesBandes = elements.map((t) => t.texte).filter((t) => t.split(" ").some((m) => mots.has(m)));
    return { largeurCategorie, etiquettes, textesDesBandes };
  }, libelles);
}
// quarters: the gap quarters of the witness, as [axis label, band label as drawn].
async function verifierEtiquettes320(page: Page, equipe: Serie, trous: Array<[string, string]>, capturePng: string): Promise<void> {
  await ouvrirTableau(page, equipe);
  await page.setViewportSize({ width: 320, height: 800 });
  await expect.poll(async () => page.locator(".graphique svg").first().evaluate((el) => el.getBoundingClientRect().width), { message: "the chart is redrawn at 320 px" }).toBeLessThanOrEqual(320);
  await page.waitForLoadState("networkidle");
  await expect(page.locator(".graphique").first(), "the chart is shown at 320 px").toBeVisible();
  const defilement = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(defilement, "no horizontal scrolling at 320 px").toBeLessThanOrEqual(0);
  const libelles = trous.map(([, etat]) => etat);
  const modele = libelle("tableau.chart.gapLegend.item");
  const legende = page.locator(".graphique + .legende-trous");
  const dansLaLegende = await page.locator(".legende-trous").count();
  const lecture = await lireGraphique(page, libelles);
  if (dansLaLegende === 0) {
    // (a) every label entire in its band.
    expect(lecture.largeurCategorie, "the width of a category is read on the axis labels").toBeGreaterThan(0);
    for (const [, etat] of trous) {
      const b = lecture.etiquettes.find((e) => e.texte === etat);
      expect(b, "no legend: the band label is entire on the chart, spaces kept: " + etat + " (chart texts: " + lecture.textesDesBandes.join(" | ") + ")").toBeDefined();
      if (b === undefined) continue;
      const detail = b.texte + ": label " + b.gauche.toFixed(1) + ".." + b.droite.toFixed(1) + ", quarter " + b.bandeGauche.toFixed(1) + ".." + b.bandeDroite.toFixed(1);
      expect(b.gauche, "label starts inside its quarter; " + detail).toBeGreaterThanOrEqual(b.bandeGauche - 0.5);
      expect(b.droite, "label ends inside its quarter; " + detail).toBeLessThanOrEqual(b.bandeDroite + 0.5);
    }
  } else {
    // (b) no band text at all, and the legend, right after the chart, holds the exact line of each gap quarter.
    expect(lecture.textesDesBandes, "legend shown: no band of the chart carries text").toEqual([]);
    await expect(legende, "the gap legend is the next element after the chart").toHaveCount(1);
    await expect(legende, "the gap legend is not hidden from assistive technologies").not.toHaveAttribute("aria-hidden", /.*/);
    const lignes = (await legende.locator("li").allInnerTexts()).map((t) => t.replace(/\s+/g, " ").trim());
    for (const [trimestre, etat] of trous) {
      const attendu = modele.replace("{quarter}", trimestre).replace("{state}", etat);
      expect(lignes.filter((l) => l === attendu), "one exact legend line for " + trimestre + ": " + attendu + " (lines: " + lignes.join(" | ") + ")").toHaveLength(1);
    }
  }
  await verifierEcran(page, "dashboard at 320 px (" + capturePng + ")");
  await capture(page, capturePng);
}

test("E3 the dashboard of the insufficient witness at 320 px: each gap label entire in its band or complete in the gap legend, never cut, with a capture", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinInsuffisant(await equipesDeDemo(page));
  const trous = trimestres(equipe).filter((p) => p.lead?.state === "insufficient_sample" || p.cycle?.state === "insufficient_sample").map((p): [string, string] => [etiquette(p.quarter), LIBELLE_INSUFFISANT_RENDU]);
  expect(trous.length, "the witness has an insufficient quarter").toBeGreaterThan(0);
  await verifierEtiquettes320(page, equipe, trous, "trous-temoin-2-320.png");
});

test("E3 the dashboard of the no-data witness at 320 px: its gap label entire in its band or complete in the gap legend, never cut, with a capture", async ({ page }) => {
  test.setTimeout(120000);
  const equipe = temoinSansDonnees(await equipesDeDemo(page));
  const trous = trimestres(equipe).filter((p) => p.state === "no_data").map((p): [string, string] => [etiquette(p.quarter), libelle("tableau.noData")]);
  expect(trous.length, "the witness has a no-data quarter").toBeGreaterThan(0);
  await verifierEtiquettes320(page, equipe, trous, "trous-temoin-3-320.png");
});
