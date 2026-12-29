"""Tâche 1.4 : jamais à côté d'un train (design D2). Le lecteur est relu toutes les secondes (variable de test) du début de la préparation à la fin du
relancement ; un train arrête l'étape ou envoie TERM au groupe du lanceur, le script survit, retire l'arbre, n'écrit aucune ligne `vert` et recommence
après le code 0 ; une seconde interruption donne une ligne `impossible`, étape `train`."""
import os
import signal
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, sans_horodatage, Laboratoire, ligne_durees  # noqa: E402

PENDANT = PREFIXE + "train pendant la passe : lanceur arrêté, reprise après le train"
VERT = [ligne_durees("ESSAI-2", "alpha", "python", "1.0", "ok")]


class TrainPendantLaPasse(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)

    def test_un_train_pendant_la_passe_arrete_le_lanceur_et_la_passe_repart_apres(self):
        lab = self.lab
        # appel 1 : attente avant la passe ; appels 2 et 3 : relectures de la passe ; appel 4 : l'attente après le train. Le train (code 4) n'est annoncé qu'une fois le piège TERM du faux lanceur posé :
        # sinon le TERM peut arriver avant lui et tuer le lanceur sans trace (course sur le signal, Q24).
        lab.lecteur([0, 0, 4, 0], attendre={3: "lanceur.pret.1"})
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 0}, {"code": 0, "lignes": VERT}], dormir={1: 8})
        proc = lab.demarrer_rejeu()
        pgid_du_script = os.getpgid(proc.pid)
        sortie, erreur = proc.communicate(timeout=120)
        self.assertEqual(proc.returncode, 0, sortie + erreur)   # le script a survécu au TERM envoyé au groupe du lanceur
        # le lanceur 1 a reçu TERM, dans un groupe qui est le sien et qui n'est pas celui du script
        self.assertTrue((lab.faux / "lanceur.term.1").exists(), "le lanceur n'a pas reçu TERM")
        pgid = (lab.faux / "lanceur.pgid.1").read_text(encoding="utf-8").strip()
        self.assertTrue(pgid.isdigit())
        self.assertNotEqual(int(pgid), pgid_du_script)   # le groupe du lanceur (celui de la tâche de fond) n'est pas celui du script
        # la passe recommence après le code 0 : un second lanceur, une seule ligne, verte, l'arbre retiré
        self.assertEqual(lab.appels("lanceur"), 2)
        lignes = lab.lignes_resultats()
        self.assertEqual([ligne[4] for ligne in lignes], ["vert"])
        self.assertEqual(sans_horodatage(sortie).splitlines().count(PENDANT), 1)
        self.assertFalse((lab.job / "lab" / "arbre").exists())

    def test_un_term_au_script_arrete_aussi_le_groupe_du_lanceur_avant_de_retirer_l_arbre_et_le_verrou(self):
        lab = self.lab
        lab.lecteur([0])
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 0}], dormir={1: 30})
        proc = lab.demarrer_rejeu()
        pid_fichier = lab.faux / "lanceur.pid.1"
        limite = time.time() + 60
        while not pid_fichier.exists() and time.time() < limite:
            time.sleep(0.1)
        self.assertTrue(pid_fichier.exists(), "le lanceur n'a pas démarré")
        pid_lanceur = int(pid_fichier.read_text(encoding="utf-8").strip())
        proc.send_signal(signal.SIGTERM)   # le TERM vise le script lui-même (launchctl bootout ou kickstart -k), pas le groupe du lanceur
        proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 143)
        self.assertTrue((lab.faux / "lanceur.term.1").exists(), "le lanceur n'a pas reçu TERM")
        with self.assertRaises(ProcessLookupError):
            os.kill(pid_lanceur, 0)   # le lanceur est mort, pas laissé à courir dans un arbre supprimé
        self.assertFalse((lab.job / "lab" / "arbre").exists())
        self.assertFalse((lab.job / "verrou").exists())

    def test_aucune_ligne_vert_pour_la_passe_interrompue(self):
        lab = self.lab
        lab.lecteur([0, 0, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4])   # le train ne passe pas : le plafond arrête l'attente
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "alpha", "python", "1.0", "ok")]}], dormir={1: 8})
        code, sortie, _ = lab.rejouer(PORTABLES_MAC_PLAFOND="5")
        self.assertEqual(code, 0, sortie)
        lignes = lab.lignes_resultats()
        self.assertEqual([(ligne[4], ligne[5]) for ligne in lignes], [("impossible", "attente")])
        self.assertFalse((lab.job / "lab" / "arbre").exists())

    def test_un_train_pendant_la_preparation_arrete_l_etape(self):
        lab = self.lab
        lab.lecteur([0, 0, 4, 0])
        lab.garde([0])
        lab.npm(0, dormir=8)
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "alpha", "python", "1.0", "ok")]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertTrue((lab.faux / "npm.term").exists(), "l'étape npm n'a pas été arrêtée")
        self.assertEqual(lab.appels("npm"), 2)        # l'étape recommence avec la passe
        self.assertEqual(lab.appels("lanceur"), 1)    # le lanceur ne part qu'une fois, après le train
        self.assertEqual([ligne[4] for ligne in lab.lignes_resultats()], ["vert"])
        self.assertEqual(sans_horodatage(sortie).splitlines().count(PENDANT), 1)
        self.assertFalse((lab.job / "lab" / "arbre").exists())

    def test_une_seconde_interruption_donne_impossible_a_l_etape_train(self):
        lab = self.lab
        # attente (0) ; deux relectures dont la seconde dit train (4) ; attente après le train (0) ; deux relectures dont la seconde dit train
        lab.lecteur([0, 0, 4, 0, 0, 4, 0])
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 0}, {"code": 0}], dormir={1: 8, 2: 8})
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 2)
        self.assertTrue((lab.faux / "lanceur.term.1").exists())
        self.assertTrue((lab.faux / "lanceur.term.2").exists())
        lignes = lab.lignes_resultats()
        self.assertEqual([(ligne[4], ligne[5], ligne[6]) for ligne in lignes], [("impossible", "train", "0")])
        self.assertIn(PREFIXE + "passe impossible : train", sortie)
        self.assertEqual(sans_horodatage(sortie).splitlines().count(PENDANT), 1)   # annoncée à la reprise seulement
        self.assertFalse((lab.job / "lab" / "arbre").exists())

    def test_le_lecteur_est_relu_pendant_la_passe_avec_le_meme_environnement(self):
        lab = self.lab
        lab.lecteur([0])
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "alpha", "python", "1.0", "ok")]}], dormir={1: 4})
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertGreaterEqual(lab.appels("lecteur"), 3)   # l'attente, puis au moins deux relectures pendant les quatre secondes du lanceur
        for n in range(1, lab.appels("lecteur") + 1):
            env = lab.env_de("lecteur", n)
            self.assertEqual(env.get("PMZILLA_LAB_DATA"), str(lab.donnees))
            for absente in ("FINISH_LOCK_TOKEN", "PMZILLA_FINISH_LOCK_MAX_AGE", "RUN_ALL_SUITE_TIMEOUT"):
                self.assertNotIn(absente, env)
        self.assertEqual(lab.appels("garde"), 1)   # la garde du matin n'est lue qu'avant la passe

    def test_un_train_pendant_le_relancement_arrete_aussi_le_lanceur(self):
        lab = self.lab
        rouge = [ligne_durees("ESSAI-1", "alpha", "python", "1.0", "échec")]
        # appel 1 : attente ; relectures pendant le premier lancement (court) puis pendant le relancement (long)
        lab.lecteur([0, 0, 0, 4, 0])
        lab.garde([0])
        lab.npm(0)
        lab.lanceur([{"code": 1, "lignes": rouge}, {"code": 1}, {"code": 1, "lignes": rouge}, {"code": 0, "lignes": [ligne_durees("ESSAI-2", "alpha", "python", "1.0", "ok")]}],
                    dormir={2: 8})
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertTrue((lab.faux / "lanceur.term.2").exists(), "le relancement n'a pas été arrêté")
        self.assertEqual(lab.appels("lanceur"), 4)
        self.assertEqual([ligne[4] for ligne in lab.lignes_resultats()], ["rouge non reproduit"])


if __name__ == "__main__":
    unittest.main()
