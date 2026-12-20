"""
Change test-strategy-escapes (design D6, D4, D5 ; spec tooling-test-escapes, « The learned links are listed in the morning report », « The floor stays within its measured budget », « A quiet floor suite is withdrawn
by itself »). Niveau suite (echappements). Scenarios : « One link learned », « Budget exceeded » (la ligne du matin), « Fourteen quiet days » (la ligne du jour du commit de retrait).
La fonction echappements.lignes_matin(donnees, jour) est de lecture seule ; la ligne de commande ligne-matin la rend une ligne par ligne. Les lignes des sorties du socle sont recalculees a chaque appel :
ligne-matin recoit alors --root et --configuration (hypothese du testeur : le design ne dit pas d'ou lignes_matin tient la racine ; a confirmer par Ulysse).

    bash tests/run_all.sh echappements
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_echappements import Banc, installer_socle  # noqa: E402

JOUR = "2026-12-20"


class AvecBanc(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def lignes(self, jour=JOUR, *supplement):
        r = self.b.ligne_matin(*supplement, jour=jour)
        self.assertEqual(r.code, 0, r.texte)
        return r.sortie.splitlines()


class Liens(AvecBanc):
    def test_scenario_un_lien_appris(self):
        self.b.en_attente(JOUR, [("tools/a.py", "manual")])
        lignes = self.lignes()
        self.assertIn("échappements : 1 liens appris (nuit 2026-12-20)", lignes)
        i = lignes.index("échappements : 1 liens appris (nuit 2026-12-20)")
        self.assertEqual(lignes[i + 1], "  tools/a.py → manual")

    def test_deux_liens_une_ligne_chacun_apres_le_compte(self):
        self.b.en_attente(JOUR, [("tools/b.py", "outils_figes"), ("tools/a.py", "manual")])
        lignes = self.lignes()
        i = lignes.index("échappements : 2 liens appris (nuit 2026-12-20)")
        self.assertEqual(lignes[i + 1:i + 3], ["  tools/a.py → manual", "  tools/b.py → outils_figes"])

    def test_aucun_lien_la_ligne_aucun(self):
        self.assertIn("échappements : aucun", self.lignes())

    def test_les_liens_d_une_autre_nuit_ne_sont_pas_dits(self):
        self.b.en_attente("2026-12-19", [("tools/a.py", "manual")])
        lignes = self.lignes()
        self.assertIn("échappements : aucun", lignes)
        self.assertFalse([l for l in lignes if "tools/a.py" in l])

    def test_la_fonction_lignes_matin_rend_les_memes_lignes(self):
        import echappements
        self.b.en_attente(JOUR, [("tools/a.py", "manual")])
        lignes = echappements.lignes_matin(str(self.b.donnees), JOUR)
        self.assertIn("échappements : 1 liens appris (nuit 2026-12-20)", lignes)
        self.assertIn("  tools/a.py → manual", lignes)

    def test_lecture_seule(self):
        self.b.en_attente(JOUR, [("tools/a.py", "manual")])
        self.b.prises((JOUR, "manual"))
        avant = self.b.instantane()
        self.lignes()
        self.assertEqual(self.b.instantane(), avant)


class Prises(AvecBanc):
    def test_prises_du_jour_comptees_et_nommees(self):
        self.b.prises((JOUR, "manual"), (JOUR, "outils_figes"), ("2026-12-19", "select_suites"))
        ligne = [l for l in self.lignes() if l.startswith("socle : 2 prises (")]
        self.assertEqual(len(ligne), 1, self.lignes())
        self.assertIn("manual", ligne[0])
        self.assertIn("outils_figes", ligne[0])
        self.assertNotIn("select_suites", ligne[0], "la prise d'un autre jour n'est pas dite")

    def test_sans_prise_du_jour_aucune_ligne_de_prises(self):
        self.b.prises(("2026-12-19", "manual"))
        self.assertFalse([l for l in self.lignes() if "prises" in l])


class SortiesDuSocle(AvecBanc):
    def avec_socle(self, durees, **kw):
        installer_socle(self.b, **kw)
        self.b.durees(durees)

    def lignes_socle(self, jour=JOUR):
        return self.lignes(jour, "--root", self.b.depot, "--configuration", self.b.conf)

    def test_scenario_budget_depasse_la_ligne_du_matin(self):
        self.avec_socle({"manual": 57, "outils_figes": 20, "select_suites": 15})
        self.assertIn("socle : budget dépassé (92 s > 60 s), manual sortie", self.lignes_socle())

    def test_la_ligne_de_sortie_est_dite_chaque_nuit_ou_la_sortie_tient(self):
        self.avec_socle({"manual": 57, "outils_figes": 20, "select_suites": 15})
        for jour in ("2026-12-20", "2026-12-21", "2026-12-22"):
            self.assertIn("socle : budget dépassé (92 s > 60 s), manual sortie", self.lignes_socle(jour), jour)

    def test_la_ligne_disparait_quand_le_budget_remonte(self):
        self.avec_socle({"manual": 57, "outils_figes": 20, "select_suites": 15})
        self.b.configuration(socle_budget_s=100)
        self.assertFalse([l for l in self.lignes_socle() if "budget dépassé" in l])

    def test_une_suite_sans_mesure_est_dite(self):
        self.avec_socle({"manual": 10, "select_suites": 15})
        self.assertIn("socle : outils_figes sortie (sans mesure)", self.lignes_socle())

    def test_socle_dans_le_budget_aucune_ligne_de_sortie(self):
        self.avec_socle({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.assertFalse([l for l in self.lignes_socle() if l.startswith("socle : ") and "sortie" in l])

    def test_scenario_quatorze_jours_la_ligne_du_jour_du_commit_de_retrait_une_fois(self):
        installer_socle(self.b, entree="2026-12-20", branche="apprentissage/20270103")
        self.b.durees({"manual": 10, "outils_figes": 20, "select_suites": 15})
        self.b.prises(("2027-01-02", "manual"), ("2027-01-02", "select_suites"))
        r = self.b.outil("appliquer", "--donnees", self.b.donnees, "--jour", "2027-01-03", "--root", self.b.depot, "--configuration", self.b.conf)
        self.assertEqual(r.code, 0, r.texte)
        self.assertIn("socle : outils_figes retirée (14 jours sans échappement)", self.lignes_socle("2027-01-03"))
        self.assertFalse([l for l in self.lignes_socle("2027-01-04") if "retirée" in l], "une seule fois, le jour du commit de retrait")


if __name__ == "__main__":
    unittest.main()
