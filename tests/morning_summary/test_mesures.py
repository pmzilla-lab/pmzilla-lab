"""Les quatre parties de mesure du résumé du matin (reduire-gestes-auteur-mesure, tâche 2.6, design D4) : leur place, leurs clés JSON, la notification sans nom
ni chemin, `inconnu` avec le code 0, l'anglais, et aucune écriture.

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/morning_summary -v
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Labo, HIER, JOUR, MESURES_EN, MESURES_FR, mesures_neutres  # noqa: E402

BRANCHE = "feat/une-branche-secrete"
COMMANDE = "cd /espace && bash /execution/tools/pousser_main.sh feat/a feat/b"


def mesures_de_la_nuit(jour):
    return {"merges": {"state": "ok", "n": 3, "auto": 2, "author": 1,
                       "items": [{"time": "02:15", "branch": BRANCHE, "mode": "auto"}, {"time": "03:30", "branch": "fix/b", "mode": "auto"},
                                 {"time": "04:45", "branch": "chore/c", "mode": "author"}]},
            "delay": {"state": "ok", "need": {"median": 20.0, "p90": 30.0, "n": 3}, "change": {"median": 40.0, "p90": 40.0, "n": 1}},
            "gestures": {"state": "ok", "day": jour.isoformat(), "total": 4, "trains": 2, "questions": 1, "scripts": 1, "answers": 0,
                         "rules": [["route R2", 1], ["cause non imprimée", 1]]}}


def mesures_inconnues(jour):
    return {"merges": {"state": "unknown"}, "delay": {"state": "unknown"}, "gestures": {"state": "unknown", "day": jour.isoformat()}}


class Mesures(Labo):
    def lignes(self, *argv, **options):
        code, sortie, _ = self.lancer(*argv, **options)
        self.assertEqual(code, 0)
        return sortie.splitlines()

    def test_apres_le_doctor_et_avant_les_sources_en_erreur(self):
        self.tout_connu()
        self.json("veille-sources-en-erreur.json", {"date": JOUR, "count": 2})
        lignes = self.lignes()
        self.assertEqual(lignes[4], f"Doctor du {HIER} : 2 problème(s)")
        self.assertEqual(lignes[5:8], MESURES_FR)
        self.assertEqual(lignes[8], "Sources de veille en erreur : 2")

    def test_la_nuit_avec_ses_fusions_et_le_bloc(self):
        lignes = self.lignes(mesures=mesures_de_la_nuit)
        self.assertIn("Fusions depuis la veille d'hier : 3 (automatiques 2, de l'auteur 1)", lignes)
        self.assertIn(f"  02:15 {BRANCHE} (auto)", lignes)
        self.assertIn("  04:45 chore/c (auteur)", lignes)
        self.assertIn("Délai spec → production sur 14 jours : besoin médiane 20.0 h, p90 30.0 h (3) ; change médiane 40.0 h, p90 40.0 h (1)", lignes)
        self.assertIn(f"Gestes de l'auteur le {HIER} : 4 (trains 2, questions 1, scripts 1, réponses 0)", lignes)
        self.assertIn("  1 × route R2", lignes)

    def test_cles_json(self):
        donnees = json.loads(self.lancer("--json", mesures=mesures_de_la_nuit)[1])
        self.assertEqual([k for k in donnees if k in ("merges", "delay", "gestures")], ["merges", "delay", "gestures"])
        self.assertEqual(donnees["merges"]["items"][0]["branch"], BRANCHE)

    def test_notification_sans_nom_ni_commande_ni_chemin(self):
        self.tout_connu()
        code, sortie, _ = self.lancer_planifie(bilans=[], mesures=mesures_de_la_nuit)
        self.assertEqual(code, 0)
        [appel] = self.notifications()
        corps = appel[-1]
        self.assertIn("Fusions depuis la veille d'hier : 3 (automatiques 2, de l'auteur 1)", corps)
        self.assertNotIn("À coller", corps)       # la quatrième partie de mesure est retirée avec le train (test-strategy-old-removal)
        for interdit in (BRANCHE, "fix/b", "pousser_main", "/espace", "/execution", "route R2"):
            self.assertNotIn(interdit, corps)
        self.assertIn(BRANCHE, sortie)       # le Terminal, lui, porte les noms
        self.assertNotIn(COMMANDE, sortie)       # le bloc « À coller » est retiré avec le train (test-strategy-old-removal)
        self.assertNotIn("À coller", sortie)

    def test_chaque_source_illisible_dit_inconnu_avec_le_code_0(self):
        lignes = self.lignes(mesures=mesures_inconnues)
        self.assertEqual(lignes[5:8], ["Fusions depuis la veille d'hier : inconnu", "Délai spec → production sur 14 jours : inconnu",
                                       f"Gestes de l'auteur le {HIER} : inconnu"])

    def test_une_erreur_inattendue_est_inconnue_sans_arret(self):
        def explose(jour):
            raise RuntimeError("secret")
        code, sortie, erreur = self.lancer(mesures=explose)
        self.assertEqual(code, 0)
        self.assertIn("Fusions depuis la veille d'hier : inconnu", sortie)
        self.assertNotIn("secret", sortie + erreur)

    def test_la_vraie_lecture_sans_depot_ni_etapes_est_inconnue_sans_arret(self):
        code, sortie, _ = self.lancer(mesures=None)
        self.assertEqual(code, 0)
        self.assertIn("Fusions depuis la veille d'hier : inconnu", sortie)
        self.assertIn(f"Gestes de l'auteur le {HIER} : inconnu", sortie)

    def test_anglais(self):
        lignes = self.lignes("--language", "en")
        self.assertEqual(lignes[5:8], MESURES_EN)

    def test_le_resume_n_ecrit_aucun_fichier(self):
        avant = sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*") if "osascript.log" not in p.name)
        self.lancer(mesures=mesures_de_la_nuit)
        self.lancer(mesures=None)
        apres = sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*") if "osascript.log" not in p.name)
        self.assertEqual(avant, apres)
        self.assertFalse((self.donnees / "mesures").exists())


if __name__ == "__main__":
    unittest.main()
