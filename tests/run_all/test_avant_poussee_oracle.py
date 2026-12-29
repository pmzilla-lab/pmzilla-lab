"""
Après la bascule (décision de l'auteur, 16/12 12:16, plan de la journée ; décision du 16/12 09:06, relevé vide accepté) : `oracle_masquage` sort de la porte par défaut des branches
qui ne touchent pas le masquage ; il tourne seulement sur la voie masquage (plage de masquage non vide) et dans la suite de nuit.

    python3 -m unittest discover -s tests/run_all -v

`bash tests/run_all.sh --avant-poussee` :
  - la plage ne touche pas le masquage (`clearance_masquage.py masking-range main...HEAD --json` : aucun chemin) : `oracle_masquage` n'est pas lancé, ni en exécution complète exigée
    (sélecteur, code 3), ni nommé par le sélecteur ; le relevé ne le liste pas parmi ses gardes ;
  - la plage touche le masquage (chemins non vides) : `oracle_masquage` est lancé, avec les deux autres gardes de masquage, et le relevé le liste ;
  - aucune autre garde ne sort de la porte : en exécution complète, toutes les autres gardes de tests/suites_protection.txt tournent encore.
Change test-strategy-code3-touched-first (tâche 0) : le faux sélecteur à code 3 de ce fichier (selecteur((), code=3)) ne nomme aucune garde : le lanceur le lit comme une liste douteuse et garde
l'exécution complète (D3) ; les assertions des gardes et de l'oracle sont inchangées. Les mêmes assertions sous une liste valide sont dans test_avant_poussee_code3.py.
Faux : le sélecteur, tools/ci_local.sh, la doublure de tools/porte_masquage.py (voir aide_avant_poussee.py) et la doublure de tools/clearance_masquage.py écrite ici
(forme réelle : code 0 et {"format": 1, "paths": []} sans chemin ; code 1 et la liste des chemins sinon). Rouge avant le code : le lanceur lance encore `oracle_masquage` en exécution
complète et quand le sélecteur le nomme, plage de masquage vide.
"""
import json
import unittest

from aide_avant_poussee import AUTRES_GARDES, DepotFaux, GARDES, MASQUAGE, TOUJOURS, selecteur

ORACLE = "oracle_masquage"
CHEMIN_MASQUAGE = "mothra/masquage/regle.py"


def doublure_clearance(chemins):
    """La doublure de `python3 -I tools/clearance_masquage.py masking-range <plage> --repo <dépôt> --json` : code 0 sans chemin, 1 avec (forme réelle, format 1)."""
    return ("import json, sys\n"
            f"chemins = {json.dumps(list(chemins))}\n"
            "print(json.dumps({'format': 1, 'paths': chemins}))\n"
            "sys.exit(1 if chemins else 0)\n")


class OracleHorsDeLaPorteParDefaut(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire("tools/clearance_masquage.py", doublure_clearance(()))
        self.valider("la plage ne touche pas le masquage : masking-range vide")

    def gardes_du_releve(self):
        releve = self.releve()
        self.assertIsNotNone(releve, "un relevé est écrit")
        return {g["suite"] for g in releve["gardes"]}

    def test_oracle_masquage_n_est_pas_lance_en_execution_complete_quand_la_plage_ne_touche_pas_le_masquage(self):
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("sélecteur : exécution complète exigée")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn(ORACLE, self.suites_lancees(), resultat.stdout)
        self.assertNotIn(ORACLE, self.gardes_du_releve(), "le relevé dit que la garde n'a pas été lancée")
        self.assertNotIn(ORACLE, resultat.stdout.split("garde(s) des données réelles :", 1)[1].splitlines()[0])

    def test_oracle_masquage_n_est_pas_lance_meme_nomme_par_le_selecteur(self):
        self.ecrire("tools/select_suites.py", selecteur((ORACLE, "secret_scan", "identifiants_personnels", "alpha")))
        self.valider("sélecteur : nomme oracle_masquage")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn(ORACLE, self.suites_lancees(), resultat.stdout)
        self.assertNotIn(ORACLE, self.gardes_du_releve())

    def test_aucune_autre_garde_ne_sort_de_la_porte_en_execution_complete(self):
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("sélecteur : exécution complète exigée")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        attendues = (set(GARDES) - {ORACLE})
        self.assertTrue(attendues <= self.suites_lancees(), f"gardes absentes : {sorted(attendues - self.suites_lancees())}\n{resultat.stdout}")
        self.assertEqual(self.gardes_du_releve(), attendues)
        self.assertTrue(set(TOUJOURS) | {"porte_masquage", "mutation_masking"} | set(AUTRES_GARDES) <= self.gardes_du_releve())

    def test_sans_plage_de_masquage_la_porte_par_defaut_reste_les_deux_gardes_toujours_lancees(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.gardes_du_releve(), set(TOUJOURS))
        self.assertEqual(self.suites_lancees() & set(MASQUAGE), set())


class OracleSurLaVoieMasquage(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire(CHEMIN_MASQUAGE, "x = 1\n")
        self.ecrire("tools/clearance_masquage.py", doublure_clearance((CHEMIN_MASQUAGE,)))
        self.valider("un chemin du masquage : masking-range non vide")

    def test_oracle_masquage_est_lance_avec_les_deux_autres_gardes_de_masquage_et_le_releve_le_dit(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(MASQUAGE) <= self.suites_lancees(), resultat.stdout)
        releve = self.releve()
        self.assertIsNotNone(releve, resultat.stdout)
        self.assertIn(ORACLE, {g["suite"] for g in releve["gardes"]})
        self.assertEqual(releve["verdict"], "vert")

    def test_oracle_masquage_est_lance_en_execution_complete_sur_la_voie_masquage(self):
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("sélecteur : exécution complète exigée")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(GARDES) <= self.suites_lancees(), resultat.stdout)


if __name__ == "__main__":
    unittest.main()
