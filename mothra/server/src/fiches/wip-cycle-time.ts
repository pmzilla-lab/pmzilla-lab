// The service layer of the WIP-cycle-time conviction (change mothra-conviction-wip-cycle-time, tasks 5.1 and 5.2; design D9, D10): the creation check and
// the computed body of a sheet of kind `wip_cycle_time`. It reads the two month-end views through the one masked path of the service and the threshold history
// from the storage, and hands them to `wipCycleTimeBody` of the contract, which alone computes. Only the fingerprint of what was read is made here.
// Refusals, before any read or write: a property beyond the kind, the scope and the data date (400), a scope other than `product` (400), a threshold not
// fixed or inconsistent (409). A kind not open on the dataset (404) is refused by corps.ts alone, before it delegates here.
// Replaces: nothing. Removal: permanent while the kind `wip_cycle_time` is served.
import { GraphiqueInconnu, KIND_WIP_CYCLE_TIME, PorteeNonServie, criterionOfSheet, lireSeuils, porteeDeScope, resolveMaskedVerdict, wipCycleTimeBody } from "@mothra/contract";
import type { LireSeuil, Vue } from "@mothra/contract";
import { codesRequis } from "@mothra/contract/listes-fiche";

import { lireVueMasquee, unmaskedView } from "../service.ts";
import { empreinte, fingerprintSent } from "./depot.ts";
import type { CorpsCalcule } from "./depot.ts";
import type { DependancesCorps } from "./corps.ts";

// Neither view is served by the generic route of the views (design D9).
const WIP_AGE_VIEW = "v_wip_age_monthly";
const CYCLE_VIEW = "v_wip_cycle_time_monthly";

// The only properties of a creation request of the kind; any other is a free query or a typed threshold and is refused.
const ADMITTED_PROPERTIES: readonly string[] = ["chart", "scope", "dataDate"];

function requireProductScope(scope: string): void {
  if (porteeDeScope(scope)?.kind !== "product") throw new PorteeNonServie();
}

function contractView(dep: DependancesCorps, name: string): Vue {
  const view = dep.contrat.views.find((v) => v.name === name);
  if (view === undefined) {
    throw new Error(`vue absente du contrat : ${name}`);
  }
  return view;
}

export function createWipCycleTimeService(dep: DependancesCorps): {
  verifierCreation(entry: { chart: string; scope: string }): Promise<void>;
  calculerCorps(context: { id: string; chart: string; scope: string; dataDate: string }, readThreshold?: LireSeuil): Promise<CorpsCalcule>;
} {
  const mode = dep.mode;
  return {
    async verifierCreation(entry) {
      for (const key of Object.keys(entry)) {
        if (!ADMITTED_PROPERTIES.includes(key)) throw new GraphiqueInconnu();
      }
      requireProductScope(entry.scope);
      lireSeuils(await dep.depot.seuils(), codesRequis(KIND_WIP_CYCLE_TIME), null);
    },
    async calculerCorps(context, readThreshold = dep.lireSeuil) {
      const history = (await dep.depot.seuils()).map((h) => ({ code: h.code, value: h.value, setOn: h.setOn }));
      // The scope and the thresholds are checked before any view is read.
      requireProductScope(context.scope);
      lireSeuils(history, codesRequis(KIND_WIP_CYCLE_TIME), null);
      const firstReading = await dep.depot.creeeLe(context.id);
      const threshold = await readThreshold();
      const read = (name: string) => lireVueMasquee(dep.acces, contractView(dep, name), threshold);
      const [ageView, cycleView] = await Promise.all([read(WIP_AGE_VIEW), read(CYCLE_VIEW)]);
      const build = (views: { ageView: typeof ageView; cycleView: typeof cycleView }) => wipCycleTimeBody({
        chart: context.chart,
        scope: context.scope,
        dataDate: context.dataDate,
        firstReading,
        history,
        ...views,
        fingerprint: empreinte(views),
      });
      const full = () => build({ ageView: unmaskedView(ageView), cycleView: unmaskedView(cycleView) });
      const body = fingerprintSent(resolveMaskedVerdict(build({ ageView, cycleView }), full, threshold), threshold);
      const criterion = criterionOfSheet("wip_cycle_time", history, firstReading);
      return { ...body, criterion, chart: context.chart, scope: context.scope, dataset: mode.jeu };
    },
  };
}
