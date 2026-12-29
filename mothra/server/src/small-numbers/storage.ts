// The storage of the "Small numbers" setting (masking-optional D6): one row at most; `null` when none was ever written (masking off).
import type { ReglagePetitsNombres } from "@mothra/contract";

export interface SmallNumbersStorage {
  readSmallNumbers(): Promise<ReglagePetitsNombres | null>;
  writeSmallNumbers(setting: ReglagePetitsNombres): Promise<void>;
}
