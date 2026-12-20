"""Convertisseur revue vers JSON (change review-json-converter, tâche 1.3, lignes 5 à 7 de la table Tests) : un refus ne touche pas la sortie existante, la sortie
écrite atomiquement est relue telle quelle (selection_juge retiré), la ligne de commande est stricte. Écrits avant l'outil : rouges.

    bash tests/run_all.sh revue_vers_json
"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import CONSTAT_1, CONSTAT_2, AvecDepot, exiger_outil  # noqa: E402


class RienEcritSurRefus(AvecDepot):
    def test_la_sortie_existante_reste_intacte(self):
        self.sortie.write_text("ancien contenu\n")
        os.utime(self.sortie, (1000000000, 1000000000))
        avant = (self.sortie.read_text(), self.sortie.stat().st_mtime_ns)
        r = self.lancer(self.verte(forme="ordinaire"))
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertEqual((self.sortie.read_text(), self.sortie.stat().st_mtime_ns), avant)

    def test_aucun_fichier_temporaire_ne_reste(self):
        self.lancer(self.verte(modele="haiku"))
        self.assertEqual(list(self.sortie.parent.iterdir()), [])

    def test_apres_un_succes_seul_le_fichier_de_sortie_existe(self):
        r = self.lancer(self.verte())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([p.name for p in self.sortie.parent.iterdir()], [self.sortie.name])


class SortieLue(AvecDepot):
    # selection_juge retiré (tâche 2.5, D7) : l'aller-retour avec le juge n'existe plus ; la sortie est lue directement, mêmes contenus attendus
    def test_le_vert_est_ecrit_pour_l_arbre_donne(self):
        exiger_outil()
        self.assertEqual(self.lancer(self.verte()).returncode, 0)
        lu = json.loads(self.sortie.read_text(encoding="utf-8"))
        self.assertEqual((lu["arbre"], lu["verdict"], lu["constats"]), (self.arbre1, "vert", []))

    def test_le_rouge_est_ecrit_et_les_constats_sont_inchanges(self):
        self.assertEqual(self.lancer(self.rouge([CONSTAT_1, CONSTAT_2])).returncode, 1)
        lu = json.loads(self.sortie.read_text(encoding="utf-8"))
        self.assertEqual((lu["arbre"], lu["verdict"]), (self.arbre1, "rouge"))
        self.assertEqual(lu["constats"], [{"nature": n, "chemin": c, "raison": q} for n, c, q in (CONSTAT_1, CONSTAT_2)])

    def test_les_quatre_cles_exactement(self):
        self.lancer(self.verte())
        self.assertEqual(set(json.loads(self.sortie.read_text())), {"format", "arbre", "verdict", "constats"})


class LigneDeCommandeStricte(AvecDepot):
    def test_arbre_non_hexadecimal(self):
        r = self.lancer(self.verte(), arbre="HEAD")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout, "")
        self.assertFalse(self.sortie.exists())

    def test_arbre_en_majuscules(self):
        r = self.lancer(self.verte(), arbre=self.arbre1.upper())
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse(self.sortie.exists())

    def test_arbre_trop_court(self):
        r = self.lancer(self.verte(), arbre=self.arbre1[:12])
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse(self.sortie.exists())

    def test_sans_arguments(self):
        r = self.lancer_brut()
        self.assertEqual((r.returncode, r.stdout), (2, ""))

    def test_sans_sortie(self):
        r = self.lancer_brut(str(self.verte()), self.arbre1)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertFalse(self.sortie.exists())

    def test_option_inconnue(self):
        r = self.lancer(self.verte(), extra=("--force",))
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertFalse(self.sortie.exists())

    def test_argument_en_trop(self):
        r = self.lancer(self.verte(), extra=("supplementaire",))
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertFalse(self.sortie.exists())


if __name__ == "__main__":
    unittest.main()
