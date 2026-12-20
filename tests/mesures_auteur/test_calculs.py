"""Médiane, 90e centile au rang le plus proche, phrases clés des trois parties (design D4 et D7), en français et en anglais.

    python3 -m unittest discover -s tests/mesures_auteur -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_mesures import ma  # noqa: E402
import mesures_auteur_messages  # noqa: E402

BILAN = {
    "jour": "2026-12-05",
    "merges": {"state": "ok", "n": 3, "auto": 2, "author": 1,
               "items": [{"time": "02:15", "branch": "feat/a", "mode": "auto"}, {"time": "03:30", "branch": "fix/b", "mode": "auto"},
                         {"time": "04:45", "branch": "chore/c", "mode": "author"}]},
    "delay": {"state": "ok", "need": {"median": 20.0, "p90": 30.0, "n": 3}, "change": {"median": 40.0, "p90": 40.0, "n": 1}},
    "gestures": {"state": "ok", "day": "2026-12-05", "total": 4, "trains": 2, "questions": 1, "scripts": 1, "answers": 0,
                 "rules": [["route R2", 1], ["cause non imprimée", 1]]},
}


class Statistiques(unittest.TestCase):
    def test_mediane_et_p90(self):
        self.assertEqual(ma.resume([30.0, 10.0, 20.0]), {"median": 20.0, "p90": 30.0, "n": 3})

    def test_une_valeur(self):
        self.assertEqual(ma.resume([40.0]), {"median": 40.0, "p90": 40.0, "n": 1})

    def test_rang_le_plus_proche(self):
        valeurs = [float(i) for i in range(1, 11)]       # dix valeurs : rang ceil(0,9 x 10) = 9
        self.assertEqual(ma.resume(valeurs), {"median": 5.5, "p90": 9.0, "n": 10})
        self.assertEqual(ma.resume([float(i) for i in range(1, 12)])["p90"], 10.0)    # onze valeurs : rang ceil(9,9) = 10

    def test_une_decimale(self):
        self.assertEqual(ma.resume([1.04, 1.05, 2.0])["median"], 1.1)

    def test_rien(self):
        self.assertIsNone(ma.resume([]))


class PhrasesCles(unittest.TestCase):
    def lignes(self, bilan=BILAN, langue="fr", notification=False):
        return ma.lignes_bilan(bilan, ma.Messages(ma.CATALOGS, langue), notification=notification)

    def test_francais(self):
        self.assertEqual(self.lignes(), [
            "Fusions depuis la veille d'hier : 3 (automatiques 2, de l'auteur 1)",
            "  02:15 feat/a (auto)", "  03:30 fix/b (auto)", "  04:45 chore/c (auteur)",
            "Délai spec → production sur 14 jours : besoin médiane 20.0 h, p90 30.0 h (3) ; change médiane 40.0 h, p90 40.0 h (1)",
            "Gestes de l'auteur le 2026-12-05 : 4 (trains 2, questions 1, scripts 1, réponses 0)",
            "  1 × route R2", "  1 × cause non imprimée"])

    def test_anglais(self):
        self.assertEqual(self.lignes(langue="en"), [
            "Merges since yesterday's watch: 3 (automatic 2, by the author 1)",
            "  02:15 feat/a (auto)", "  03:30 fix/b (auto)", "  04:45 chore/c (author)",
            "Spec to production delay over 14 days: need median 20.0 h, p90 30.0 h (3); change median 40.0 h, p90 40.0 h (1)",
            "Author's gestures on 2026-12-05: 4 (trains 2, questions 1, scripts 1, answers 0)",
            "  1 × route R2", "  1 × cause non imprimée"])

    def test_notification_sans_nom_ni_commande(self):
        lignes = self.lignes(notification=True)
        self.assertEqual(lignes, [
            "Fusions depuis la veille d'hier : 3 (automatiques 2, de l'auteur 1)",
            "Délai spec → production sur 14 jours : besoin médiane 20.0 h, p90 30.0 h (3) ; change médiane 40.0 h, p90 40.0 h (1)",
            "Gestes de l'auteur le 2026-12-05 : 4 (trains 2, questions 1, scripts 1, réponses 0)"])

    def test_aucune_fusion_mesuree(self):
        bilan = dict(BILAN, delay={"state": "none"},
                     merges={"state": "ok", "n": 0, "auto": 0, "author": 0, "items": []})
        self.assertEqual(self.lignes(bilan)[0], "Fusions depuis la veille d'hier : 0 (automatiques 0, de l'auteur 0)")
        self.assertIn("Délai spec → production sur 14 jours : aucune fusion mesurée", self.lignes(bilan))
        self.assertIn("Spec to production delay over 14 days: no measured merge", self.lignes(bilan, "en"))

    def test_inconnu(self):
        bilan = dict(BILAN, merges={"state": "unknown"}, delay={"state": "unknown"}, gestures={"state": "unknown", "day": "2026-12-05"})
        self.assertEqual(self.lignes(bilan), [
            "Fusions depuis la veille d'hier : inconnu", "Délai spec → production sur 14 jours : inconnu",
            "Gestes de l'auteur le 2026-12-05 : inconnu"])
        self.assertEqual(self.lignes(bilan, "en"), [
            "Merges since yesterday's watch: unknown", "Spec to production delay over 14 days: unknown",
            "Author's gestures on 2026-12-05: unknown"])

    def test_catalogues_coherents(self):
        self.assertEqual(ma.check_catalogs(mesures_auteur_messages.CATALOGS), [])


if __name__ == "__main__":
    unittest.main()
