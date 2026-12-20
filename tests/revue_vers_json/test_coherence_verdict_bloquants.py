"""Convertisseur revue vers JSON (change review-json-converter) : le convertisseur se suffit sur la cohérence verdict / bloquants (revue d'Argus, tour 1, patch 1).
Exigences : « A review to correct gives a red only when its findings match the blocking count » (scénarios « Green with a finding », « Fewer findings than blocking »)
et « A refusal writes nothing and never yields a green » (code 6, rien écrit, jamais de vert par défaut).

    bash tests/run_all.sh revue_vers_json
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import CONSTAT_1, AvecDepot, entete  # noqa: E402


class CoherenceVerdictBloquants(AvecDepot):
    def test_passe_avec_bloquants_non_nuls_refuse(self):
        r = self.lancer(self.revue([entete(sommet=self.commit1, verdict="passe", bloquants=2), "Rien à signaler."]))
        self.assertRefus(r)

    def test_verdict_inconnu_refuse_ni_rouge_ni_vert(self):
        for verdict in ("bloque", "PASSE", "", "vert"):
            with self.subTest(verdict=verdict):
                r = self.lancer(self.revue([entete(sommet=self.commit1, verdict=verdict, bloquants=0), "Rien."]))
                self.assertRefus(r)
                r = self.lancer(self.revue([entete(sommet=self.commit1, verdict=verdict, bloquants=1), "constat : %s ; %s ; %s" % CONSTAT_1]))
                self.assertRefus(r)

    def test_a_corriger_sans_bloquant_refuse_pas_de_rouge_sans_constat(self):
        r = self.lancer(self.revue([entete(sommet=self.commit1, verdict="a-corriger", bloquants=0), "Rien de bloquant."]))
        self.assertRefus(r)


if __name__ == "__main__":
    unittest.main()
