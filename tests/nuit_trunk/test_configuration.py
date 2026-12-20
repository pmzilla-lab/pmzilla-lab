"""
Change test-strategy-night-pass, design D8 (niveau U) : les trois clés de configuration de la nuit du trunk et leurs défauts (R-20261210-96 (4), postérieure à R-20261210-52 : les clés
remplacent le seuil vide en dur) ; revue du tour 1, F4 et F1 (l'échéance par défaut est 06:30 heure de Paris, jamais six heures après le début).
Interface imposée à tools/nuit_trunk.py :
  python3 -I tools/nuit_trunk.py configuration --jour AAAA-MM-JJ [--fichier F] [--json]
      lit le fichier de configuration de la tâche (une ligne « clé=valeur », les lignes vides et celles qui commencent par # sont ignorées, les clés inconnues aussi) ; fichier absent ou
      sans clé : les défauts ; --json : {"fenetre": <commits poussés>, "seuil": <taux>, "echeance": "HH:MM", "echeance_s": <secondes depuis l'époque>} ;
      clés : trunk_fenetre (entier au moins 1, défaut 20), trunk_seuil (nombre de 0 à 1, défaut 0.1), trunk_echeance (HH:MM heure de Paris, défaut 06:30) ;
      echeance_s : l'instant HH:MM de Paris du jour donné (la date de Paris de la fin de la plage), l'heure d'été ou d'hiver du jour, jamais le fuseau de la machine ;
      une valeur mal formée : code 4, « nuit_trunk : source illisible (configuration) » sur l'erreur standard, rien sur la sortie standard, la valeur jamais répétée.
Le fichier de la tâche est lu par tools/portables_mac.sh : voir test_nuit_trunk_revue.py (niveau G).

    bash tests/run_all.sh nuit_trunk
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_nuit import Banc  # noqa: E402

UTC = dt.timezone.utc


def epoque(annee, mois, jour, heure, minute):
    return int(dt.datetime(annee, mois, jour, heure, minute, tzinfo=UTC).timestamp())


class AvecConfiguration(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def lire(self, texte=None, jour="2026-12-10"):
        args = ["configuration", "--jour", jour, "--json"]
        if texte is not None:
            args += ["--fichier", self.b.ecrire(self.b.tmp / "nuit-trunk.conf", texte)]
        return self.b.nuit(*args)


class Defauts(AvecConfiguration):
    def test_sans_fichier_les_trois_defauts_de_d8(self):
        r = self.lire()
        self.assertEqual(r.code, 0, r.texte)
        j = r.json()
        self.assertEqual(j["echeance"], "06:30")

    def test_fichier_absent_les_defauts(self):
        r = self.b.nuit("configuration", "--jour", "2026-12-10", "--fichier", self.b.tmp / "absent.conf", "--json")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(r.json()["echeance"], "06:30")

    def test_fichier_de_commentaires_les_defauts(self):
        r = self.lire("# rien\n\n# trunk_fenetre=3\n")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(r.json()["echeance"], "06:30")

    def test_l_echeance_par_defaut_est_06_30_de_paris_en_hiver(self):
        self.assertEqual(self.lire(jour="2026-12-10").json()["echeance_s"], epoque(2026, 12, 10, 5, 30))

    def test_l_echeance_par_defaut_est_06_30_de_paris_en_ete(self):
        self.assertEqual(self.lire(jour="2026-07-10").json()["echeance_s"], epoque(2026, 7, 10, 4, 30))

    def test_l_echeance_ne_depend_pas_du_fuseau_de_la_machine(self):
        # Banc.nuit lance l'outil sans TZ : l'instant est celui de Paris, pas celui de UTC (06:30 UTC serait 07:30 de Paris en hiver)
        self.assertNotEqual(self.lire(jour="2026-12-10").json()["echeance_s"], epoque(2026, 12, 10, 6, 30))


class Cles(AvecConfiguration):
    def test_chaque_cle_change_sa_valeur_et_laisse_les_autres_aux_defauts(self):
        r = self.lire("trunk_echeance=05:15\n")
        self.assertEqual(r.json()["echeance"], "05:15")
        self.assertEqual(r.json()["echeance_s"], epoque(2026, 12, 10, 4, 15))

    def test_les_trois_cles_ensemble_avec_commentaires_lignes_vides_et_cle_inconnue(self):
        r = self.lire("# la nuit du trunk\n\nune_autre_cle=1\ntrunk_echeance=06:00\n")
        self.assertEqual(r.code, 0, r.texte)
        j = r.json()
        self.assertEqual((j["echeance"], j["echeance_s"]), ("06:00", epoque(2026, 12, 10, 5, 0)))

    def test_une_valeur_mal_formee_code_4_et_la_valeur_n_est_jamais_repetee(self):
        for ligne in ("trunk_echeance=25:00", "trunk_echeance=06:60", "trunk_echeance=6h30", "trunk_echeance=", "trunk_echeance=06:30:00"):
            with self.subTest(ligne=ligne):
                r = self.lire(ligne + "\n")
                self.assertEqual(r.code, 4, r.texte)
                self.assertEqual(r.sortie, "")
                self.assertIn("source illisible (configuration)", r.erreur)
                valeur = ligne.split("=", 1)[1]
                if valeur:
                    self.assertNotIn(valeur, r.erreur.replace("source illisible (configuration)", ""))

    def test_un_fichier_non_utf8_code_4(self):
        chemin = self.b.tmp / "nuit-trunk.conf"
        chemin.write_bytes(b"trunk_fenetre=\xff\xfe\n")
        r = self.b.nuit("configuration", "--jour", "2026-12-10", "--fichier", chemin, "--json")
        self.assertEqual((r.code, r.sortie), (4, ""), r.texte)

    def test_un_dossier_a_la_place_du_fichier_code_4(self):
        (self.b.tmp / "nuit-trunk.conf").mkdir()
        r = self.b.nuit("configuration", "--jour", "2026-12-10", "--fichier", self.b.tmp / "nuit-trunk.conf", "--json")
        self.assertEqual((r.code, r.sortie), (4, ""), r.texte)

    def test_un_jour_mal_forme_est_un_usage_code_2(self):
        r = self.b.nuit("configuration", "--jour", "demain", "--json")
        self.assertEqual(r.code, 2, r.texte)
        self.assertIn("jour attendu", r.erreur)

    def test_la_lecture_n_ecrit_rien(self):
        self.assertEqual(self.lire("trunk_fenetre=5\n").code, 0)
        avant = sorted(p.name for p in self.b.tmp.rglob("*"))
        self.lire("trunk_fenetre=5\n")
        self.assertEqual(sorted(p.name for p in self.b.tmp.rglob("*")), avant)


if __name__ == "__main__":
    unittest.main()
