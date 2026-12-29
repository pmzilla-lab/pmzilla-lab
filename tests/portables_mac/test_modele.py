"""Tâche 2.1 : le modèle launchd tools/com.pmzilla.portables-mac.plist (design D9), lu et rendu en mémoire ; aucun launchctl, aucun lancement."""
import plistlib
import re
import sys
import unittest
import xml.dom.minidom
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import ETIQUETTE, MODELE, RACINE  # noqa: E402

sys.path.insert(0, str(RACINE / "tools"))

# le PATH du job (retiré avec le passage automatique, qui le calculait : les deux constantes sont reprises ici, change test-strategy-old-removal)
FNM_DEFAULT_RELATIVE = ".local/share/fnm/aliases/default/bin"
JOB_PATH_SYSTEME = ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin")

HOME = "/home/essai"
LAB = "/home/essai/PMZilla-Lab"
EXCLUS = ("claudecode", "finish_lock", "pmzilla_finish_lock_max_age", "dbtest", "db_", "pgpassword", "password", "secret", "token", "keychain",
          "trousseau", "portables_mac_", "xpc_service_name", "jeton")


def toutes_les_chaines(valeur):
    if isinstance(valeur, dict):
        for cle, sous in valeur.items():
            yield cle
            yield from toutes_les_chaines(sous)
    elif isinstance(valeur, (list, tuple)):
        for sous in valeur:
            yield from toutes_les_chaines(sous)
    elif isinstance(valeur, str):
        yield valeur


class Modele(unittest.TestCase):
    def setUp(self):
        self.texte = MODELE.read_text(encoding="utf-8")
        self.donnees = plistlib.loads(self.texte.replace("__HOME__", HOME).replace("__LAB__", LAB).encode("utf-8"))

    def test_xml_bien_forme_avec_son_en_tete(self):
        xml.dom.minidom.parseString(self.texte.encode("utf-8"))
        self.assertTrue(self.texte.startswith('<?xml version="1.0" encoding="UTF-8"?>'))

    def test_les_deux_jetons_et_aucun_chemin_du_compte_en_clair(self):
        self.assertIn("__HOME__", self.texte)
        self.assertIn("__LAB__", self.texte)
        sans_commentaires = re.sub(r"<!--.*?-->", "", self.texte, flags=re.S)
        self.assertIsNone(re.search(r"/(?:Users|home)/", sans_commentaires), "un chemin du compte est écrit en clair")
        self.assertNotIn("~", sans_commentaires)

    def test_etiquette_et_commande(self):
        self.assertEqual(self.donnees["Label"], ETIQUETTE)
        self.assertEqual(self.donnees["ProgramArguments"], ["/bin/bash", f"{LAB}/portables_mac.sh"])

    def test_two_daily_slots_at_1_00_and_18_00(self):   # R-20261212-62 : 01:00 reste ; 18:00 ajoute (decision de l'auteur du 22/12)
        self.assertEqual(self.donnees["StartCalendarInterval"], [{"Hour": 1, "Minute": 0}, {"Hour": 18, "Minute": 0}])   # sans Weekday : chaque jour

    def test_ni_lancement_a_la_charge_ni_relance_ni_intervalle(self):
        for cle in ("RunAtLoad", "KeepAlive", "StartInterval", "StartOnMount", "WatchPaths", "QueueDirectories"):
            self.assertNotIn(cle, self.donnees)

    def test_path_seul_dans_l_environnement_avec_node_de_fnm_uv_et_npm(self):
        env = self.donnees["EnvironmentVariables"]
        self.assertEqual(set(env), {"PATH"})
        dossiers = env["PATH"].split(":")
        # le dossier fnm par défaut du compte (le Node de mothra/.node-version, donc npm), puis les dossiers du système où vivent uv et git :
        # le dossier fnm par défaut du compte, puis les dossiers du système
        self.assertEqual(dossiers, [f"{HOME}/{FNM_DEFAULT_RELATIVE}", *JOB_PATH_SYSTEME])
        self.assertTrue({"/opt/homebrew/bin", "/usr/local/bin"} & set(dossiers), "aucun dossier d'uv")

    def test_aucune_cle_ni_valeur_exclue_variables_de_test_comprises(self):
        for chaine in toutes_les_chaines(self.donnees):
            for exclu in EXCLUS:
                self.assertNotIn(exclu, chaine.lower(), f"{chaine!r} nomme {exclu}")

    def test_la_sortie_va_au_journal_du_compte_nomme_d_apres_la_tache(self):
        journal = f"{HOME}/Library/Logs/pmzilla-portables-mac.log"
        self.assertEqual(self.donnees["StandardOutPath"], journal)
        self.assertEqual(self.donnees["StandardErrorPath"], journal)

    def test_pas_d_autre_cle_que_celles_du_design(self):
        self.assertEqual(set(self.donnees), {"Label", "ProgramArguments", "StartCalendarInterval", "EnvironmentVariables", "StandardOutPath",
                                             "StandardErrorPath"})


if __name__ == "__main__":
    unittest.main()
