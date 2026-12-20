"""
Voie 1 (change test-strategy-night-without-freeze, design D1, D3, D4 ; spec tooling-night-pass, « The night verdict of main is the complete suite on the synthetic dataset » et « The night measures
the defects the judge missed ») : le vrai tools/portables_mac.sh, après une ligne de preuve lourde. Scénarios : « Red night », « Impossible night », « Green night », « Suite selected by every push of the day »
(sans poussée du jour : un rouge d'environnement), « Red already known ».
Une nuit ne pose AUCUNE marque (ci/preuve-nuit-rouge), n'écrit AUCUN enregistrement nuit/<jour>/bissection.json ni action.json, ne lance aucune bissection et n'appelle AUCUNE enveloppe. Une ligne rouge appelle la
mesure de D4 : une ligne dans nuit/mesure.tsv (hypothèse du testeur : dix colonnes, la deuxième vide, puis échappements, environnement, déjà connus), sans commit nommé. Les variables de test PORTABLES_MAC_POINT,
_ENVELOPPE, _TRUNK, _ECHEANCE et _ATTENTE_VERROU n'existent plus (tâche 1.1) ; le script ne nomme plus pousser_main.sh.

    bash tests/run_all.sh portables_mac
"""
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_portables import SCRIPT  # noqa: E402
from test_lourde import VERT, AvecLourde, vieille_ligne  # noqa: E402
import nuit_trunk  # noqa: E402

ROUGE_CONTENEUR = [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : alpha beta"]}]
VARIABLES_RETIREES = ("PORTABLES_MAC_POINT", "PORTABLES_MAC_ENVELOPPE", "PORTABLES_MAC_TRUNK", "PORTABLES_MAC_ECHEANCE", "PORTABLES_MAC_ATTENTE_VERROU")


class AvecNuit(AvecLourde):
    def setUp(self):
        super().setUp()
        self.nuit = self.lab.donnees / "ci" / "preuve-nuit-rouge"
        self.jour = nuit_trunk.jour_de_nuit(time.time())
        self.lab.ecrire_lourde([vieille_ligne(self.ancien)])   # main a bougé depuis la dernière ligne vert : la plage n'est pas vide
        self.commit("tools/autre.py")

    def ecrits(self):
        """Ce que la nuit a pu écrire d'une bissection ou d'une action : rien."""
        return sorted(str(p.relative_to(self.lab.donnees)) for p in (self.lab.donnees / "nuit").glob("*/*.json")) if (self.lab.donnees / "nuit").exists() else []

    def mesures(self):
        chemin = self.lab.donnees / "nuit" / "mesure.tsv"
        return [l.split("\t") for l in chemin.read_text(encoding="utf-8").splitlines() if l.strip()] if chemin.exists() else []


class RienNeGele(AvecNuit):
    def test_scenario_nuit_rouge_ni_marque_ni_enregistrement_ni_bissection(self):
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[7]), ("rouge", "alpha,beta"), "la ligne de preuve lourde garde ses suites rouges")
        self.assertFalse(self.nuit.exists(), "aucune marque de nuit")
        self.assertEqual(self.ecrits(), [], "ni enregistrement de bissection ni d'action")
        for mot in ("bissection", "revert", "suspension", "retour au dernier vert"):
            self.assertNotIn(mot, sortie.lower(), mot)

    def test_scenario_nuit_impossible_aucune_marque_ni_bissection(self):
        self.lab.doublure("conteneur", [{"code": 2}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "impossible")
        self.assertFalse(self.nuit.exists())
        self.assertEqual(self.ecrits(), [])

    def test_scenario_nuit_verte_ni_marque_ni_bissection(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert")
        self.assertFalse(self.nuit.exists())
        self.assertEqual(self.ecrits(), [])

    def test_une_marque_laissee_dans_le_dossier_de_donnees_n_est_ni_retiree_ni_lue(self):
        self.nuit.parent.mkdir(parents=True, exist_ok=True)
        self.nuit.write_text("2026-12-06 rouge abc\n", encoding="utf-8")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert")
        self.assertEqual(self.nuit.read_text(encoding="utf-8"), "2026-12-06 rouge abc\n", "le script ne touche plus à la marque")
        self.assertNotIn("suspension", sortie.lower())

    def test_le_texte_du_script_ne_connait_plus_ni_la_marque_ni_la_bissection_ni_l_enveloppe(self):
        texte = SCRIPT.read_text(encoding="utf-8")
        for mot in ("preuve-nuit-rouge", "bissection", "pousser_main", "pm_marque_nuit", "marque-nuit", "nuit-trunk-ecriture", *VARIABLES_RETIREES):
            self.assertNotIn(mot, texte, mot)


class MesureDUneLigneRouge(AvecNuit):
    def test_scenario_deux_rouges_nouveaux_et_aucun_commit_nomme(self):
        # remplace test_scenario_aucune_poussee_du_jour_deux_rouges_d_environnement_et_aucun_commit_nomme (T4) : la classe « rouge d'environnement » et la colonne des échappements du juge sont retirées par la bascule
        # (nuit_trunk.py : deux classes, nouveaux et déjà connus, aucun commit nommé) ; deux rouges sans ligne précédente sont deux rouges nouveaux (colonne 3)
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = [m for m in self.mesures() if m[0] == self.jour]
        self.assertEqual(len(ligne), 10, ligne)
        self.assertEqual(ligne[1], "", "aucun commit nommé")
        self.assertEqual(ligne[2:5], ["2", "0", "0"], "deux rouges nouveaux, colonne 4 gardée à 0, aucun déjà connu")

    def test_scenario_rouge_deja_connu_la_ligne_precedente_etait_rouge_sur_les_memes_suites(self):
        precedente = vieille_ligne(self.ancien, "rouge")
        precedente[6], precedente[7] = "conteneur", "alpha,beta"
        self.lab.ecrire_lourde([precedente])
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = [m for m in self.mesures() if m[0] == self.jour]
        self.assertEqual(ligne[2:5], ["0", "0", "2"], "deux rouges déjà connus, aucun d'environnement")

    def test_la_mesure_ne_pose_aucune_marque_et_ne_nomme_aucun_commit_dans_la_sortie(self):
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        _, sortie, _ = self.lancer()
        self.assertNotIn(self.lab.sommet(), sortie)
        self.assertNotIn(self.ancien, sortie)

    def test_une_nuit_verte_ne_compte_aucun_rouge_dans_aucune_classe(self):
        self.lancer()
        for ligne in [m for m in self.mesures() if m[0] == self.jour]:
            self.assertEqual(ligne[2:5], ["0", "0", "0"], ligne)


if __name__ == "__main__":
    unittest.main()
