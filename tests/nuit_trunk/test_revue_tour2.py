"""
Change test-strategy-night-pass, revue du tour 2 (niveau U), patchs F1 (mesure du même jour), F2 (échéance, instant suivant), F3 (plage non résolue), F8 (jour de la nuit), F9 (enregistrement()
appelé par la production), F10 (mesure.tsv non UTF-8). F6 option (a) et F7 option (b) : rien de nouveau (la tâche 2.5 vient dans une branche suivante).
Interface imposée à tools/nuit_trunk.py :
  jour-de-nuit --instant <secondes depuis l'époque> : écrit AAAA-MM-JJ, la date de Paris de la fin de la plage de la nuit (la plage du dossier de nuit va de 22:00 à 07:00) : à partir de 22:00 de Paris
      la date du lendemain, avant 22:00 la date du jour ; l'heure d'été ou d'hiver du jour ; un instant mal formé : code 2.
  configuration --apres <secondes depuis l'époque> : echeance_s est la première occurrence de HH:MM de Paris strictement après cet instant (au plus tôt le --jour donné), avec l'heure d'été ou d'hiver
      du jour visé (jamais +86 400 s) ; la clé écrite à sa valeur par défaut et la clé absente donnent la même échéance ; sans --apres : HH:MM du --jour, comme avant.

    python3 -m unittest test_revue_tour2   (dans tests/nuit_trunk)
"""
import datetime as dt
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_nuit import Banc, hexa  # noqa: E402
JOUR = "2026-12-10"   # le jour de nuit de ces cas (avant : importé de test_mesure.py, retiré avec le juge)
import nuit_trunk  # noqa: E402

UTC = dt.timezone.utc


def epoque(a, m, j, h, mi):
    return int(dt.datetime(a, m, j, h, mi, tzinfo=UTC).timestamp())












class JourDeNuit(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def jour(self, a, m, j, h, mi, tz="paris"):
        # h, mi : l'heure de Paris voulue ; l'instant est converti sans dépendre du fuseau de la machine
        from zoneinfo import ZoneInfo
        instant = dt.datetime(a, m, j, h, mi, tzinfo=ZoneInfo("Europe/Paris"))
        r = self.b.nuit("jour-de-nuit", "--instant", int(instant.timestamp()))
        self.assertEqual(r.code, 0, r.texte)
        return r.sortie.strip()

    def test_scenario_une_passe_finie_a_23_30_est_la_nuit_du_lendemain(self):
        self.assertEqual(self.jour(2026, 12, 10, 23, 30), "2026-12-11")

    def test_une_passe_de_04_30_est_la_nuit_du_jour(self):
        self.assertEqual(self.jour(2026, 12, 10, 4, 30), "2026-12-10")

    def test_la_limite_est_22_00_de_paris(self):
        self.assertEqual(self.jour(2026, 12, 10, 21, 59), "2026-12-10")
        self.assertEqual(self.jour(2026, 12, 10, 22, 0), "2026-12-11")

    def test_un_lancement_de_jour_garde_la_date_du_jour(self):
        self.assertEqual(self.jour(2026, 12, 10, 13, 0), "2026-12-10")

    def test_fin_de_mois_et_d_annee(self):
        self.assertEqual(self.jour(2026, 12, 31, 23, 0), "2027-01-01")
        self.assertEqual(self.jour(2026, 2, 28, 23, 0), "2026-03-01")

    def test_l_heure_d_ete_et_la_date_de_paris_pas_celle_d_utc(self):
        # 2026-07-10 23:30 de Paris est 21:30 UTC ; 2026-07-10 00:30 de Paris est le 9 à 22:30 UTC
        self.assertEqual(self.jour(2026, 7, 10, 23, 30), "2026-07-11")
        self.assertEqual(self.jour(2026, 7, 10, 0, 30), "2026-07-10")

    def test_instant_mal_forme_code_2(self):
        for valeur in ("demain", "-5", "1.5", ""):
            with self.subTest(valeur=valeur):
                r = self.b.nuit("jour-de-nuit", "--instant", valeur)
                self.assertEqual(r.code, 2)
                self.assertNotIn("invalid choice", r.erreur, "la sous-commande existe : seul l'instant est refusé")


class EcheanceApres(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def conf(self, jour, apres, texte=None):
        args = ["configuration", "--jour", jour, "--apres", apres, "--json"]
        if texte is not None:
            args += ["--fichier", self.b.ecrire(self.b.tmp / "nuit-trunk.conf", texte)]
        r = self.b.nuit(*args)
        self.assertEqual(r.code, 0, r.texte)
        return r.json()["echeance_s"]

    def test_scenario_une_heure_deja_passee_donne_la_prochaine_occurrence(self):
        apres = epoque(2026, 12, 10, 10, 0)   # 11:00 de Paris : 06:30 est passé
        self.assertEqual(self.conf("2026-12-10", apres), epoque(2026, 12, 11, 5, 30))

    def test_scenario_une_passe_dans_la_fenetre_d_indexation_a_son_echeance_tout_de_suite(self):
        apres = epoque(2026, 12, 10, 0, 0)   # 01:00 de Paris, la clé 00:55 est passée mais l'indexation de 07:10 n'est pas finie
        self.assertEqual(self.conf("2026-12-10", apres, "trunk_echeance=00:55\n"), apres)

    def test_une_passe_apres_07_10_garde_la_prochaine_occurrence(self):
        apres = epoque(2026, 12, 10, 6, 12)   # 07:12 de Paris, la clé 07:07 est passée, hors fenêtre
        self.assertEqual(self.conf("2026-12-10", apres, "trunk_echeance=07:07\n"), epoque(2026, 12, 11, 6, 7))

    def test_sans_cle_une_passe_entre_06_30_et_07_10_a_son_echeance_tout_de_suite(self):
        apres = epoque(2026, 12, 10, 5, 45)   # 06:45 de Paris
        self.assertEqual(self.conf("2026-12-10", apres), apres)

    def test_une_heure_a_venir_reste_celle_du_jour(self):
        apres = epoque(2026, 12, 10, 3, 0)
        self.assertEqual(self.conf("2026-12-10", apres), epoque(2026, 12, 10, 5, 30))

    def test_l_instant_exact_n_est_pas_apres_strictement(self):
        self.assertEqual(self.conf("2026-12-10", epoque(2026, 12, 10, 5, 30)), epoque(2026, 12, 11, 5, 30))

    def test_la_cle_ecrite_a_sa_valeur_par_defaut_vaut_la_cle_absente(self):
        apres = epoque(2026, 12, 10, 10, 0)
        self.assertEqual(self.conf("2026-12-10", apres, "trunk_echeance=06:30\n"), self.conf("2026-12-10", apres))
        self.assertEqual(self.conf("2026-12-10", apres, "trunk_echeance=06:30\n"), epoque(2026, 12, 11, 5, 30))

    def test_une_valeur_plus_basse_ecrite_passe_aussi_au_lendemain(self):
        apres = epoque(2026, 12, 10, 10, 0)
        self.assertEqual(self.conf("2026-12-10", apres, "trunk_echeance=05:15\n"), epoque(2026, 12, 11, 4, 15))

    def test_le_passage_a_l_heure_d_ete_n_ajoute_pas_86400_secondes(self):
        apres = epoque(2026, 3, 28, 8, 0)   # le 28 mars 2026 à 09:00 de Paris ; la nuit du 29 passe à l'heure d'été
        attendu = epoque(2026, 3, 29, 4, 30)   # 06:30 CEST, soit 23 h après 06:30 CET
        self.assertEqual(self.conf("2026-03-28", apres), attendu)
        self.assertNotEqual(attendu, epoque(2026, 3, 28, 5, 30) + 86400)

    def test_le_passage_a_l_heure_d_hiver(self):
        apres = epoque(2026, 10, 24, 8, 0)
        self.assertEqual(self.conf("2026-10-24", apres), epoque(2026, 10, 25, 5, 30))   # 06:30 CET, soit 25 h après 06:30 CEST

    def test_apres_mal_forme_code_2(self):
        for valeur in ("hier", "-1", "1.5"):
            with self.subTest(valeur=valeur):
                r = self.b.nuit("configuration", "--jour", "2026-12-10", "--apres", valeur, "--json")
                self.assertEqual(r.code, 2)
                self.assertIn("--apres", r.erreur)




if __name__ == "__main__":
    unittest.main()
