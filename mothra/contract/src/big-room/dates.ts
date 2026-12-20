// Date helpers shared by the pure functions of the big room model (BR27, BR29, BR33). Dates are "YYYY-MM-DD" strings, computed in UTC, no clock read.
export const JOUR_MS = 86_400_000;
export const JOURS_ANGLAIS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"] as const;

export interface Conge {
  from: string;
  to: string;
}

export const enMs = (d: string): number => Date.parse(`${d}T00:00:00Z`);
export const enDate = (ms: number): string => new Date(ms).toISOString().slice(0, 10);
export const jourSemaine = (ms: number): number => new Date(ms).getUTCDay();

// A valid date is a "YYYY-MM-DD" string of a day that exists: anything else is refused, never read as NaN.
export function estDateValide(d: unknown): d is string {
  if (typeof d !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(d)) return false;
  const ms = enMs(d);
  return !Number.isNaN(ms) && enDate(ms) === d;
}

// A working day: Monday to Friday and not a day of the given calendar.
export const ouvrable = (ms: number, feries: ReadonlySet<string>): boolean => jourSemaine(ms) !== 0 && jourSemaine(ms) !== 6 && !feries.has(enDate(ms));

export const dansConge = (date: string, conges: readonly Conge[]): boolean => conges.some((c) => c.from <= date && date <= c.to);

// The Monday of the week that holds the day.
export const lundiDe = (ms: number): number => ms - ((jourSemaine(ms) + 6) % 7) * JOUR_MS;
