// The optional masking of small numbers (masking-optional D6): the setting of one installation, its bounds and the proposed number.
// Browser-safe subpath `@mothra/contract/petits-nombres`: no import.
export const SEUIL_MIN = 2;
export const SEUIL_MAX = 20;
export const SEUIL_PROPOSE = 5;

export interface ReglagePetitsNombres {
  enabled: boolean;
  threshold: number;
}

// The only way to obtain the threshold in force, read once per request: `null` when masking is off.
export type LireSeuil = () => Promise<number | null>;
