// Tasks 3.1 and 3.2 of mothra-public-demo-rebondine (R-835, design D3, D6): a sheet of the demo as the demo itself builds it, without the guided walk. The real
// seed records its thresholds through the threshold route, then one sheet is computed by the real calculation with those values, masking off as when the demo
// opens. The sheet bodies of the seed run are doubles: only the recorded history is read from it.
import { creerAccesPostgres } from "../../src/db/base.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { creerCalculCorps } from "../../src/fiches/corps.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { semer } from "../../../outils/graine.ts";
import { identifiantEquipe } from "@mothra/contract/equipe";
import { AccesFictif, contrat } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import type { BaseJetable } from "./base-jetable.ts";

export interface SeededBody {
  verdict: string;
  explanations: Array<{ name: string; state: string; measure?: { items?: number; part?: number } }>;
  backlog?: { items: { state: string; value?: number } };
}

export async function seededBody(base: BaseJetable, chart: "lead_cycle_h5" | "backlog_h2", team: string): Promise<SeededBody> {
  const config = base.configuration();
  const access = creerAccesPostgres(config);
  const store = creerAccesStockage(config);
  const today = new Date().toISOString().slice(0, 10);
  const options = {
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => null,
    journal: false,
    fiches: { depot: store, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => today },
  };
  const { app } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  try {
    await semer(async (q) => {
      const r = await app.inject({ method: q.methode as "GET" | "POST", url: q.url, headers: { "x-mothra-user": q.utilisateur }, payload: q.corps as object | undefined });
      return { statut: r.statusCode, corps: r.body === "" ? null : (r.json() as unknown) };
    }, today);
    const scope = "team." + identifiantEquipe(team);
    const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => null, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
    const id = await store.creer({ chart, scope, dataDate: today, createdBy: "agile-lead-1" });
    return (await compute.calculerCorps({ id, chart, scope, dataDate: today })) as unknown as SeededBody;
  } finally {
    await app.close();
    await store.fermer();
    await access.fermer();
  }
}
