// Path of an argument sheet under the roles of the local accounts (mothra-local-accounts task 6.2; mothra-server, "Writing routes check the
// caller's role"), on the synthetic dataset of the throwaway database and its users (UTILISATEURS_SYNTHETIQUES in
// tests/mothra_donnees/jeu_synthetique.py, task 3.2; the two roles of `author-synth` and `reviewer-synth`, which the existing specs keep using,
// come from D-W2-3, task 5.1): `lead-a` (agile_lead, author) drafts, completes and publishes; `lead-b` (agile_lead, reviewer) reviews;
// `guest-a` (no role) is refused a creation with 403 ROLE_REQUIRED. The sheet path is driven through the API, as fiche-parcours.spec.ts is; the
// refusal of `guest-a` is also played in the browser: the identifier is typed in the field of the header, the dashboard then offers no button to make a
// sheet (create_sheet needs author); the label of `error.ROLE_REQUIRED` (mothra/front/src/api/vue.ts) is read from
// the catalogue (the only source of Mothra's texts), which must also hold a non-empty label in French. The dataset of this pass holds no
// transition: the verdict is `insufficient_sample`. The thresholds are posted by `lead-a` (author role) when the history lacks them.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const REDACTEUR = "lead-a";
const RELECTEUR = "lead-b";
const INVITE = "guest-a";
const EN_TETE = "x-mothra-user";
const GRAPHIQUE = "lead_cycle_h1";
const CODES_REQUIS = ["h1_lower", "h1_upper", "sample_median_min_items", "sample_p85_min_items"];
const SEUILS: Record<string, number> = { h1_lower: 1.5, h1_upper: 3, sample_median_min_items: 5, sample_p85_min_items: 20 };

const en = (utilisateur: string) => ({ [EN_TETE]: utilisateur });

// The label of a catalogue key in one language: the catalogues are read from the tree (the run starts from the repository root, run_e2e.sh).
function libelle(langue: "en" | "fr", cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), `mothra/front/src/i18n/${langue}.json`), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

// Copy of `identifiantEquipe` (mothra/contract/src/equipe.ts), not imported (same reason as CODES_REQUIS): the opaque identifier of a team name, to aim at a
// team by its name instead of by its rank (R-20261215-84: the dataset of the pass holds 21 teams, the first by identifier is no longer team C).
function identifiantEquipe(nom: string): string {
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < nom.length; i += 1) {
    const c = nom.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 2654435761);
    h2 = Math.imul(h2 ^ c, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  const hex = (n: number) => (n >>> 0).toString(16).padStart(8, "0");
  return `${hex(h2)}${hex(h1)}`;
}
// The team kept by this spec: team C of the generic set (A to D, no transition: verdict insufficient_sample for both hypotheses), cells of 1 to 4 tickets masked.
const EQUIPE_VISEE = "équipe C";

async function equipeEtDate(request: APIRequestContext): Promise<{ scope: string; dataDate: string }> {
  const reponse = await request.get(`${BASE}/api/dashboards/lead_cycle`);
  expect(reponse.status()).toBe(200);
  const corps = (await reponse.json()) as { dataDate: string; teams: Array<{ teamId: string }> };
  expect(corps.teams.length).toBeGreaterThan(0);
  const visee = identifiantEquipe(EQUIPE_VISEE);
  expect(corps.teams.map((t) => t.teamId), `the dashboard holds ${EQUIPE_VISEE}`).toContain(visee);
  return { scope: `team.${visee}`, dataDate: corps.dataDate };
}

async function poserSeuils(request: APIRequestContext): Promise<void> {
  const lu = await request.get(`${BASE}/api/thresholds`);
  expect(lu.status()).toBe(200);
  const presents = new Set(((await lu.json()) as { thresholds: Array<{ code: string }> }).thresholds.map((s) => s.code));
  for (const code of CODES_REQUIS.filter((c) => !presents.has(c))) {
    const pose = await request.post(`${BASE}/api/thresholds`, { headers: en(REDACTEUR), data: { code, value: SEUILS[code], setOn: "2026-10-27" } });
    expect(pose.status(), code).toBe(200);
  }
}

test.describe("sheet path under the roles: lead-a, lead-b, guest-a", () => {
  test("guest-a, known but without a role, is refused a creation with ROLE_REQUIRED, whose label the front catalogue holds", async ({ request }) => {
    await poserSeuils(request);
    const { scope, dataDate } = await equipeEtDate(request);
    const reponse = await request.post(`${BASE}/api/sheets`, { headers: en(INVITE), data: { chart: GRAPHIQUE, scope, dataDate } });
    expect(reponse.status()).toBe(403);
    expect(await reponse.json()).toEqual({ error: "ROLE_REQUIRED" });
    // The front translates the code through its catalogue key; both languages hold a non-empty label for it.
    expect(libelle("en", "error.ROLE_REQUIRED")).not.toBe("");
    expect(libelle("fr", "error.ROLE_REQUIRED")).not.toBe("");
  });

  test("in the browser, guest-a is not offered the creation of a sheet from the dashboard", async ({ page, request }) => {
    await poserSeuils(request);
    const reponse = await page.goto(`${BASE}/#/tableau`);
    expect(reponse?.status()).toBe(200);
    await expect(page.getByRole("heading", { name: "Lead time against cycle time" })).toBeVisible();
    // The identifier of the caller, in the field of the header.
    await page.getByLabel("Identifier", { exact: true }).fill(INVITE);
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: libelle("en", "app.identity.saved") })).toBeVisible();
// The front offers only the actions the roles allow (create_sheet needs author): no button to make a sheet for guest-a; the refusal of the
    // server, played through the API above, is the authority.
    await expect(page.getByRole("button", { name: libelle("en", "tableau.makeSheet") })).toHaveCount(0);
  });

  test("an unknown user is still refused UNKNOWN_USER, not ROLE_REQUIRED", async ({ request }) => {
    const { scope, dataDate } = await equipeEtDate(request);
    const reponse = await request.post(`${BASE}/api/sheets`, { headers: en("nobody-synth"), data: { chart: GRAPHIQUE, scope, dataDate } });
    expect(reponse.status()).toBe(403);
    expect(await reponse.json()).toEqual({ error: "UNKNOWN_USER" });
  });

  test("lead-a drafts, completes and publishes; lead-b reviews; guest-a and the roles keep their limits", async ({ request }) => {
    await poserSeuils(request);
    const { scope, dataDate } = await equipeEtDate(request);

    // Draft by lead-a, with the question only: the effect and the cause come at the completion.
    const creation = await request.post(`${BASE}/api/sheets`, { headers: en(REDACTEUR), data: { chart: GRAPHIQUE, scope, dataDate, managementQuestion: "predictability" } });
    expect(creation.status()).toBe(200);
    const brouillon = (await creation.json()) as { id: string; state: string };
    expect(brouillon.state).toBe("draft");
    const fiche = `${BASE}/api/sheets/${brouillon.id}`;

    // A draft without effect and cause is not reviewable: lead-b is refused until lead-a has completed it.
    const tropTot = await request.post(`${fiche}/review`, { headers: en(RELECTEUR) });
    expect(tropTot.status()).toBe(422);
    expect(await tropTot.json()).toEqual({ error: "EFFECT_OR_CAUSE_MISSING" });

    // Completion: guest-a and lead-b (no author role) are refused by the guard; lead-a completes.
    const complement = { effect: { text: "Work waits long before it starts.", lang: "en" }, cause: { text: "The ready queue is rarely sorted.", lang: "en" } };
    for (const intrus of [INVITE, RELECTEUR]) {
      const refus = await request.patch(fiche, { headers: en(intrus), data: complement });
      expect(refus.status(), intrus).toBe(403);
      expect(await refus.json(), intrus).toEqual({ error: "ROLE_REQUIRED" });
    }
    const completion = await request.patch(fiche, { headers: en(REDACTEUR), data: complement });
    expect(completion.status()).toBe(200);
    const complete = (await completion.json()) as { state: string; verdict: string };
    expect(complete.state).toBe("draft");
    expect(complete.verdict).toBe("insufficient_sample");

    // Review: guest-a and lead-a (no reviewer role) are refused by the guard; lead-b reviews.
    for (const intrus of [INVITE, REDACTEUR]) {
      const refus = await request.post(`${fiche}/review`, { headers: en(intrus), data: { managementQuestion: "predictability", ...complement } });
      expect(refus.status(), intrus).toBe(403);
      expect(await refus.json(), intrus).toEqual({ error: "ROLE_REQUIRED" });
    }
    const relecture = await request.post(`${fiche}/review`, { headers: en(RELECTEUR), data: { managementQuestion: "predictability", ...complement } });
    expect(relecture.status()).toBe(200);
    const relue = (await relecture.json()) as { state: string; verdict: string };
    expect(relue.state).toBe("reviewed");
    expect(relue.verdict).toBe("insufficient_sample");

    // Publication: lead-b (reviewer, not author) and guest-a are refused by the guard; lead-a publishes.
    for (const intrus of [INVITE, RELECTEUR]) {
      const refus = await request.post(`${fiche}/publish`, { headers: en(intrus) });
      expect(refus.status(), intrus).toBe(403);
      expect(await refus.json(), intrus).toEqual({ error: "ROLE_REQUIRED" });
    }
    const publication = await request.post(`${fiche}/publish`, { headers: en(REDACTEUR) });
    expect(publication.status()).toBe(200);
    const publiee = (await publication.json()) as { state: string; verdict: string; publishedOn?: string };
    expect(publiee.state).toBe("published");
    expect(publiee.verdict).toBe("insufficient_sample");
    expect(publiee.publishedOn).toBeDefined();

    // The published version is frozen and reads the same; a second publication is refused.
    const relue2 = await request.get(fiche);
    expect(relue2.status()).toBe(200);
    expect(((await relue2.json()) as { state: string }).state).toBe("published");
    const encore = await request.post(`${fiche}/publish`, { headers: en(REDACTEUR) });
    expect(encore.status()).toBe(409);
    expect(await encore.json()).toEqual({ error: "VERSION_FROZEN" });
  });

  test("guest-a is refused a threshold, and reads the sheets without a role", async ({ request }) => {
    const pose = await request.post(`${BASE}/api/thresholds`, { headers: en(INVITE), data: { code: "h1_lower", value: 1.5, setOn: "2026-10-27" } });
    expect(pose.status()).toBe(403);
    expect(await pose.json()).toEqual({ error: "ROLE_REQUIRED" });
    const liste = await request.get(`${BASE}/api/sheets?state=published`);
    expect(liste.status()).toBe(200);
  });
});
