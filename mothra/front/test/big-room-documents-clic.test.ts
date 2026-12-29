// Reserve entry 391 (review of Argus 7a895e8b5, finding R4), task 1.4, design D3, H-12: the wiring of the click step of the documents page.
// The page exports appliquerClic(fichiers, donnees, catalogue, role, effets), the step that follows the read of the route: it composes the files
// (composerFichiersDuClic) then, through the effects passed as parameters, sets or clears the refusal and downloads the texts.
//   effets = { changerRefus(code: string | undefined): void; telecharger(nom: string, contenu: string, type: string): void }
// Level U, no DOM, recording doubles. Red until the function exists; its strength is checked on four mutants (hand-back, never committed):
// (a) no call to the composition, (b) refusal ignored, (c) changerRefus("INTERNAL"), (d) refusal not cleared after a successful click.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ErreurFuseauInconnu } from "@mothra/contract/big-room";

import * as page from "../src/pages/BigRoomDocuments.ts";

type Fichier = { nom: string; type: string; composer: (d: never, c: never, r: string) => string };
type Effets = { changerRefus: (code: string | undefined) => void; telecharger: (nom: string, contenu: string, type: string) => void };
const appliquer = (): ((fichiers: Fichier[], donnees: unknown, catalogue: unknown, role: string, effets: Effets) => void) => {
  const f = (page as unknown as Record<string, unknown>)["appliquerClic"];
  assert.equal(typeof f, "function", "the page must export appliquerClic(fichiers, donnees, catalogue, role, effets)");
  return f as never;
};
const connu = (nom: string, contenu: string): Fichier => ({ nom, type: "text/plain", composer: () => contenu });
const inconnu = (nom: string): Fichier => ({
  nom,
  type: "text/calendar",
  composer: () => {
    throw new ErreurFuseauInconnu("Zone/Inconnue");
  },
});
const enregistreur = () => {
  const refus: (string | undefined)[] = [];
  const telechargements: { nom: string; contenu: string; type: string }[] = [];
  const effets: Effets = {
    changerRefus: (code) => void refus.push(code),
    telecharger: (nom, contenu, type) => void telechargements.push({ nom, contenu, type }),
  };
  return { refus, telechargements, effets };
};

test("unknown zone: the refusal is set to TIME_ZONE_UNSUPPORTED and nothing is downloaded", () => {
  const e = enregistreur();
  appliquer()([inconnu("invitations.ics")], {}, {}, "", e.effets);
  assert.deepEqual(e.refus, ["TIME_ZONE_UNSUPPORTED"]);
  assert.deepEqual(e.telechargements, []);
});

test("unknown zone on one file of several: refusal set, not one text downloaded", () => {
  const e = enregistreur();
  appliquer()([connu("agenda.md", "# agenda"), inconnu("invitations.ics")], {}, {}, "", e.effets);
  assert.deepEqual(e.refus, ["TIME_ZONE_UNSUPPORTED"]);
  assert.deepEqual(e.telechargements, []);
});

test("known data: the refusal is cleared and every text is downloaded once, in the order of the files", () => {
  const e = enregistreur();
  appliquer()([connu("a.md", "1"), connu("b.ics", "2")], {}, {}, "", e.effets);
  assert.deepEqual(e.refus, [undefined]);
  assert.deepEqual(e.telechargements, [
    { nom: "a.md", contenu: "1", type: "text/plain" },
    { nom: "b.ics", contenu: "2", type: "text/plain" },
  ]);
});

test("a refusal set by a first click with an unknown zone is cleared by a second click with known data", () => {
  const e = enregistreur();
  const clic = appliquer();
  clic([inconnu("invitations.ics")], {}, {}, "", e.effets);
  assert.equal(e.refus.at(-1), "TIME_ZONE_UNSUPPORTED");
  clic([connu("agenda.md", "# agenda")], {}, {}, "", e.effets);
  assert.equal(e.refus.at(-1), undefined);
  assert.deepEqual(e.telechargements.map((t) => t.nom), ["agenda.md"]);
});

test("any other failure sets INTERNAL, never the zone code, and downloads nothing", () => {
  const e = enregistreur();
  const autre: Fichier = { nom: "x.md", type: "text/plain", composer: () => { throw new Error("interne"); } };
  appliquer()([autre], {}, {}, "", e.effets);
  assert.deepEqual(e.refus, ["INTERNAL"]);
  assert.deepEqual(e.telechargements, []);
});
