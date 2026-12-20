"""Convertisseur revue vers JSON (change review-json-converter, tâche 1.1, lignes 1 à 3 de la table Tests) : le vert valide, l'en-tête, la forme et le modèle,
le sommet contre l'arbre, le fichier (lien, taille). Écrits avant l'outil : rouges.

    bash tests/run_all.sh revue_vers_json
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import PREFIXE, AvecDepot, entete  # noqa: E402


class VertValide(AvecDepot):
    def test_revue_verte_donne_le_json_vert(self):
        r = self.lancer(self.verte())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), PREFIXE + "vert")
        self.assertEqual(self.contenu(), {"format": 1, "arbre": self.arbre1, "verdict": "vert", "constats": []})

    def test_le_sommet_se_lit_dans_le_depot_donne(self):
        r = self.lancer(self.verte(sommet=self.commit2), arbre=self.arbre2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.contenu()["arbre"], self.arbre2)


class EnteteFormeModele(AvecDepot):
    def test_sans_entete(self):
        r = self.lancer(self.revue(["Pas d'en-tête.", "Rien."]))
        self.assertRefus(r)

    def test_entete_mal_formee(self):
        r = self.lancer(self.revue(["revue : forme=complete ; modele=opus", "x"]))
        self.assertRefus(r)

    def test_autre_forme(self):
        r = self.lancer(self.verte(forme="ordinaire"))
        self.assertRefus(r, "forme")

    def test_autre_modele(self):
        r = self.lancer(self.verte(modele="sonnet"))
        self.assertRefus(r, "modele")


class SommetContreArbre(AvecDepot):
    def test_sommet_court(self):
        r = self.lancer(self.verte(sommet=self.commit1[:12]))
        self.assertRefus(r, "sommet")

    def test_autre_arbre(self):
        r = self.lancer(self.verte(sommet=self.commit2), arbre=self.arbre1)
        self.assertRefus(r, "arbre")

    def test_sommet_inconnu(self):
        r = self.lancer(self.verte(sommet="0123456789abcdef0123456789abcdef01234567"))
        self.assertRefus(r)


class Fichier(AvecDepot):
    def test_lien_symbolique(self):
        vraie = self.verte()
        lien = self.tmp / "lien-revue.md"
        os.symlink(vraie, lien)
        r = self.lancer(lien)
        self.assertRefus(r, "fichier")

    def test_fichier_trop_gros(self):
        gros = self.revue([entete(sommet=self.commit1), "x" * 65536])
        self.assertGreater(gros.stat().st_size, 65536)
        r = self.lancer(gros)
        self.assertRefus(r, "fichier")


if __name__ == "__main__":
    unittest.main()
