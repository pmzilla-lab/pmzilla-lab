// The service layer of the WIP-age conviction (change mothra-conviction-wip-age, task 7.1; design D9, D11, H-8, H-10): the creation check and the computed
// body of a sheet of kind `wip_age`. It reads the weekly view and the two month-end views through the one masked path of the service (`lireVueMasquee`), the threshold history from the storage, and hands them to `corpsAgeTravailEnCours` of the contract,
// which alone computes the readings, the states and the verdict (`verdictAgeTravailEnCours` is the pure function it calls, handed on below).
// Nothing is computed here: no count, no state, no verdict. The fingerprint of what was read is the only value made here.
// Refusals, before any read or write: a request that carries anything beyond the kind, the scope and the data date (a query text, a threshold value:
// no free query, R-20261103-9), a scope other than `product` (the team scope, the component scope while no component is collected), the real dataset
// (FicheNonServie, the route's 404, D9), a threshold of the seven that is not fixed (SeuilsNonFixes, the route's 409).
// Replaces: nothing. Removal: permanent while the kind `wip_age` is served.
import { CODES_SEUILS, GraphiqueInconnu, KIND_AGE_TRAVAIL_EN_COURS, PorteeNonServie, corpsAgeTravailEnCours, lireSeuils, porteeDeScope, resolveMaskedVerdict, verdictAgeTravailEnCours } from "@mothra/contract";
import type { LireSeuil, Vue } from "@mothra/contract";

import { lireVueMasquee, unmaskedView } from "../service.ts";
import { empreinte, fingerprintSent } from "./depot.ts";
import type { CorpsCalcule } from "./depot.ts";
import { FicheNonServie, isSheetServed } from "./corps.ts";
import type { DependancesCorps } from "./corps.ts";

// The views the service reads: reading 1 (weekly), reading 2 (month ends) and the reference P85. None is served by the generic route of the views (design D9).
const WIP_FLOW_VIEW = "v_wip_flow_weekly";
const WIP_AGE_VIEW = "v_wip_age_monthly";
const CYCLE_REFERENCE_VIEW = "v_wip_cycle_time_reference";

// The seven thresholds the kind reads (design D6): the six of the kind and the sample size of the P85. Until task 7.2 the kind is outside the closed list of
// sheet kinds, so the check is made here and not by the contract's `verifierCreation`. Replaces: nothing. Removal: permanent (same codes as `codesRequis`).
const CODES_REQUIS: readonly string[] = [...CODES_SEUILS.wip, "sample_p85_min_items"];

// The product scope only: a team scope or a component scope (none is collected) is refused (400 INVALID_REQUEST, nothing stored).
function verifierPortee(scope: string): void {
  if (porteeDeScope(scope)?.kind !== "product") throw new PorteeNonServie();
}

// The only properties of a creation request of the kind; any other is a free query or a typed threshold and is refused.
const PROPRIETES_ADMISES: readonly string[] = ["chart", "scope", "dataDate"];

function contractView(dep: DependancesCorps, name: string): Vue {
  const view = dep.contrat.views.find((v) => v.name === name);
  if (view === undefined) {
    throw new Error(`vue absente du contrat : ${name}`);
  }
  return view;
}

export function creerServiceAgeTravail(dep: DependancesCorps): {
  verifierCreation(entree: { chart: string; scope: string }): Promise<void>;
  calculerCorps(contexte: { id: string; chart: string; scope: string; dataDate: string }, readThreshold?: LireSeuil): Promise<CorpsCalcule>;
  // The pure verdict function of the contract, handed on for a caller that must read a verdict from a body again; the service never calls it on its own data.
  verdictDe: typeof verdictAgeTravailEnCours;
} {
  const mode = dep.mode;
  return {
    verdictDe: verdictAgeTravailEnCours,
    async verifierCreation(entree) {
      // No free query: an undeclared property is refused before anything is read.
      for (const cle of Object.keys(entree)) {
        if (!PROPRIETES_ADMISES.includes(cle)) throw new GraphiqueInconnu();
      }
      // The real dataset: not served while the kind is not in the list of the finished kinds (masking-optional D4); the route answers its 404.
      if (!isSheetServed(mode.jeu, KIND_AGE_TRAVAIL_EN_COURS)) throw new FicheNonServie();
      // The product scope, then the seven thresholds in the history (SeuilsNonFixes, or SeuilsIncoherents for an unordered pair, otherwise).
      verifierPortee(entree.scope);
      lireSeuils(await dep.depot.seuils(), CODES_REQUIS, null);
    },
    async calculerCorps(contexte, readThreshold = dep.lireSeuil) {
      if (!isSheetServed(mode.jeu, contexte.chart)) throw new FicheNonServie();
      const historique = await dep.depot.seuils();
      // The scope and the thresholds are checked before any view is read.
      verifierPortee(contexte.scope);
      lireSeuils(historique, CODES_REQUIS, null);
      const premiereLecture = await dep.depot.creeeLe(contexte.id);
      const threshold = await readThreshold();
      const read = (name: string) => lireVueMasquee(dep.acces, contractView(dep, name), threshold);
      const [vue, vueMensuelle, vueReference] = await Promise.all([read(WIP_FLOW_VIEW), read(WIP_AGE_VIEW), read(CYCLE_REFERENCE_VIEW)]);
      const build = (views: { vue: typeof vue; vueMensuelle: typeof vue; vueReference: typeof vue }) => corpsAgeTravailEnCours({
        chart: contexte.chart,
        scope: contexte.scope,
        dataDate: contexte.dataDate,
        premiereLecture,
        historique: historique.map((h) => ({ code: h.code, value: h.value, setOn: h.setOn })),
        ...views,
        empreinte: empreinte(views),
      });
      const full = () => build({ vue: unmaskedView(vue), vueMensuelle: unmaskedView(vueMensuelle), vueReference: unmaskedView(vueReference) });
      const corps = fingerprintSent(resolveMaskedVerdict(build({ vue, vueMensuelle, vueReference }), full, threshold), threshold);
      return { ...corps, chart: contexte.chart, scope: contexte.scope, dataset: mode.jeu };
    },
  };
}
