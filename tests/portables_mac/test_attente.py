"""Tâche 1.3 : le vrai script contre un faux lecteur du train et une fausse garde du matin (variables de test du design D11).

L'attente avant la passe (design D2) : le code 4 du lecteur et tout autre code que 0 attendent, une ligne par période d'attente ; le code 0 laisse
passer ; une tête de l'espace de travail sur une branche de travail est un doute ; la garde du matin qui sort en 1, 2 ou 78 attend ; le plafond
de six heures donne une ligne `impossible`, étape `attente` ; les deux lecteurs reçoivent les vrais dossiers du lab, ni jeton de fin ni âge maximal.
"""
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import FINISH_LOCK, PREFIXE, sans_horodatage, Laboratoire, ligne_durees  # noqa: E402

TRAIN = PREFIXE + "attente : train en cours"
MATIN = PREFIXE + "attente : veille ou sauvegarde du matin en cours"


class Attente(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)

    def lignes(self, sortie):
        return sans_horodatage(sortie).splitlines()

    def test_libre_le_code_0_laisse_passer_sans_ligne_d_attente(self):
        self.lab.lecteur([0])
        code, sortie, _ = self.lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn(TRAIN, sortie)
        self.assertNotIn(MATIN, sortie)
        self.assertEqual(self.lab.lignes_resultats()[-1][4], "vert")

    def test_code_4_attend_une_seule_ligne_par_periode_puis_laisse_passer(self):
        self.lab.lecteur([4, 4, 4, 0])
        code, sortie, _ = self.lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lignes(sortie).count(TRAIN), 1)
        self.assertEqual(self.lab.lignes_resultats()[-1][4], "vert")
        self.assertGreaterEqual(self.lab.appels("lecteur"), 4)
        self.assertEqual(self.lab.appels("lanceur"), 1)

    def test_tout_autre_code_attend_comme_le_code_4(self):
        for autre in (1, 2, 127):
            with self.subTest(code=autre):
                lab = Laboratoire(self)
                lab.lecteur([autre, 0])
                code, sortie, _ = lab.rejouer()
                self.assertEqual(code, 0, sortie)
                self.assertEqual(self.lignes(sortie).count(TRAIN), 1)
                self.assertEqual(lab.lignes_resultats()[-1][4], "vert")

    def test_tete_sur_une_branche_de_travail_est_un_doute_meme_quand_le_lecteur_sort_en_0(self):
        self.lab.git("checkout", "-q", "-b", "feat/travail")
        self.lab.lecteur([0])
        code, sortie, _ = self.lab.rejouer(PORTABLES_MAC_PLAFOND="2")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lignes(sortie).count(TRAIN), 1)
        self.assertEqual(self.lab.appels("lanceur"), 0)
        ligne = self.lab.lignes_resultats()[-1]
        self.assertEqual((ligne[4], ligne[5]), ("impossible", "attente"))

    def test_tete_detachee_est_libre(self):
        self.lab.git("checkout", "-q", "--detach")
        self.lab.lecteur([0])
        code, sortie, _ = self.lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertNotIn(TRAIN, sortie)
        self.assertEqual(self.lab.lignes_resultats()[-1][4], "vert")

    def test_tete_illisible_est_un_doute(self):
        (self.lab.espace / ".git" / "HEAD").write_text("n'importe quoi\n", encoding="utf-8")
        self.lab.lecteur([0])
        code, sortie, _ = self.lab.rejouer(PORTABLES_MAC_PLAFOND="2")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.appels("lanceur"), 0)

    def test_garde_du_matin_en_1_2_ou_78_attend(self):
        for refus in (1, 2, 78):
            with self.subTest(code=refus):
                lab = Laboratoire(self)
                lab.garde([refus, 0])
                code, sortie, _ = lab.rejouer()
                self.assertEqual(code, 0, sortie)
                self.assertEqual(self.lignes(sortie).count(MATIN), 1)
                self.assertNotIn(TRAIN, sortie)
                self.assertEqual(lab.lignes_resultats()[-1][4], "vert")

    def test_garde_du_matin_lue_avec_la_commande_runner(self):
        self.lab.garde([0])
        self.lab.rejouer()
        self.assertEqual((self.lab.faux / "garde.args").read_text(encoding="utf-8").split("\n")[0], "runner")

    def test_train_puis_matin_donnent_deux_lignes_dans_cet_ordre(self):
        self.lab.lecteur([4, 0])
        self.lab.garde([1, 0])
        code, sortie, _ = self.lab.rejouer()
        self.assertEqual(code, 0, sortie)
        lignes = self.lignes(sortie)
        self.assertEqual((lignes.count(TRAIN), lignes.count(MATIN)), (1, 1))
        self.assertLess(lignes.index(TRAIN), lignes.index(MATIN))

    def test_plafond_donne_une_ligne_impossible_a_l_etape_attente(self):
        self.lab.lecteur([4])
        # Horloge imposée : un faux `date +%s` rend une valeur figée que seul le faux `sleep` fait avancer, de la durée demandée, sans attendre
        # (le script ne lit le temps que par `date +%s` et ne le laisse passer que par `sleep "$PM_INTERVALLE"` dans cette attente).
        horloge = self.lab.faux / "horloge"
        horloge.write_text("1000\n", encoding="utf-8")
        self.lab._ecrire_script("bin/date", f"""if [ "$1" = "+%s" ]; then cat "{horloge}"
else exec /bin/date "$@"; fi
""")
        self.lab._ecrire_script("bin/sleep", f"""echo $(( $(cat "{horloge}") + ${{1%%.*}} )) > "{horloge}"
""")
        code, sortie, _ = self.lab.rejouer(delai=30, PORTABLES_MAC_PLAFOND="3")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.appels("lanceur"), 0)
        (ligne,) = self.lab.lignes_resultats()
        # Temps passé par les sleep du script (seul moyen d'avancer l'horloge, indépendant de ce que le script écrit) : 3 s, ni moins ni plus.
        self.assertEqual(int(horloge.read_text(encoding="utf-8")), 1003)
        # Durée écrite par le script (colonne 2, secondes) : le plafond, sur la même horloge.
        self.assertEqual(int(ligne[2]), 3)
        self.assertEqual((ligne[4], ligne[5], ligne[6]), ("impossible", "attente", "0"))
        self.assertIn(PREFIXE + "passe impossible : attente", sortie)

    def test_plafond_atteint_sur_une_garde_du_matin_qui_ne_repond_jamais(self):
        self.lab.garde([78])
        code, sortie, _ = self.lab.rejouer(PORTABLES_MAC_PLAFOND="2")
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_resultats()[-1][5], "attente")

    def test_les_deux_lecteurs_recoivent_les_vrais_dossiers_du_lab(self):
        self.lab.lecteur([0])
        self.lab.garde([0])
        code, sortie, _ = self.lab.rejouer()
        self.assertEqual(code, 0, sortie)
        reel = {"PMZILLA_LAB_WORKSPACE": str(self.lab.espace), "PMZILLA_LAB_DATA": str(self.lab.donnees),
                "PMZILLA_LAB_WORKTREES": str(self.lab.lab / "worktrees"), "PMZILLA_LAB_RUN": str(self.lab.lab / "run"),
                "PMZILLA_LAB_CONTEXT": str(self.lab.lab / "contexte")}
        for nom in ("lecteur", "garde"):
            env = self.lab.env_de(nom, 1)
            with self.subTest(lecteur=nom):
                for cle, valeur in reel.items():
                    self.assertEqual(env.get(cle), valeur, cle)
                self.assertNotIn(str(self.lab.job), "".join(env.values()))
                for absente in ("FINISH_LOCK_TOKEN", "PMZILLA_FINISH_LOCK_MAX_AGE", "RUN_ALL_SUITE_TIMEOUT", "UV_OFFLINE", "CLAUDECODE"):
                    self.assertNotIn(absente, env)

    def test_le_lecteur_est_appele_avec_la_forme_refuse_protected(self):
        self.lab.lecteur([0])
        self.lab.rejouer()
        arguments = (self.lab.faux / "lecteur.args").read_text(encoding="utf-8").split("\n")[0].split()
        self.assertEqual(arguments[0], "refuse")
        self.assertEqual(arguments[arguments.index("--common") + 1], self.lab.commun())
        self.assertEqual(arguments[arguments.index("--worktree") + 1], str(self.lab.espace))
        self.assertEqual(arguments[-1], "--protected")


class VraiLecteur(unittest.TestCase):
    """Le vrai tools/finish_lock.py refuse --protected, sans doublure : un verrou tenu par un processus vivant attend, puis la mort du
    processus libère. L'âge maximal posé dans l'environnement du script ne doit pas atteindre le lecteur (il rendrait le verrou périmé)."""

    def test_un_verrou_tenu_fait_attendre_puis_sa_peremption_libere(self):
        lab = Laboratoire(self)
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "alpha", "python", "1.0", "ok")]}])
        titulaire = subprocess.Popen(["sleep", "4"])
        self.addCleanup(titulaire.kill)
        threading.Thread(target=titulaire.wait, daemon=True).start()   # ramasse le processus à sa mort : un zombie répondrait encore au signal 0
        verrou = Path(lab.commun()) / "pmzilla-fin-en-cours"
        verrou.mkdir()
        (verrou / "pid").write_text(str(titulaire.pid), encoding="utf-8")
        (verrou / "debut").write_text(str(int(time.time())), encoding="utf-8")
        (verrou / "branche").write_text("feat/un-train", encoding="utf-8")
        (verrou / "gel").write_text("B feat/un-train\nfin\n", encoding="utf-8")
        debut = time.time()
        code, sortie, _ = lab.rejouer(PORTABLES_MAC_LECTEUR=None, FINISH_LOCK_TOKEN=None)
        self.assertEqual(code, 0, sortie)
        self.assertEqual(sans_horodatage(sortie).splitlines().count(TRAIN), 1)
        self.assertGreaterEqual((lab.faux / "lanceur.n").stat().st_mtime - debut, 3.0, "la passe a démarré avant la fin du verrou tenu")
        self.assertEqual(lab.lignes_resultats()[-1][4], "vert")
        self.assertTrue(FINISH_LOCK.exists())


if __name__ == "__main__":
    unittest.main()
