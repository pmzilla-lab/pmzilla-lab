"""
Change test-strategy-night-pass, revue du tour 1 (niveau U), arbitrages d'Ulysse : F3 (a) la mesure d'une nuit verte, F7 (b) les poussées inconnues, F2 les suites instables lues et mesurées,
F9 les chiffres non ASCII d'une ligne de mesure. Scénarios de la spec `tooling-night-pass` : « Unstable suite », « Missed suite learned » (côté dénominateur du taux).
Interface imposée à tools/nuit_trunk.py :
  mesure ... --verte   la nuit n'a aucun défaut : aucun enregistrement de bissection n'est lu (un enregistrement du même jour est ignoré), tous les comptes de défauts sont nuls
      (manquees [], malgre_selection [], non_attribue 0, instables 0, restes_un_jour 0), poussees_du_jour est compté comme pour une nuit rouge ; --ecrire écrit alors la ligne du jour de
      DATA/nuit/mesure.tsv (date, champ du fautif vide, 0, 0, 0, 0, 0, poussées, 0, 0) et jamais DATA/juge/carte-apprise.tsv ; le taux compte donc toutes les nuits (design D5, « one line per night »).
  poussees.tsv illisible : poussees_du_jour vaut null (et non 0), la colonne des poussées de mesure.tsv vaut « ? », une nuit rouge est non attribuée ; lire_mesures lit « ? » comme None
      dans cette seule colonne ; taux(lignes, fenetre) écarte les lignes dont poussees est None (ni leurs manquées ni leurs poussées ; elles ne comptent pas dans la fenêtre).
  lire_mesures : seuls les chiffres ASCII sont des nombres ; toute autre ligne : code 4 « source illisible (mesure) », jamais une trace d'exception.

    bash tests/run_all.sh nuit_trunk
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_nuit import Banc  # noqa: E402
JOUR = "2026-12-10"
import nuit_trunk  # noqa: E402


class PousseesInconnues(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def test_un_point_d_interrogation_ailleurs_que_dans_les_poussees_est_illisible(self):
        for ligne in (JOUR + "\t\t?\t0\t0\t0\t0\t5\t0\t0", JOUR + "\t\t0\t0\t?\t0\t0\t5\t0\t0", JOUR + "\t\t0\t0\t0\t0\t?\t5\t0\t0"):
            with self.subTest(ligne=ligne):
                self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", ligne + "\n")
                r = self.b.nuit("ligne-matin", "--donnees", self.b.donnees, "--jour", JOUR)
                self.assertEqual(r.code, 4, r.texte)


class ChiffresNonAscii(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def test_scenario_un_chiffre_non_ascii_est_une_source_illisible_jamais_une_trace(self):
        for chiffre in ("²", chr(0xFF11), chr(0x663)):
            for colonne in (2, 7, 8, 9):
                with self.subTest(chiffre=chiffre, colonne=colonne):
                    champs = [JOUR, "", "0", "0", "0", "0", "0", "5", "0", "0"]
                    champs[colonne] = chiffre
                    self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", "\t".join(champs) + "\n")
                    for commande in (("ligne-matin", "--donnees", self.b.donnees, "--jour", JOUR),):
                        r = self.b.nuit(*commande)
                        self.assertEqual(r.code, 4, r.texte)
                        self.assertIn("source illisible (mesure)", r.erreur)
                        self.assertNotIn("Traceback", r.erreur)

    def test_les_chiffres_ascii_restent_lus(self):
        self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", JOUR + "\t\t0\t0\t0\t0\t0\t5\t0\t0\n")
        self.assertEqual(self.b.nuit("ligne-matin", "--donnees", self.b.donnees, "--jour", JOUR).code, 0)

    def test_la_fonction_leve_illisible_pas_valueerror(self):
        chemin = self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", JOUR + "\t\t²\t0\t0\t0\t0\t5\t0\t0\n")
        with self.assertRaises(nuit_trunk.Illisible):
            nuit_trunk.lire_mesures(chemin)


if __name__ == "__main__":
    unittest.main()
