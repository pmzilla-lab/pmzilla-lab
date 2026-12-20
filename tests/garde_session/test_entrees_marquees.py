"""
Les entrées de la garde partagée, listées avec leur marque (change test-strategy-old-removal, design D6, D4c ; spec « Real-data deny rules and guard entries are marked kept »,
« Deny rules and the shared guard are listed by a function ») : scripts réservés, enveloppes figées, étiquettes launchctl, fichiers locaux protégés, dossiers, fichiers et crochets
protégés. Rouge avant le code : la fonction n'existe pas.

INTERFACE SUPPOSÉE (à confirmer par Ulysse avant le code) : garde_session.entrees_marquees() rend une liste de dictionnaires
    {"liste": "SCRIPTS_RESERVES", "entree": "db_backup.sh", "marques": ["donnees-reelles"]}
dans l'ordre des listes, sans effet de bord.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import garde_session  # noqa: E402

DONNEES, GARDES = "donnees-reelles", "gardes"


def marques(liste, entree):
    return {m for e in garde_session.entrees_marquees() if e["liste"] == liste and e["entree"] == entree for m in e["marques"]}


class EntreesMarquees(unittest.TestCase):
    def test_la_fonction_existe_et_rend_des_entrees_completes(self):
        self.assertTrue(hasattr(garde_session, "entrees_marquees"), "garde_session.entrees_marquees() à écrire (tâche 3.4)")
        entrees = garde_session.entrees_marquees()
        self.assertTrue(entrees)
        for e in entrees:
            self.assertEqual(set(e), {"liste", "entree", "marques"}, e)

    def test_scripts_reserves_de_donnees_reelles(self):
        for script in ("db_backup.sh", "doctor.sh", "finish_branch.sh", "finish_worktree.sh"):
            self.assertIn(DONNEES, marques("SCRIPTS_RESERVES", script), script)

    def test_le_script_de_fin_du_train_ne_protege_aucune_donnee_reelle(self):
        self.assertNotIn(DONNEES, marques("SCRIPTS_RESERVES", "finish_train.sh"))

    def test_etiquettes_launchctl_et_fichiers_locaux_sont_de_donnees_reelles(self):
        for e in (x for x in garde_session.entrees_marquees() if x["liste"] in ("ETIQUETTES_LAUNCHCTL", "FICHIERS_LOCAUX_PROTEGES")):
            self.assertIn(DONNEES, e["marques"], e)

    def test_dossiers_fichiers_et_crochets_proteges_sont_des_gardes(self):
        for liste in ("DOSSIERS_PROTEGES", "FICHIERS_PROTEGES", "CROCHETS"):
            entrees = [x for x in garde_session.entrees_marquees() if x["liste"] == liste]
            self.assertTrue(entrees, liste)
            for e in entrees:
                self.assertIn(GARDES, e["marques"], e)
                self.assertNotIn(DONNEES, e["marques"], e)

    def test_les_enveloppes_figees_sont_listees_sans_marque_de_donnees_reelles(self):
        enveloppes = [x for x in garde_session.entrees_marquees() if x["liste"] == "ENVELOPPES_FIGEES"]
        self.assertTrue(enveloppes)
        for e in enveloppes:
            self.assertNotIn(DONNEES, e["marques"], e)

    def test_la_liste_ne_change_aucune_constante(self):
        avant = (set(garde_session.SCRIPTS_RESERVES), tuple(garde_session.ENVELOPPES_FIGEES), tuple(garde_session.CROCHETS))
        garde_session.entrees_marquees()
        self.assertEqual((set(garde_session.SCRIPTS_RESERVES), tuple(garde_session.ENVELOPPES_FIGEES), tuple(garde_session.CROCHETS)), avant)


if __name__ == "__main__":
    unittest.main()
