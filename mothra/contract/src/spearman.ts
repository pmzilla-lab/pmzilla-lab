// The one rank function of the contract (conviction C, change mothra-conviction-wip-age, then the WIP-cycle-time conviction, design D4, R-20261219-13).
// Pure: no I/O. Average ranks for ties; Spearman's rho is Pearson's coefficient of the ranks, and 0 when a series is constant.
// Replaces: the private rank function and the one-series rho of corps-age-travail-en-cours.ts. Removal: permanent while a conviction reads a rank association.

export function rangsMoyens(valeurs: readonly number[]): number[] {
  const ordre = valeurs.map((v, i) => ({ v, i })).sort((a, b) => a.v - b.v);
  const res: number[] = new Array(valeurs.length).fill(0);
  let debut = 0;
  while (debut < ordre.length) {
    let fin = debut;
    while (fin + 1 < ordre.length && ordre[fin + 1].v === ordre[debut].v) fin++;
    const moyen = (debut + fin) / 2 + 1;
    for (let k = debut; k <= fin; k++) res[ordre[k].i] = moyen;
    debut = fin + 1;
  }
  return res;
}

export function rhoDeSpearman(x: readonly number[], y: readonly number[]): number {
  const n = x.length;
  if (n < 2 || y.length !== n) return 0;
  const r = rangsMoyens(x);
  const t = rangsMoyens(y);
  const mr = r.reduce((s, v) => s + v, 0) / n;
  const mt = t.reduce((s, v) => s + v, 0) / n;
  let cov = 0;
  let vr = 0;
  let vt = 0;
  for (let i = 0; i < n; i++) {
    cov += (r[i] - mr) * (t[i] - mt);
    vr += (r[i] - mr) ** 2;
    vt += (t[i] - mt) ** 2;
  }
  return vr === 0 || vt === 0 ? 0 : cov / Math.sqrt(vr * vt);
}
