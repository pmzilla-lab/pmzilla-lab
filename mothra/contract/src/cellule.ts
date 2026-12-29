// The structured cell (masking-optional): one TypeBox schema, published as contrats/schemas/cellule.schema.json. A cell is a value cell, a
// masked cell (only when masking is on; it has no value property at all) or an absent cell (`no_data`, a NULL read from a view).
import Type from "typebox";
import type { Static } from "typebox";

import { SEUIL_MAX, SEUIL_MIN } from "./reglage-petits-nombres.ts";

// `Type.Literal` so that `Static<>` gives a union discriminated by `state`: testing `state === "masked"` narrows to the cell
// without any `value` property.
export const SchemaCelluleValeur = Type.Object(
  {
    state: Type.Literal("value"),
    value: Type.Integer({ minimum: 0 }),
  },
  { additionalProperties: false },
);

export const SchemaCelluleMasquee = Type.Object(
  {
    state: Type.Literal("masked"),
    threshold: Type.Integer({ minimum: SEUIL_MIN, maximum: SEUIL_MAX }),
  },
  { additionalProperties: false },
);

export const SchemaCelluleSansDonnees = Type.Object({ state: Type.Literal("no_data") }, { additionalProperties: false });

export const SchemaCellule = Type.Union([SchemaCelluleValeur, SchemaCelluleMasquee, SchemaCelluleSansDonnees]);

export type Cellule = Static<typeof SchemaCellule>;

// A measure (a statistic or a share): the value cell holds any number (a median of 3.5 days is not a count).
export const SchemaCelluleMesure = Type.Object(
  {
    state: Type.Literal("value"),
    value: Type.Number(),
  },
  { additionalProperties: false },
);

export const SchemaCelluleMesuree = Type.Union([SchemaCelluleMesure, SchemaCelluleMasquee, SchemaCelluleSansDonnees]);

function verifierSeuil(seuil: number | null): void {
  if (seuil !== null && (!Number.isInteger(seuil) || seuil < 0)) {
    throw new TypeError("seuil : entier positif ou NULL attendu");
  }
}

// The cell of a measure: absent when the view gave NULL; masked when masking is on and the measure is not to be shown, with nothing of it kept.
export function celluleMesure(valeur: number | null, visible: boolean, seuil: number | null): Cellule {
  verifierSeuil(seuil);
  if (valeur !== null && !Number.isFinite(valeur)) {
    throw new TypeError("mesure : nombre fini ou NULL attendu");
  }
  if (valeur === null) {
    return { state: "no_data" };
  }
  if (!visible && seuil !== null) {
    return { state: "masked", threshold: seuil };
  }
  return { state: "value", value: valeur };
}

// A count from a view and the threshold in force (`null`: masking is off, nothing is masked). Nothing of a masked count is kept: no value,
// no estimate, no range.
export function cellule(compte: number | null, seuil: number | null): Cellule {
  verifierSeuil(seuil);
  if (compte !== null && (!Number.isInteger(compte) || compte < 0)) {
    throw new TypeError("compte : entier positif ou NULL attendu");
  }
  if (compte === null) {
    return { state: "no_data" };
  }
  if (seuil !== null && compte < seuil) {
    return { state: "masked", threshold: seuil };
  }
  return { state: "value", value: compte };
}
