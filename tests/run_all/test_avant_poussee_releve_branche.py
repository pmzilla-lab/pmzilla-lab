"""
Change suites-lourdes-perimetre (R-20261221-54 (2), cadrage de Winston §5) : le relevé avant poussée écrit aussi la branche et la catégorie de la plage, deux clés de plus dans le format 2 (le format ne change pas :
l'enveloppe de la poussée lit les formats 1 et 2 et ne retient que les clés qu'elle connaît).

    "branche"   : la branche de travail du lancement (variable branche du lanceur)
    "categorie" : "sensible" (le classeur tools/voie_protegee.py rend 1, ou 4 : il ne peut pas classer, le doute est sensible) ou "hors-sensible" (code 0), jamais un autre mot

Même classeur et même plage main...HEAD que l'étape de classement de la poussée. Le test des clés exactes de test_avant_poussee_releve.py (CLES, format 2 sans ces deux clés) devra être étendu par Amelia :
il est laissé tel quel ici (jamais modifié par la testeuse) et passera au rouge avec le code.

    python3 -m unittest discover -s tests/run_all -v
"""
import json
import unittest

from aide_avant_poussee import DepotFaux, suite_tracee

CLES_FORMAT_2 = {"format", "arbre", "base", "debut", "duree_s", "gardes", "produit", "heritees", "masquage", "verdict", "branche", "categorie"}


class BrancheEtCategorieDuReleve(DepotFaux):
    def test_releve_hors_sensible_porte_la_branche_et_la_categorie(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        releve = self.releve()
        self.assertEqual(set(releve), CLES_FORMAT_2)
        self.assertEqual(releve["format"], 2)
        self.assertEqual(releve["branche"], "feat/x")
        self.assertEqual(releve["categorie"], "hors-sensible")

    def test_releve_d_une_plage_sensible(self):
        self.ecrire("tools/voie_protegee_paths.txt", "# liste de la fausse racine\ntools/chemin_sensible.sh\n")
        self.ecrire("tools/chemin_sensible.sh", "echo sensible\n")
        self.valider("un chemin de la voie protégée")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        releve = self.releve()
        self.assertEqual(releve["categorie"], "sensible")
        self.assertEqual(releve["branche"], "feat/x")

    def test_classeur_impossible_le_doute_est_sensible(self):
        (self.racine / "tools" / "voie_protegee.py").unlink()
        self.valider("classeur absent")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.releve()["categorie"], "sensible", "même sens que la porte du masquage : le doute touche")

    def test_releve_rouge_porte_aussi_la_branche_et_la_categorie(self):
        self.ecrire("tests/identifiants_personnels/test_identifiants_personnels.py", suite_tracee("identifiants_personnels", self.journal, ok=False))
        self.valider("une garde rouge")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        releve = self.releve()
        self.assertEqual(releve["verdict"], "rouge")
        self.assertEqual((releve["branche"], releve["categorie"]), ("feat/x", "hors-sensible"))

    def test_une_branche_a_un_autre_nom_est_recopiee_telle_quelle(self):
        self.git("branch", "-m", "golem/autre-nom")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.releve()["branche"], "golem/autre-nom")

    def test_le_releve_reste_un_json_de_format_2_lisible_du_seul_proprietaire(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        fichier = self.dossier_releves / f"{self.arbre()}.json"
        self.assertEqual(json.loads(fichier.read_text(encoding="utf-8"))["format"], 2)
        self.assertEqual(fichier.stat().st_mode & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
