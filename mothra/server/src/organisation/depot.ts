// The storage of the organisation page of the big room planning (mothra-bigroom-release-calendar, need 1b, task 3.17; BR45): the products, their value
// streams and the attachment of a team seen in the import to one value stream. Current state only, no history. The routes reach the storage through this
// interface only. Free names are real values kept in the `mothra` schema (ADR 0011).

export interface FluxStocke {
  id: string;
  name: string;
  retired: boolean;
  // The opaque identifiers of the teams attached to this value stream.
  teams: string[];
}

export interface ProduitStocke {
  id: string;
  name: string;
  retired: boolean;
  valueStreams: FluxStocke[];
}

export interface OrganisationStockee {
  produits: ProduitStocke[];
  // The opaque identifiers of the teams seen in the import (attached or not).
  equipesVues: string[];
}

// The lasting number of a team (mothra-bigroom-team-labels, R-1114): the one a page shows where the name is not sent.
export interface TeamNumberStore {
  // The number of each identifier given; a team met for the first time gets one, drawn and kept.
  numerosEquipes(teams: readonly string[]): Promise<Map<string, number>>;
}

export interface DepotOrganisation extends TeamNumberStore {
  lireOrganisation(): Promise<OrganisationStockee>;
  creerProduit(name: string): Promise<string>;
  renommerProduit(id: string, name: string): Promise<void>;
  retirerProduit(id: string): Promise<void>;
  creerValueStream(produitId: string, name: string): Promise<string>;
  renommerValueStream(id: string, name: string): Promise<void>;
  retirerValueStream(id: string): Promise<void>;
  // A team is attached to one value stream at most: attaching it again moves it.
  rattacherEquipe(equipe: string, valueStreamId: string): Promise<void>;
}

// Thrown by the storage when a name is already held by an active product (or an active value stream of the product): the route answers 409.
export class NomDejaUtilise extends Error {
  constructor() {
    super("name exists");
    this.name = "NomDejaUtilise";
  }
}
