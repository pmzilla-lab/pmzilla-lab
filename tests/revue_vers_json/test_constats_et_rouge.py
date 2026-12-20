"""Convertisseur revue vers JSON (change review-json-converter, tâche 1.2, ligne 4 de la table Tests) : un rouge seulement quand les lignes `constat :` valides
égalent le nombre de bloquants ; constat mal formé, nature inconnue, passe avec constat : refus. Écrits avant l'outil : rouges.

    bash tests/run_all.sh revue_vers_json
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import CONSTAT_1, CONSTAT_2, AvecDepot, entete, ligne_constat  # noqa: E402


class Rouge(AvecDepot):
    def test_rouge_avec_constats_egaux_aux_bloquants(self):
        r = self.lancer(self.rouge([CONSTAT_1, CONSTAT_2]))
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(r.stdout.strip(), "revue vers json : rouge (2 constats)")
        lu = self.contenu()
        self.assertEqual((lu["verdict"], lu["arbre"]), ("rouge", self.arbre1))
        self.assertEqual(lu["constats"], [{"nature": n, "chemin": c, "raison": q} for n, c, q in (CONSTAT_1, CONSTAT_2)])

    def test_moins_de_constats_que_de_bloquants(self):
        r = self.lancer(self.rouge([CONSTAT_1], bloquants=2))
        self.assertRefus(r, "constats")

    def test_plus_de_constats_que_de_bloquants(self):
        r = self.lancer(self.rouge([CONSTAT_1, CONSTAT_2], bloquants=1))
        self.assertRefus(r)


class ConstatMalForme(AvecDepot):
    def test_nature_inconnue(self):
        r = self.lancer(self.rouge([("style", "tools/a.py", "joli")]))
        self.assertRefus(r, "constats")

    def test_chemin_vide(self):
        r = self.lancer(self.revue([entete(sommet=self.commit1, verdict="a-corriger", bloquants=1), "constat : bug ;  ; une raison"]))
        self.assertRefus(r)

    def test_ligne_sans_separateurs(self):
        r = self.lancer(self.revue([entete(sommet=self.commit1, verdict="a-corriger", bloquants=1), "constat : bug"]))
        self.assertRefus(r)


class VertParDefautInterdit(AvecDepot):
    def test_passe_avec_une_ligne_de_constat(self):
        r = self.lancer(self.revue([entete(sommet=self.commit1), ligne_constat(*CONSTAT_1)]))
        self.assertRefus(r)


if __name__ == "__main__":
    unittest.main()
