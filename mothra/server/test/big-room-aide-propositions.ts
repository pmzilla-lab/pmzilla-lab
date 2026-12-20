// Helper of the tests of the proposals, of the annual calendar without a model and of the holiday file at start (mothra-bigroom-event-plan, gaps found by
// Ada's review: tests written by the tester agent after the first slice). Level U: invented identifiers and dates, a storage double that serves chosen
// releases, no database. Every value is invented (design BR35).
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { motifsDeNoms } from "@mothra/contract";

export const BASE = "/api/big-room";
export const ORGANISATEUR = { "x-mothra-user": "lead-a" };
const DOSSIER = mkdtempSync(join(tmpdir(), "mothra-br-propositions-"));
let compteur = 0;

export function ecrire(contenu: unknown): string {
  compteur += 1;
  const chemin = join(DOSSIER, `fichier-${compteur}.json`);
  writeFileSync(chemin, typeof contenu === "string" ? contenu : JSON.stringify(contenu));
  return chemin;
}
export const cheminAbsent = (): string => join(DOSSIER, "absent.json");

export interface EvenementDouble {
  release: { id: string; debut: string; fin: string; iterations: Array<{ debut: string; fin: string }> };
  dateEvenement: string | null;
  modele: Record<string, unknown> | null;
  sequence?: number; // as in the storage type (depot.ts): absent reads as 0
}
export const release = (id: string, debut: string, fin: string, modele: Record<string, unknown> | null, dateEvenement: string | null = null): EvenementDouble => ({
  release: { id, debut, fin, iterations: [{ debut, fin }] },
  dateEvenement,
  modele,
});

// A storage that serves the given releases and records every call; the writes are refused (the proposals and the reads write nothing).
export function depotQuiSert(evenements: EvenementDouble[], ecritureAutorisee = false) {
  const appels: string[] = [];
  const depot = {
    lireReleases: async () => { appels.push("lireReleases"); return evenements.map((e) => e.release); },
    lireEvenement: async (id: string) => { appels.push("lireEvenement"); return evenements.find((e) => e.release.id === id) ?? null; },
    lireEvenements: async () => { appels.push("lireEvenements"); return evenements; },
    creerRelease: async () => { appels.push("creerRelease"); throw new Error("write refused"); },
    modifierRelease: async () => { appels.push("modifierRelease"); throw new Error("write refused"); },
    ecrireDateEvenement: async (id: string, date: string, _role: string, modeleEnVigueur: Record<string, unknown>) => {
      appels.push("ecrireDateEvenement");
      if (!ecritureAutorisee) throw new Error("write refused");
      const e = evenements.find((x) => x.release.id === id);
      return e === undefined ? null : { ...e, dateEvenement: date, modele: e.modele ?? modeleEnVigueur };
    },
  };
  return { depot, appels };
}

export function utilisateurs(): DepotMemoire {
  const d = new DepotMemoire();
  const roles: Record<string, string[]> = { "lead-a": ["agile_lead", "author"], "manager-a": ["management"], "author-a": ["author"], "guest-a": [] };
  for (const [id, r] of Object.entries(roles)) { d.utilisateurs.add(id); d.roles.set(id, r); }
  return d;
}

export async function monter(depot: unknown, fichierModele: string | null, fichierFeries: string | null) {
  const journal = journalCapture();
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: { level: "info", stream: journal.stream },
    fiches: { depot: utilisateurs(), calculerCorps: async () => corpsSynthetique(), motifsNoms: motifsDeNoms(["Zorglub Martin"]), reduite: false, aujourdhui: () => "2026-12-14" },
    bigRoom: { depot, fichierModele, fichierFeries },
  };
  const { app, routes } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  await app.ready();
  return { app, routes, journal };
}
