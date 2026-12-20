// The two data files of the big room planning that the server reads at start (mothra-bigroom-event-plan, tasks 4.2 and 4.3; design BR9, BR25): the big room model
// and the holiday calendars. Both are named by the deployment configuration and written by nobody in Mothra. A fault is a code and a position, never a value
// of a file: no date of a holiday file, no value of the model reaches a log or an answer.
import { readFileSync } from "node:fs";

import { estDateValide, validerModele } from "@mothra/contract/big-room";
import type { CataloguesModele } from "@mothra/contract/big-room";

export type Modele = Record<string, unknown>;
export type LectureModele = { ok: true; modele: Modele } | { ok: false; positions: string[] };

// The catalogues of the front hold the label variants (key bigRoom.label.<notion>.<variant>): read as files, never imported (a server never imports the front).
export function cataloguesDuFront(): CataloguesModele {
  const lire = (nom: string): Record<string, string> => JSON.parse(readFileSync(new URL(`../../../front/src/i18n/${nom}.json`, import.meta.url), "utf8")) as Record<string, string>;
  return { en: lire("en"), fr: lire("fr") };
}

// The model file: absent, unreadable, empty or not JSON is invalid at the position "(file)"; otherwise the closed schema decides (positions of keys only).
export function lireFichierModele(chemin: string | null | undefined, catalogues: CataloguesModele): LectureModele {
  if (typeof chemin !== "string" || chemin === "") return { ok: false, positions: ["(file)"] };
  let valeur: unknown;
  try {
    valeur = JSON.parse(readFileSync(chemin, "utf8"));
  } catch {
    return { ok: false, positions: ["(file)"] };
  }
  const verdict = validerModele(valeur, catalogues);
  return verdict.ok ? { ok: true, modele: valeur as Modele } : { ok: false, positions: verdict.positions };
}

export interface Feries {
  // The dates of each declared calendar, by opaque code.
  calendriers: ReadonlyMap<string, readonly string[]>;
  // Codes and positions only: the position is the opaque code of a calendar, or "(file)".
  fautes: ReadonlyArray<{ code: "HOLIDAY_CALENDAR_MISSING"; position: string }>;
}

const MOTIF_CODE_CALENDRIER = /^[a-z0-9][a-z0-9-]{0,31}$/;

// The holiday data file { "calendars": { "<opaque code>": ["YYYY-MM-DD", ...] } }: a calendar holding an invalid date, or a code that is not opaque, is missing.
export function lireFeries(chemin: string | null | undefined): Feries {
  const vide = (position: string): Feries => ({ calendriers: new Map(), fautes: [{ code: "HOLIDAY_CALENDAR_MISSING", position }] });
  if (typeof chemin !== "string" || chemin === "") return vide("(file)");
  let valeur: unknown;
  try {
    valeur = JSON.parse(readFileSync(chemin, "utf8"));
  } catch {
    return vide("(file)");
  }
  const declares = (valeur as { calendars?: unknown } | null)?.calendars;
  if (declares === null || typeof declares !== "object" || Array.isArray(declares)) return vide("(file)");
  const calendriers = new Map<string, readonly string[]>();
  const fautes: Array<{ code: "HOLIDAY_CALENDAR_MISSING"; position: string }> = [];
  for (const [code, dates] of Object.entries(declares)) {
    if (MOTIF_CODE_CALENDRIER.test(code) && Array.isArray(dates) && dates.every((d) => estDateValide(d))) calendriers.set(code, dates as string[]);
    else fautes.push({ code: "HOLIDAY_CALENDAR_MISSING", position: MOTIF_CODE_CALENDRIER.test(code) ? code : "(calendar)" });
  }
  return { calendriers, fautes };
}
