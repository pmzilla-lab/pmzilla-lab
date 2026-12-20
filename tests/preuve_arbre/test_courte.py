"""
tools/preuve_arbre.py, preuve courte (change reduire-gestes-auteur-preuve-courte, design D1, D2) : `ensemble_court`, `preuve_courte` et la ligne de commande `--courte` (avec ou sans `--arbre`).
Vrais enfants : Git sur un dépôt jetable, le vrai sélecteur ; les doubles de sélecteur et de contrôle de masquage (dossier d'outils jetable) donnent les codes de sortie que les vrais outils
ne rendent pas à volonté. Le dossier de données est jetable (PMZILLA_LAB_DATA).

    bash tests/run_all.sh preuve_arbre
"""
import json
import os
import sys
import unittest
from pathlib import Path

from test_legere import AvecDepot, OUTIL  # noqa: E402

import preuve_arbre  # noqa: E402

GARDES = ["identifiants_personnels", "secret_scan"]
# le faux contrôle de masquage de la preuve courte : le champ `tests` est exigé même sans chemin (DN5, R-20261207-111) ; la porte légère garde MASQUAGE_VIDE, qui ne lit pas `tests`
MASQUAGE_VIDE_COURT = '{"format": 1, "paths": [], "tests": []}'


def sortie(*suites):
    return "".join(f"select_suites : {s} : raison\n" for s in (*suites, *GARDES))


class AvecDepotCourt(AvecDepot):
    def setUp(self):
        super().setUp()
        # la base de la plage porte la liste des suites avec base du conteneur, une suite du Mac et trois suites ordinaires
        self.git("checkout", "-q", "main")
        self.ecrire("tools/dbtest.sh", "SUITES_PAR_DEFAUT=(db alpha_base hooks)\n")
        for suite in ("alpha", "alpha_base", "hooks", "e2e"):
            self.ecrire(f"tests/{suite}/test_a.py", "x = 1\n")
        self.valider("courte")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")

    def outils_doubles(self, plage=None, lecteurs=None, masquage=None):
        arguments = {k: v for k, v in (("plage", plage), ("lecteurs", lecteurs)) if v is not None}
        return super().outils_doubles(masquage=masquage or (MASQUAGE_VIDE_COURT, 0), **arguments)

    def court(self, sommet, **doubles):
        return preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=self.outils_doubles(**doubles))


class EnsembleCourt(AvecDepotCourt):
    def test_l_union_des_suites_du_selecteur_et_des_gardes(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        court, raison = self.court(sommet, plage=(sortie("zeta", "alpha"), 0))
        self.assertIsNone(raison)
        self.assertEqual((court.conteneur, court.mac), (sorted(["alpha", "zeta", *GARDES]), []))

    def test_les_lecteurs_d_openspec_seulement_avec_un_chemin_d_openspec(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        outils = self.outils_doubles(plage=(sortie("zeta"), 0), lecteurs=(sortie("lecteur"), 0))
        court, _ = preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=outils)
        self.assertNotIn("lecteur", court.conteneur)
        self.assertNotIn("--openspec-readers", (outils / "selecteur.args").read_text())
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        court, _ = preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=outils)
        self.assertIn("lecteur", court.conteneur)

    def test_les_suites_du_mac_sont_separees_du_conteneur(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        court, _ = self.court(sommet, plage=(sortie("zeta", "hooks"), 0))
        self.assertEqual(court.mac, ["hooks"])
        self.assertNotIn("hooks", court.conteneur)
        self.assertIn("zeta", court.conteneur)

    def test_une_suite_de_la_phase_base_exige_la_porte_complete(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.court(sommet, plage=(sortie("alpha_base"), 0)), (None, "phase base ou e2e requise"))

    def test_une_suite_de_bout_en_bout_ou_un_chemin_e2e_exige_la_porte_complete(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.court(sommet, plage=(sortie("e2e"), 0)), (None, "phase base ou e2e requise"))
        sommet = self.branche({"tests/e2e/spec.ts": "y\n"})
        self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 0)), (None, "phase base ou e2e requise"))

    def test_la_selection_qui_exige_l_execution_complete(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.court(sommet, plage=("select_suites : exécution complète requise : tools/x.py\n", 3)),
                         (None, "exécution complète requise par la sélection"))

    def test_un_code_ou_une_ligne_illisible_du_selecteur_est_un_calcul_impossible(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 2)), (None, "calcul impossible"))
        self.assertEqual(self.court(sommet, plage=("n'importe quoi\n", 0)), (None, "calcul impossible"))

    def test_la_liste_des_suites_avec_base_absente_est_un_calcul_impossible(self):
        sommet = self.branche({"tools/dbtest.sh": "# plus de liste\n", "tools/x.py": "y\n"})
        self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 0)), (None, "calcul impossible"))

    def test_les_suites_des_tests_du_masquage_s_ajoutent_quand_un_chemin_de_masquage_est_touche(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        masquage = (json.dumps({"format": 1, "paths": ["db/m.sql"], "tests": ["tests/alpha/test_a.py", "tests/backlog/test_a.py"]}), 0)
        court, raison = self.court(sommet, plage=(sortie("zeta"), 0), masquage=masquage)
        self.assertIsNone(raison)
        self.assertEqual(court.conteneur, sorted(["alpha", "backlog", "zeta", *GARDES]))

    def test_un_test_de_masquage_de_la_phase_base_exige_la_porte_complete(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        masquage = (json.dumps({"format": 1, "paths": ["db/m.sql"], "tests": ["tests/alpha_base/test_a.py"]}), 0)
        self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 0), masquage=masquage), (None, "phase base ou e2e requise"))

    def test_un_fichier_de_masquage_dont_la_suite_ne_se_nomme_pas_est_un_calcul_impossible(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        for tests in (["hors/tests/x.py"], ["tests/inconnue/test_a.py"], "pas une liste"):
            with self.subTest(tests=tests):
                masquage = (json.dumps({"format": 1, "paths": ["db/m.sql"], "tests": tests}), 0)
                self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 0), masquage=masquage), (None, "calcul impossible"))

    def test_sans_chemin_de_masquage_la_liste_des_tests_n_est_pas_lue(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        court, raison = self.court(sommet, plage=(sortie("zeta"), 0), masquage=(MASQUAGE_VIDE_COURT, 0))
        self.assertIsNone(raison)
        self.assertNotIn("alpha", court.conteneur)

    def test_ensemble_leger_refuse_toujours_une_suite_du_mac_et_ne_verifie_pas_les_phases(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        outils = self.outils_doubles(plage=(sortie("alpha_base"), 0), lecteurs=(sortie(), 0))
        self.assertEqual(preuve_arbre.ensemble_leger(self.depot, self.base, sommet, outils=outils), (sorted(["alpha_base", *GARDES]), None))
        outils = self.outils_doubles(plage=(sortie("hooks"), 0), lecteurs=(sortie(), 0))
        self.assertEqual(preuve_arbre.ensemble_leger(self.depot, self.base, sommet, outils=outils), (None, "suite du Mac dans la sélection : hooks"))


class LigneDeCommandeCourte(AvecDepotCourt):
    def test_une_branche_de_documentation_donne_courte_sans_mac(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        r = self.cli("--courte", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "courte : backlog identifiants_personnels secret_scan · mac aucune"), r.stderr)

    def test_une_branche_qui_exige_l_execution_complete_donne_complete_requise(self):
        sommet = self.branche({"tools/orphelin.py": "z\n"})
        r = self.cli("--courte", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : exécution complète requise par la sélection"), r.stderr)

    def test_une_suite_de_la_phase_base_donne_complete_requise_avec_sa_raison(self):
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n"})
        r = self.cli("--courte", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : phase base ou e2e requise"), r.stderr)

    def test_une_suite_du_mac_est_nommee_apres_mac(self):
        sommet = self.branche({"tests/hooks/test_a.py": "z = 2\n"})
        r = self.cli("--courte", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "courte : identifiants_personnels secret_scan · mac hooks"), r.stderr)

    def test_usage_et_plage_illisible_donnent_2(self):
        for arguments in (("--courte",), ("--courte", "sans-trois-points"), ("--courte", "a...b", "--bidon", "x")):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.cli(*arguments).returncode, 2)
        self.assertEqual(self.cli("--courte", "nul...nul2", "--repo", str(self.depot)).returncode, 2)

    def test_avec_arbre_la_ligne_d_index_du_sommet_donne_courte(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        arbre = self.arbre_de(sommet)
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)
        self.ligne_index(arbre, "backlog,identifiants_personnels,secret_scan")
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "courte"), r.stderr)

    def test_avec_arbre_une_ligne_qui_ne_couvre_pas_tout_ne_compte_pas(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        arbre = self.arbre_de(sommet)
        self.ligne_index(arbre, "identifiants_personnels,secret_scan")
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)

    def test_avec_arbre_un_arbre_qui_n_est_pas_celui_du_sommet_ne_compte_pas(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        self.ligne_index("0" * 40, "backlog,identifiants_personnels,secret_scan")
        r = self.cli("--courte", self.plage(sommet), "--arbre", "0" * 40, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)

    def test_avec_arbre_les_suites_du_mac_demandent_l_empreinte_ciblee_de_l_arbre(self):
        sommet = self.branche({"tests/hooks/test_a.py": "z = 2\n"})
        arbre = self.arbre_de(sommet)
        self.ligne_index(arbre, "identifiants_personnels,secret_scan")
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)
        (self.depot / ".git" / "pmzilla-run-branch-ok").write_text(f"{arbre}\thooks\n")
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "courte"), r.stderr)
        (self.depot / ".git" / "pmzilla-run-branch-ok").write_text(f"{arbre}\tautre\n")
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)

    def test_avec_arbre_une_phase_base_donne_aucune(self):
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n"})
        arbre = self.arbre_de(sommet)
        self.ligne_index(arbre, "alpha_base,identifiants_personnels,secret_scan")
        r = self.cli("--courte", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)


if __name__ == "__main__":
    unittest.main()
