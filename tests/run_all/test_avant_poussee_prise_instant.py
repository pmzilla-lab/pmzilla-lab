"""
Passe de nuit du 17/12, revue d'Argus au sommet 4428735d1 (constat 1) : le lanceur date la prise du plancher a la seconde pour qu'elle ne soit dite que dans un rapport du matin.
D2b garde socle.tsv a trois colonnes (date de Paris, suite, arbre court) : l'instant va dans <donnees>/echappements/socle-instants.tsv, une ligne `<instant ISO de Paris avec decalage>\t<suite>\t<arbre court>`.
Niveau suite (run_all), meme montage que test_avant_poussee_socle.py (aucune de ses assertions n'est touchee).

    python3 -m unittest discover -s tests/run_all -v
"""
import re
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from aide_avant_poussee import suite_tracee
from test_avant_poussee_socle import AvecPlancher


class PriseDatee(AvecPlancher):
    def instants(self):
        f = self.donnees / "echappements" / "socle-instants.tsv"
        return [l.split("\t") for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []

    def test_la_prise_porte_son_instant_de_paris_a_cote_de_la_ligne_du_jour(self):
        self.ecrire("tests/beta/test_beta.py", suite_tracee("beta", self.journal, ok=False))
        self.plancher(["beta", "gamma"])
        avant = datetime.now(ZoneInfo("Europe/Paris"))
        resultat = self.lancer("--avant-poussee")
        apres = datetime.now(ZoneInfo("Europe/Paris"))
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        (ligne,) = self.instants()
        instant, suite, arbre = ligne
        self.assertRegex(instant, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:?\d{2}$")
        self.assertEqual(suite, "beta")
        (jour, suite_jour, arbre_jour) = self.prises()[0]
        self.assertEqual((instant[:10], suite, arbre), (jour, suite_jour, arbre_jour), "meme jour, meme suite, meme arbre que la ligne de socle.tsv")
        lu = datetime.fromisoformat(instant)
        self.assertTrue(avant.replace(microsecond=0) <= lu <= apres, (avant, lu, apres))

    def test_une_nuit_sans_prise_n_ecrit_aucun_instant(self):                  # temoin
        self.plancher(["beta", "gamma"])
        self.lancer("--avant-poussee")
        self.assertEqual(self.instants(), [])


if __name__ == "__main__":
    unittest.main()
