// The catalogue of a generated document (BR32): a flat record read by key, the one of the interface language. A text missing from it is replaced by the code
// the document was given (never by a text of another language). No placeholder is relied on: a document builds its lines from the data and the texts, so a
// date or a number is never lost when a text has no parameter.
export type CatalogueDocument = Readonly<Record<string, string>>;

export function lire(catalogue: CatalogueDocument, cle: string, repli: string = cle): string {
  const valeur = catalogue[cle];
  return typeof valeur === "string" && valeur.trim() !== "" ? valeur : repli;
}

// The catalogue key of the label of a role of the model (BR28): one variant per role.
export const cleRole = (role: string): string => `bigRoom.label.${role}.${role}`;

export const libelleRole = (catalogue: CatalogueDocument, role: string): string => lire(catalogue, cleRole(role), role);

// The audience of a session: "all", a grouping level, or a role of the model.
export function libelleAudience(catalogue: CatalogueDocument, code: string): string {
  return code === "all" || code === "level2" || code === "level3" ? lire(catalogue, `bigRoom.doc.audience.${code}`, code) : libelleRole(catalogue, code);
}

export const libelleSession = (catalogue: CatalogueDocument, session: string): string => lire(catalogue, `bigRoom.doc.session.${session}`, session);
export const libelleJalon = (catalogue: CatalogueDocument, jalon: string): string => lire(catalogue, `bigRoom.label.milestone.${jalon}`, jalon);
export const libelleNecessite = (catalogue: CatalogueDocument, necessite: string): string => lire(catalogue, `bigRoom.necessity.${necessite}`, necessite);
export const libelleRegle = (catalogue: CatalogueDocument, regle: string): string => lire(catalogue, `bigRoom.doc.rule.${regle}`, regle);
export const libelleRaison = (catalogue: CatalogueDocument, code: string): string => lire(catalogue, `bigRoom.reason.${code}`, code);
export const libelleSynchro = (catalogue: CatalogueDocument, kind: string, niveau: number | null): string =>
  lire(catalogue, kind === "program" ? "bigRoom.sync.program" : "bigRoom.sync.group", kind) + (niveau === null ? "" : " (" + lire(catalogue, "bigRoom.doc.level", "level") + " " + String(niveau) + ")");
