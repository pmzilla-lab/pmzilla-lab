// Sync dates of the follow-up (BR33): the group sync and the Program Sync of each iteration, moved or cancelled with a reason code.
import { JOUR_MS, dansConge, enDate, enMs, lundiDe, ouvrable } from "./dates.ts";
import type { Conge } from "./dates.ts";

export interface SynchroConfiguree {
  active: boolean;
  weekday: string;
  weekOfIteration: number;
}
export interface OccurrenceSynchro {
  type: "group" | "program";
  iteration: number;
  date: string;
  status: "planned" | "moved" | "cancelled";
  // The grouping level of a group sync (2 or 3); none on a Program Sync.
  level?: 2 | 3;
  code?: "sync_moved_holiday" | "sync_cancelled_leave" | "sync_cancelled_no_working_day";
}

const DECALAGE_JOUR: Readonly<Record<string, number>> = { monday: 0, tuesday: 1, wednesday: 2, thursday: 3, friday: 4 };

// With one level there is no sync. From two levels, one group sync precedes each Program Sync of the same iteration. An occurrence inside a leave period is
// cancelled (kept, with its nominal date); on a holiday it moves to the nearest working day of the same week (the earlier one on a tie); a week without a
// working day cancels it, and it never moves to another week.
// With three levels, a second group sync (`groupLevel3`) is placed for level 3, between the level-2 group sync and the Program Sync (BR33).
export function placerSynchros(entree: {
  levels: number;
  iterations: ReadonlyArray<{ debut: string; fin: string }>;
  syncs: { group: SynchroConfiguree; groupLevel3?: SynchroConfiguree; program: SynchroConfiguree };
  feries: readonly string[];
  conges: readonly Conge[];
}): OccurrenceSynchro[] {
  if (entree.levels < 2) return [];
  const feries = new Set(entree.feries);
  const sortie: OccurrenceSynchro[] = [];
  entree.iterations.forEach((iteration, rang) => {
    for (const cle of ["group", "groupLevel3", "program"] as const) {
      const synchro = entree.syncs[cle];
      if (synchro === undefined || !synchro.active) continue;
      if (cle === "groupLevel3" && entree.levels < 3) continue;
      const type = cle === "program" ? "program" : "group";
      const niveau = cle === "group" ? 2 : cle === "groupLevel3" ? 3 : undefined;
      const nominal = enMs(iteration.debut) + ((synchro.weekOfIteration - 1) * 7 + (DECALAGE_JOUR[synchro.weekday] ?? 0)) * JOUR_MS;
      sortie.push({ type, iteration: rang + 1, ...placer(nominal, feries, entree.conges), ...(niveau === undefined ? {} : { level: niveau }) });
    }
  });
  return sortie;
}

function placer(nominal: number, feries: ReadonlySet<string>, conges: readonly Conge[]): Pick<OccurrenceSynchro, "date" | "status" | "code"> {
  const date = enDate(nominal);
  if (dansConge(date, conges)) return { date, status: "cancelled", code: "sync_cancelled_leave" };
  if (ouvrable(nominal, feries)) return { date, status: "planned" };
  const lundi = lundiDe(nominal);
  const ouvres = [0, 1, 2, 3, 4].map((k) => lundi + k * JOUR_MS).filter((t) => !feries.has(enDate(t)));
  if (ouvres.length === 0) return { date, status: "cancelled", code: "sync_cancelled_no_working_day" };
  const libres = ouvres.filter((t) => !dansConge(enDate(t), conges));
  if (libres.length === 0) return { date, status: "cancelled", code: "sync_cancelled_leave" };
  const proche = libres.reduce((a, b) => (Math.abs(b - nominal) < Math.abs(a - nominal) ? b : a));
  return { date: enDate(proche), status: "moved", code: "sync_moved_holiday" };
}
