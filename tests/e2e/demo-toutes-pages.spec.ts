// Slice 1 of mothra-public-demo-complete-dataset (task 1.2; design DD10, row E of "Tests"; scenarios "Demo path walked" and "Screen not walked"): written first by
// the tester agent, without reading the code. The walk of every screen of the front's exported screen list on the seeded demo dataset, as admin-a (administrator),
// lead-a (agile lead) and author-synth (author): every navigation link each account sees, each published sheet and its method face, the screen of one sheet, and the
// dashboard of each demo team. On each screen exactly one `banner.synthetic`, no `banner.realReduced`, no `real_counts_not_shown`, no empty state, no axe violation
// (WCAG 2.2 AA); over the walk, at least one verdict, one masked cell and one insufficient sample. The screens reached are recorded; the test fails naming each screen
// of the list that was not reached. Texts are read from the front catalogue (the only source of Mothra's texts). The existing demo-parcours.spec.ts stays unchanged.
// Assumptions of the tester, to confirm and never to weaken: the list is `ECRANS` of mothra/front/src/ecrans.ts (see front/test/ecrans-exportes.test.ts); the screen
// an address shows is read from its fragment (#/ home, #/tableau, #/conviction/..., #/fiches, #/fiche/..., #/comptes, #/big-room), a fragment of a new screen with no
// entry in the table below makes the walk fail naming it; identities are typed in "My account" as in comptes-parcours.spec.ts; the demo teams are the dashboard filter
// options whose label starts with the fiction mark « Démo ». Slice 1: the big room screen is walked without the empty-state check of its release list (the release is
// seeded in slice 2, task 6.2); that check is added by the extension of the walk (task 5.2), never dropped.
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";
import { ECRANS } from "../../mothra/front/src/ecrans.ts";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const COMPTES = ["admin-a", "lead-a", "author-synth"];
const MARQUE = "Démo ";

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  const texte = catalogue[cle];
  if (typeof texte !== "string" || texte.trim() === "") throw new Error("front catalogue: key absent or empty: " + cle);
  return texte;
}
const echapper = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const sansBalises = (s: string) => s.replace(/<[^>]*>/g, "");

const atteints = new Set<string>();

function ecranDe(adresse: string): string {
  const chemin = adresse.split("?")[0];
  if (chemin === "#/" || chemin === "#" || chemin === "") return "squelette";
  if (chemin === "#/tableau") return "tableau";
  if (chemin.startsWith("#/conviction/")) return "conviction";
  if (chemin === "#/fiches") return "fiches";
  if (chemin.startsWith("#/fiche/")) return "fiche";
  if (chemin === "#/comptes") return "comptes";
  if (chemin === "#/big-room") return "bigRoom";
  if (chemin === "#/reglages") return "reglages";
  if (chemin === "#/reglages/organisation") return "organisation";
  throw new Error("screen of this address unknown to the walk (add it to the walk): " + adresse);
}

test.beforeAll(() => {
  const r = spawnSync(process.execPath, [resolve(process.cwd(), "mothra/outils/graine.ts")], {
    env: { ...process.env, MOTHRA_E2E_URL: BASE },
    encoding: "utf8",
    input: "",
    timeout: 120000,
  });
  expect(r.status, "the seed program: " + r.stderr + r.stdout).toBe(0);
});

async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.goto(BASE + "/#/");
  await page.getByLabel(libelle("app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("app.identity.saved") })).toBeVisible();
}

// Exception to "no empty state", founded on the proposal of mothra-public-demo-complete-dataset (openspec/changes/mothra-public-demo-complete-dataset/proposal.md, line 60):
// "the governance wait is left out of the seed until its body is wired, decision of 15/12" (same decision: mothra/outils/graine.ts, header). A conviction address of the
// kind named by that decision (epic_governance_wait) with NO published sheet (read from GET /api/sheets?state=published, never written here) shows the conviction empty
// state; every other check stays required there, and every other kind, published or not, still requires the absence of the empty state.
async function genresPublies(page: Page): Promise<Set<string>> {
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  return new Set(((await lecture.json()) as { sheets: Array<{ chart: string }> }).sheets.map((f) => f.chart));
}
// The only kind the decision names; any other kind without a published sheet stays red.
const GENRES_SANS_GRAINE = ["epic_governance_wait"];
function videAdmis(adresse: string, publies: Set<string>): string[] {
  const m = /^#\/conviction\/([^/?]+)\/?$/.exec(adresse.split("?")[0]);
  return m !== null && GENRES_SANS_GRAINE.includes(m[1]) && !publies.has(m[1]) ? ["conviction.empty"] : [];
}

async function verifierEcran(page: Page, nom: string, adresse: string, admis: string[] = []): Promise<void> {
  const synthetique = sansBalises(libelle("banner.synthetic")).trim();
  await expect(page.getByText(synthetique, { exact: false }), nom + ": exactly one synthetic banner").toHaveCount(1);
  await expect(page.getByText(sansBalises(libelle("banner.realReduced")).trim(), { exact: false }), nom + ": no reduced real banner").toHaveCount(0);
  const corps = await page.locator("body").innerText();
  expect(corps, nom + ": no real_counts_not_shown state").not.toContain("real_counts_not_shown");
  const vides = ["table.empty", "conviction.empty", "accounts.empty"];
  for (const cle of vides.filter((c) => !admis.includes(c))) expect(corps, nom + ": no empty state (" + cle + ")").not.toContain(sansBalises(libelle(cle)).trim());
  const resultat = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(resultat.violations.map((v) => v.id), nom + ": accessibility violations").toEqual([]);
  atteints.add(ecranDe(adresse));
}

test("every screen of the exported list is walked as the three accounts, sheets and method faces included, with the demo teams on the dashboard", async ({ page }) => {
  const textes: string[] = [];
  const verdicts: string[] = [];
  expect(ECRANS.length, "the front exports a non-empty screen list").toBeGreaterThan(0);

  // Every navigation link each account sees.
  for (const compte of COMPTES) {
    await declarer(page, compte);
    const liens = await page.locator("nav a").evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).getAttribute("href") ?? "").filter((h) => h.startsWith("#/")));
    expect(liens.length, compte + ": the navigation offers links").toBeGreaterThanOrEqual(3);
    const publies = await genresPublies(page);
    for (const lien of [...new Set(["#/", ...liens])]) {
      await page.goto(BASE + "/" + lien);
      await verifierEcran(page, compte + " " + lien, lien, videAdmis(lien, publies));
      textes.push(await page.locator("body").innerText());
    }
  }

  // The settings, accounts (no longer a navigation link, linked from the settings page) and organisation screens of the administrator, reached even when the navigation does not link them directly.
  await declarer(page, "admin-a");
  for (const adresse of ["#/reglages", "#/comptes", "#/reglages/organisation"]) {
    await page.goto(BASE + "/" + adresse);
    await verifierEcran(page, "admin-a " + adresse, adresse);
    textes.push(await page.locator("body").innerText());
  }

  // Published sheets as the author: the sheet, its method face, the screen of one sheet.
  await declarer(page, "author-synth");
  const lecture = await page.request.get(BASE + "/api/sheets?state=published");
  expect(lecture.status(), "the published sheets are readable").toBe(200);
  const publiees = ((await lecture.json()) as { sheets: Array<{ id: string; chart: string }> }).sheets;
  expect(publiees.length, "the seed published four sheets or more").toBeGreaterThanOrEqual(4);
  for (const fiche of publiees) {
    const adresse = "#/conviction/" + fiche.chart + "/" + fiche.id;
    await page.goto(BASE + "/" + adresse);
    await expect(page.locator("article.gabarit-fiche"), adresse + ": a sheet is shown").toBeVisible();
    const verdict = page.locator("article.gabarit-fiche .badge[data-etat]").first();
    await expect(verdict, adresse + ": the verdict element").toBeVisible();
    verdicts.push((await verdict.getAttribute("data-etat")) ?? "");
    await verifierEcran(page, adresse, adresse);
    textes.push(await page.locator("body").innerText());
    await page.getByRole("button", { name: libelle("fiche.method.show") }).click();
    await expect(page.getByRole("button", { name: libelle("fiche.method.hide") }), adresse + ": the method face opens").toHaveAttribute("aria-expanded", "true");
    await verifierEcran(page, adresse + " (method)", adresse);
    textes.push(await page.locator("body").innerText());
  }
  const unique = "#/fiche/" + publiees[0].id;
  await page.goto(BASE + "/" + unique);
  await verifierEcran(page, unique, unique);

  // The dashboard of each demo team.
  await page.goto(BASE + "/#/tableau");
  const selecteur = page.locator('select[name="team"]');
  await expect(selecteur).toBeVisible();
  const options = await selecteur.locator("option").evaluateAll((os) => os.map((o) => ({ valeur: (o as HTMLOptionElement).value, texte: (o.textContent ?? "").trim() })));
  const demo = options.filter((o) => o.valeur !== "" && o.texte.startsWith(MARQUE));
  expect(demo.length, "the dashboard filter offers the thirteen demo teams (twelve and the no-data witness); offered: " + options.map((o) => o.texte).join(", ")).toBe(13);
  for (const equipe of demo) {
    const adresse = "#/tableau?team=" + encodeURIComponent(equipe.valeur);
    await page.goto(BASE + "/" + adresse);
    await expect(page.locator('select[name="team"]')).toHaveValue(equipe.valeur);
    await verifierEcran(page, "dashboard " + equipe.texte, adresse);
    textes.push(await page.locator("body").innerText());
  }

  // Over the walk: a verdict, a masked cell, an insufficient sample.
  const tout = textes.join("\n");
  const etat = "verdicts read in sheets: " + verdicts.join(", ");
  expect(verdicts.filter((v) => ["confirmed", "refuted", "not_settled"].includes(v)).length, "at least one verdict in a sheet's badge; " + etat).toBeGreaterThan(0);
  expect(tout, "at least one masked cell over the walk; " + etat).toContain(libelle("cellState.masked"));
  expect(tout, "at least one insufficient sample over the walk; " + etat).toMatch(new RegExp(echapper(libelle("state.insufficient_sample")), "i"));

  // The screens reached: every screen of the list, or the test fails naming each one that was not reached.
  const manquants = ECRANS.filter((e) => !atteints.has(e));
  expect(manquants, "screens of the list not walked: " + manquants.join(", ")).toEqual([]);
});

// Slice 2 (task 5.2; design DD10, scenario "Big room planned" seen from the front): the big room and organisation screens of the seeded demo are not empty. This is the
// check that slice 1 left out for the release list (see the header); added, never dropped. Assumptions of the tester, to confirm and never to weaken: the big room screen
// lists the saved releases and the annual calendar of the current year of the seed's clock; the organisation screen lists the products with their value streams; the
// texts are read from the front catalogue.
test("the big room and organisation screens of the demo show the planned big room, no empty state, axe clean", async ({ page }) => {
  await declarer(page, "admin-a");
  await page.goto(BASE + "/#/reglages/organisation");
  await verifierEcran(page, "admin-a organisation", "#/reglages/organisation");
  let corps = await page.locator("body").innerText();
  expect(corps, "organisation: the demo product is listed").toContain(MARQUE + "Papillonnerie");
  expect(corps, "organisation: no empty product list").not.toContain(sansBalises(libelle("bigRoom.admin.products.empty")).trim());
  for (const flux of ["Valbrume", "Ferlune", "Ombrevive", "Zéphirel"]) expect(corps, "organisation: the value stream " + flux).toContain(MARQUE + flux);

  await declarer(page, "lead-a");
  await page.goto(BASE + "/#/big-room");
  await verifierEcran(page, "lead-a big room", "#/big-room");
  corps = await page.locator("body").innerText();
  expect(corps, "big room: the release list is not empty").not.toContain(sansBalises(libelle("bigRoom.releases.empty")).trim());
  expect(corps, "big room: the annual calendar holds the release").not.toContain(sansBalises(libelle("bigRoom.annual.empty")).trim());
  expect(corps, "big room: the event date is set").not.toContain(sansBalises(libelle("bigRoom.annual.noEvent")).trim());
  // Reading for the spec question 7 (no new requirement): the year the annual calendar opens on and the state of the last release (noEvent shown or not).
  const noEvent = corps.includes(sansBalises(libelle("bigRoom.annual.noEvent")).trim());
  const annees = [...new Set(corps.match(/\b20\d\d\b/g) ?? [])];
  expect(annees.length, "big room: the annual calendar opens on the year(s) " + annees.join(", ") + "; last release noEvent shown: " + noEvent).toBeGreaterThan(0);
  // The products are <option label="..."> with no text: read the label attribute, not the inner text.
  const produits = await page.locator("option").evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).label || (o.textContent ?? "").trim()));
  expect(produits, "big room: the demo product is offered; offered: " + produits.join(", ")).toContain(MARQUE + "Papillonnerie");
});
