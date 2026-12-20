// The storage of the big room planning (mothra-bigroom-release-calendar, tasks 3.5 and 3.6; design BR2, BR4, BR48): a release, its calendar of iterations
// and the copy of the settings of the organisation made when it is created. The routes never see a driver: they reach the storage through this
// interface only. No method writes the settings of the organisation (their writer is the later administration change, BR48).
import type { Iteration } from "@mothra/contract/big-room";

import type { OrganisationStockee } from "../organisation/depot.ts";

// A release as read back: its identifier, its dates and its iterations in order. The number of iterations is the length of the list, never stored.
export interface ReleaseStockee {
  id: string;
  debut: string;
  fin: string;
  iterations: Iteration[];
  // Need 1b: the display name, the product, the covered value streams and the teams kept at creation. A release of need 1a holds none of them (null, empty
  // lists): it is shown to be completed (D1b-3).
  name: string | null;
  productId: string | null;
  valueStreamIds: string[];
  teams: string[];
}

// A calendar the route has already checked with `verifierCalendrier`, and the account role of the writer (never the identifier of the account: Q9).
export interface CalendrierAEnregistrer {
  debut: string;
  fin: string;
  iterations: readonly Iteration[];
  role: "agile_lead";
  // The display name, already checked (BR50).
  name: string;
  // The value streams and teams to keep with the release: given at creation, and at the edition of a release that holds none (completion); absent
  // otherwise (what the release kept stays).
  choix?: { valueStreamIds: readonly string[]; equipes: readonly string[] };
  // The big room model in force at the creation, copied into the release (BR25); absent when no valid model is in force.
  modele?: Record<string, unknown>;
}

// A release with its event date (the latest recorded, null before the first) and the model copied into it (null before its copy).
export interface EvenementStocke {
  release: ReleaseStockee;
  dateEvenement: string | null;
  modele: Record<string, unknown> | null;
  // The dated changes of the event date after the first (0 before any, and for a first write): the SEQUENCE of the calendar files (BR31). Absent: 0.
  sequence?: number;
}

export interface DepotBigRoom {
  // The releases with the dates in force (the latest recorded), the newest first, bounded. With a date (YYYY-MM-DD): only the release that starts the earliest
  // after it, whatever its age (never bounded by the read limit of the list); an empty list when there is none.
  lireReleases(apresLe?: string): Promise<ReleaseStockee[]>;
  // One release by its identifier, whatever its age (never bounded by the read limit of the list); null when it does not exist.
  lireRelease(id: string): Promise<ReleaseStockee | null>;
  // Creates a release: copies the size scale and the load threshold in force (the neutral defaults while none is stored) and records its dates.
  creerRelease(entree: CalendrierAEnregistrer): Promise<ReleaseStockee>;
  // Records new dates for a release (insert only, the earlier ones stay); null when the release does not exist, nothing written.
  modifierRelease(id: string, entree: CalendrierAEnregistrer): Promise<ReleaseStockee | null>;
  // The products, value streams and teams seen in the import, to deduce the teams of a release (BR46).
  lireOrganisation(): Promise<OrganisationStockee>;
  // The event plan of one release (event date, copied model); null when the release does not exist.
  lireEvenement(id: string): Promise<EvenementStocke | null>;
  // Every release with its event date and copied model, the newest first, bounded. With a year (YYYY): every release whose dates overlap the year, whatever its
  // age (never bounded by the read limit of the list).
  lireEvenements(annee?: string): Promise<EvenementStocke[]>;
  // Records an event date (insert only, dated). A release without a copied model receives the model in force, once, in the same transaction (BR25).
  // Null when the release does not exist, nothing written.
  ecrireDateEvenement(id: string, date: string, role: "agile_lead", modeleEnVigueur: Record<string, unknown>): Promise<EvenementStocke | null>;
}
