"""
Change train-proof-time-tooling-family, design D2 et « Exit codes, messages and labels » : la fonction de liste `python3 -I tools/famille_outillage.py --lectures <suite> [--json] [--repo <dossier>] [--tip <commit>]`.
Scénario de la spec : « JSON output ». Codes : 0 un ensemble, 1 `lectures non déterminées`, 2 usage (rien sur la sortie standard, une ligne `famille_outillage : usage : …` sur la sortie d'erreur).
Vrai enfant : le script, sur un dépôt Git jetable (la sortie est celle de la même fonction de service que l'ensemble court : elle ne fait que l'imprimer).

    bash tests/run_all.sh famille_outillage
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_arbre import AIDE_FORME_REELLE, RAISON, AvecArbre  # noqa: E402


class AvecFamille(AvecArbre):
    def setUp(self):
        super().setUp()
        for nom in ("copie_a.py", "sous/copie_b.sh", "copie_c.py"):
            self.ecrire(f"tools/{nom}", "x = 1\n")
        self.ecrire("tests/famille_a/aide_a.py", AIDE_FORME_REELLE)
        self.ecrire("tests/famille_a/test_a.py", "from aide_a import Depot\n")
        self.ecrire("tests/famille_b/test_a.py", "def casse(:\n")
        self.sommet = self.valider()
        self.attendus = ["tools/copie_a.py", "tools/copie_c.py", "tools/sous/copie_b.sh"]

    def usage(self, r):
        self.assertEqual((r.returncode, r.stdout), (2, ""), r.stderr)
        lignes = r.stderr.strip().splitlines()
        self.assertEqual(len(lignes), 1, r.stderr)
        self.assertTrue(lignes[0].startswith("famille_outillage : usage : "), lignes[0])


class Sorties(AvecFamille):
    def test_texte_un_ensemble_donne_le_compte_puis_un_chemin_par_ligne_code_0(self):
        r = self.cli("--lectures", "famille_a")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["lectures : famille_a : 3 fichiers", *self.attendus])

    def test_scenario_json_un_objet_avec_la_suite_les_chemins_et_une_raison_vide_code_0(self):
        # scénario « JSON output »
        r = self.cli("--lectures", "famille_a", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"suite": "famille_a", "lectures": self.attendus, "raison": ""})

    def test_non_determine_texte_et_json_code_1(self):
        r = self.cli("--lectures", "famille_b")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(RAISON, r.stdout)
        r = self.cli("--lectures", "famille_b", "--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        objet = json.loads(r.stdout)
        self.assertEqual((objet["suite"], objet["raison"]), ("famille_b", RAISON))
        self.assertFalse(objet["lectures"])

    def test_le_depot_est_le_dossier_courant_et_le_sommet_head_par_defaut(self):
        r = self.cli("--lectures", "famille_a", "--json", cwd=self.depot)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["lectures"], self.attendus)

    def test_repo_et_tip_designent_un_autre_dossier_et_un_autre_sommet(self):
        self.ecrire("tests/famille_a/aide_a.py", AIDE_FORME_REELLE.replace('COPIES = COPIES + ("copie_c.py",)', ""))
        self.valider("moins")
        r = self.cli("--lectures", "famille_a", "--json", "--repo", str(self.depot), "--tip", self.sommet, cwd=self.dossier)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["lectures"], self.attendus)
        r = self.cli("--lectures", "famille_a", "--json", "--repo", str(self.depot), cwd=self.dossier)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["lectures"], ["tools/copie_a.py", "tools/sous/copie_b.sh"])


class Usage(AvecFamille):
    def test_option_inconnue(self):
        self.usage(self.cli("--lectures", "famille_a", "--bidon"))

    def test_valeur_manquante(self):
        for arguments in (("--lectures",), ("--lectures", "famille_a", "--repo"), ("--lectures", "famille_a", "--tip")):
            with self.subTest(arguments=arguments):
                self.usage(self.cli(*arguments))

    def test_sans_la_demande_de_lectures(self):
        self.usage(self.cli())
        self.usage(self.cli("--json"))

    def test_un_nom_de_suite_hors_de_la_regle_des_noms(self):
        for nom in ("../tests", "-x", "a b", "a/b", "", "a;b"):
            with self.subTest(nom=nom):
                self.usage(self.cli("--lectures", nom))

    def test_une_suite_sans_dossier_au_sommet(self):
        self.usage(self.cli("--lectures", "suite_inconnue"))


if __name__ == "__main__":
    unittest.main()
