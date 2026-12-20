"""
Change train-proof-time-base-e2e-phases (C4 du temps de preuve), niveau U : `ensemble_suite`, `index_proven_suite`, la ligne de commande `--suite` de tools/preuve_arbre.py
(design D1, D2, D3, D5, D8 ; interfaces I5 et I7). Scénarios de la spec `tooling-test-runner` et `tooling-git-hooks` : « Bug in database code », « Mothra feature », « Nothing to add »,
« New migration », « Masking view with a base suite », « Lock file of Mothra », « Image of the container », « Night mark present », « Unreadable end-to-end list », « Change of the coverage floors ».

Écrits AVANT le code, rouges pour la bonne raison : `ensemble_suite`, `EnsembleSuite`, `index_proven_suite` et `--suite` n'existent pas. Vrais enfants : Git sur un dépôt jetable, le vrai sélecteur
(lignes de commande) ou ses doubles (appels de fonction) ; dossier de données jetable (PMZILLA_LAB_DATA), jamais le vrai ci/preuves-index.

Dépendance de branche : la raison de suspension (D1) et `reportees` sont ceux de C1 (train-proof-time-tooling-family, interfaces I2 et I4). Tant que C1 n'est pas dans la branche, ces deux seuls
cas sont rouges pour la raison de C1 ; ils passent après le rebase sur C1.

Remplace : rien (fichier neuf, aucune assertion existante touchée). Retrait : avec la porte suite.

    bash tests/run_all.sh preuve_arbre
"""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from test_courte import AvecDepotCourt, GARDES, sortie  # noqa: E402
from test_courte import MASQUAGE_VIDE_COURT  # noqa: E402

import preuve_arbre  # noqa: E402

LISTE_E2E = "mothra/front/\ncontrats/\n"
DBTEST = "SUITES_PAR_DEFAUT=(db alpha_base hooks mothra)\n"
MASQUAGE_BASE = (json.dumps({"format": 1, "paths": ["db/m.sql"], "tests": ["tests/alpha/test_a.py"]}), 0)
# la liste réelle couvre toute migration (R-20261123-20, Q1 (a)) : le double de masking-range la rend comme elle le ferait
MASQUAGE_MIGRATION = (json.dumps({"format": 1, "paths": ["db/migrations/0099_x.sql"], "tests": []}), 0)


class AvecSuite(AvecDepotCourt):
    """La base de la plage porte la liste des suites avec base (db, alpha_base, hooks du Mac, mothra), la liste des chemins de bout en bout et la liste des chemins de masquage."""

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        self.ecrire("tools/dbtest.sh", DBTEST)
        self.ecrire("tools/finish_e2e_paths.txt", "# liste\n" + LISTE_E2E)
        self.ecrire("tests/mothra/test_a.py", "x = 1\n")
        self.valider("liste e2e et base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")
        self.donnees_env = mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.donnees), "PMZILLA_LAB_WORKSPACE": str(self.lab / "workspace")})
        self.donnees_env.start()
        self.addCleanup(self.donnees_env.stop)

    def suite(self, sommet, **doubles):
        return preuve_arbre.ensemble_suite(self.depot, self.base, sommet, outils=self.outils_doubles(**doubles))


class EnsembleSuite(AvecSuite):
    def test_la_forme_de_l_ensemble_porte_les_cinq_champs(self):
        self.assertEqual(preuve_arbre.EnsembleSuite._fields, ("conteneur", "mac", "reportees", "base", "e2e"))

    def test_scenario_bug_du_code_de_la_base_deux_suites_en_phase_base_hors_du_conteneur_sans_e2e(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        ens, raison = self.suite(sommet, plage=(sortie("zeta", "db", "alpha_base"), 0))
        self.assertIsNone(raison)
        self.assertEqual(ens.base, ("alpha_base", "db"))
        self.assertEqual(ens.conteneur, sorted(["zeta", *GARDES]))
        self.assertFalse(ens.e2e)

    def test_une_suite_de_la_phase_base_n_est_jamais_dans_le_conteneur(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        ens, _ = self.suite(sommet, plage=(sortie("alpha_base", "zeta"), 0))
        self.assertNotIn("alpha_base", ens.conteneur)
        self.assertIn("alpha_base", ens.base)

    def test_les_suites_du_mac_restent_a_part_et_la_base_triee(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        ens, _ = self.suite(sommet, plage=(sortie("hooks", "db", "alpha_base"), 0))
        self.assertEqual(ens.mac, ["hooks"])
        self.assertEqual(ens.base, ("alpha_base", "db"))
        self.assertNotIn("hooks", ens.base)

    def test_scenario_fonctionnalite_mothra_un_chemin_de_la_liste_e2e_allume_la_phase_et_ne_nomme_que_la_base_choisie(self):
        sommet = self.branche({"mothra/front/a.ts": "y\n"})
        ens, raison = self.suite(sommet, plage=(sortie("alpha_base"), 0))
        self.assertIsNone(raison)
        self.assertEqual((ens.base, ens.e2e), (("alpha_base",), True))

    def test_un_chemin_de_la_liste_e2e_sans_suite_de_base_donne_une_base_vide(self):
        sommet = self.branche({"mothra/front/a.ts": "y\n"})
        ens, raison = self.suite(sommet, plage=(sortie("zeta"), 0))
        self.assertIsNone(raison)
        self.assertEqual((ens.base, ens.e2e), ((), True))

    def test_le_dossier_des_tests_de_bout_en_bout_allume_la_phase(self):
        sommet = self.branche({"tests/e2e/spec.ts": "y\n"})
        ens, raison = self.suite(sommet, plage=(sortie("zeta"), 0))
        self.assertIsNone(raison)
        self.assertTrue(ens.e2e)

    def test_une_suite_de_bout_en_bout_selectionnee_allume_la_phase(self):
        for nom in ("e2e", "e2e_steps"):
            with self.subTest(suite=nom):
                sommet = self.branche({f"tools/{nom}.py": "y\n"})
                ens, raison = self.suite(sommet, plage=(sortie(nom), 0))
                self.assertIsNone(raison)
                self.assertTrue(ens.e2e)

    def test_la_liste_e2e_est_lue_comme_le_controle_16_union_de_la_base_et_du_sommet(self):
        # un chemin ajouté à la liste PAR la branche compte : la liste du sommet est lue
        sommet = self.branche({"tools/finish_e2e_paths.txt": "# liste\n" + LISTE_E2E + "nouveau/\n", "nouveau/a.ts": "y\n"})
        ens, raison = self.suite(sommet, plage=(sortie("zeta"), 0))
        self.assertIsNone(raison)
        self.assertTrue(ens.e2e)

    def test_scenario_rien_a_ajouter_donne_complete_requise_aucune_phase(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("zeta"), 0)), (None, "aucune phase base ni e2e requise"))

    def test_scenario_plancher_de_couverture_la_suite_mothra_est_dans_la_base(self):
        sommet = self.branche({"mothra/outils/planchers-couverture.json": "{}\n"})
        ens, raison = self.suite(sommet, plage=(sortie("mothra"), 0))
        self.assertIsNone(raison)
        self.assertEqual(ens.base, ("mothra",))
        self.assertNotIn("mothra", ens.conteneur)

    def test_une_suite_de_masquage_de_la_phase_base_va_dans_la_base_seulement_hors_chemin_de_masquage(self):
        # sans chemin de masquage listé, le champ tests n'est pas lu (existant) ; ici la phase base ne vient que de la sélection
        sommet = self.branche({"tools/x.py": "y\n"})
        ens, _ = self.suite(sommet, plage=(sortie("db"), 0), masquage=(MASQUAGE_VIDE_COURT, 0))
        self.assertEqual(ens.base, ("db",))


class PhaseBaseEntiere(AvecSuite):
    def test_scenario_nouvelle_migration_donne_complete_requise_chemin_de_masquage(self):
        # spec corrigée le 2026-12-07 (D2) : la liste de masquage couvre toute migration ; jamais un ensemble de suites
        sommet = self.branche({"db/migrations/0099_x.sql": "SELECT 1;\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("zeta"), 0), masquage=MASQUAGE_MIGRATION), (None, "chemin de masquage"))

    # décision d'Ulysse du 2026-12-07 (P10 d'Argus) : règle explicite, « image ou source de la base », vérifiée après le masquage et avant le sélecteur, quel que soit le code du sélecteur
    def test_scenario_le_compose_de_l_image_de_la_base_donne_complete_requise_image_ou_source_de_la_base(self):
        sommet = self.branche({"docker-compose.yml": "services: {}\n"})
        self.assertEqual(self.suite(sommet, plage=("select_suites : exécution complète requise : docker-compose.yml\n", 3)), (None, "image ou source de la base"))

    def test_la_source_de_la_liste_donne_aussi_complete_requise_image_ou_source_de_la_base(self):
        for chemin, texte in (("docker-compose.yml", "services: {}\n"), ("tools/dbtest.sh", DBTEST + "# autre\n")):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: texte})
                self.assertEqual(self.suite(sommet, plage=(f"select_suites : exécution complète requise : {chemin}\n", 3)), (None, "image ou source de la base"))

    def test_la_regle_image_ou_source_de_la_base_gagne_sur_les_suites_nommees_par_le_selecteur(self):
        for chemin, texte in (("docker-compose.yml", "services: {a: 1}\n"), ("tools/dbtest.sh", DBTEST + "# autre\n")):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: texte})
                self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "image ou source de la base"))

    def test_le_chemin_de_masquage_passe_avant_la_regle_image_ou_source_de_la_base(self):
        sommet = self.branche({"docker-compose.yml": "services: {}\n", "db/migrations/0099_x.sql": "SELECT 1;\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("zeta"), 0), masquage=MASQUAGE_MIGRATION), (None, "chemin de masquage"))

    def test_un_selecteur_qui_nomme_une_suite_de_la_phase_base_donne_base_et_pas_de_complete(self):
        # garde-fou : sans chemin hors sélecteur, la suite nommée reste en phase base, pas de porte complète
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n"})
        ens, raison = self.suite(sommet, plage=(sortie("alpha_base"), 0))
        self.assertIsNone(raison)
        self.assertEqual((ens.base, ens.e2e), (("alpha_base",), False))


class CasGardes(AvecSuite):
    def test_scenario_vue_de_masquage_avec_une_suite_de_base(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0), masquage=MASQUAGE_BASE), (None, "chemin de masquage"))

    def test_un_chemin_de_masquage_garde_la_complete_meme_avec_un_besoin_e2e(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n", "mothra/front/a.ts": "y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("zeta"), 0), masquage=MASQUAGE_BASE), (None, "chemin de masquage"))

    def test_scenario_le_verrou_de_mothra_donne_dependances(self):
        sommet = self.branche({"mothra/package-lock.json": "{}\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "dépendances"))

    def test_scenario_l_image_du_conteneur_donne_dependances_et_non_un_ensemble(self):
        sommet = self.branche({"ci/Dockerfile": "FROM x\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "dépendances"))

    def test_chaque_chemin_de_dependance_donne_dependances(self):
        chemins = ("tools/outil.py.lock", "uv.lock", "pyproject.toml", "mothra/.node-version", "mothra/package.json", "mothra/server/package.json", "mothra/front/package.json")
        for chemin in chemins:
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: "x\n"})
                self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "dépendances"))

    def test_un_bloc_script_de_pep_723_donne_dependances(self):
        sommet = self.branche({"tools/outil_pep.py": "# /// script\n# dependencies = [\"x\"]\n# ///\nprint(1)\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "dépendances"))

    def test_une_migration_avec_l_image_change_reste_complete(self):
        # sans liste de masquage dans le double : seule l'image garde la complète ; le cas migration seule est dans PhaseBaseEntiere
        sommet = self.branche({"db/migrations/0101_z.sql": "SELECT 3;\n", "ci/Dockerfile": "FROM y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("zeta"), 0)), (None, "dépendances"))

    def test_la_selection_qui_exige_l_execution_complete_garde_la_complete(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.suite(sommet, plage=("select_suites : exécution complète requise : tools/x.py\n", 3)),
                         (None, "exécution complète requise par la sélection"))

    def test_un_selecteur_illisible_ou_en_panne_est_un_calcul_impossible(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 2)), (None, "calcul impossible"))
        self.assertEqual(self.suite(sommet, plage=("n'importe quoi\n", 0)), (None, "calcul impossible"))

    def test_scenario_la_liste_e2e_illisible_donne_calcul_impossible(self):
        self.git("checkout", "-q", "main")
        self.git("rm", "-q", "tools/finish_e2e_paths.txt")
        self.valider("sans liste e2e")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "calcul impossible"))

    def test_la_liste_des_suites_avec_base_illisible_est_un_calcul_impossible(self):
        # la liste se rend illisible dans la base de la plage, pas dans la plage : tools/dbtest.sh hors de la plage ne donne pas la règle « image ou source de la base » (P10)
        self.git("checkout", "-q", "main")
        self.ecrire("tools/dbtest.sh", "# plus de liste\n")
        self.valider("sans liste des suites avec base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("zeta"), 0)), (None, "calcul impossible"))

    def test_jamais_d_exception_sur_un_depot_ou_une_plage_inconnus(self):
        self.assertEqual(preuve_arbre.ensemble_suite(str(self.base_dossier / "absent"), "nul", "nul2"), (None, "calcul impossible"))
        self.assertEqual(preuve_arbre.ensemble_suite(self.depot, "--bidon", "x"), (None, "calcul impossible"))

    def test_scenario_la_marque_de_nuit_ou_de_session_donne_la_raison_de_suspension(self):
        # dépend de C1 (interface I4 : raison_suspension) : la marque de la session est lue d'abord
        self.marque.parent.mkdir(parents=True, exist_ok=True)
        self.marque.write_text("", encoding="utf-8")
        sommet = self.branche({"mothra/front/a.ts": "y\n"})
        self.assertEqual(self.suite(sommet, plage=(sortie("alpha_base"), 0)), (None, "porte légère suspendue"))

    def test_les_lecteurs_de_la_suspension_sont_transmis_par_mots_cles(self):
        sommet = self.branche({"mothra/front/a.ts": "y\n"})
        marque = self.base_dossier / "marque-explicite"
        marque.write_text("", encoding="utf-8")
        ens, raison = preuve_arbre.ensemble_suite(self.depot, self.base, sommet, outils=self.outils_doubles(plage=(sortie("alpha_base"), 0)), suspension=marque)
        self.assertEqual((ens, raison), (None, "porte légère suspendue"))


class IndexProvenSuite(AvecSuite):
    def ens(self, conteneur=("zeta",), mac=(), base=(), e2e=False):
        return preuve_arbre.EnsembleSuite(list(conteneur), list(mac), {}, base, e2e)

    def ligne(self, arbre, suites, base=None, e2e=None):
        champs = [arbre, "cle", suites] + ([f"base:{base}"] if base is not None else []) + ([f"e2e:{e2e}"] if e2e is not None else [])
        with self.index.open("a") as f:
            f.write("\t".join(champs) + "\n")

    def prouvee(self, arbre, ens):
        return preuve_arbre.index_proven_suite(arbre, ens, self.index)

    def test_une_ligne_a_cinq_champs_qui_couvre_tout(self):
        self.ligne("a" * 40, "zeta,alpha", "alpha_base,db", "oui")
        self.assertTrue(self.prouvee("a" * 40, self.ens(base=("alpha_base", "db"), e2e=True)))

    def test_une_suite_de_base_absente_de_la_ligne_ne_couvre_pas(self):
        self.ligne("a" * 40, "zeta", "alpha_base", "oui")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base=("alpha_base", "db"), e2e=True)))

    def test_base_toutes_couvre_toute_base_et_aucune_ne_couvre_que_le_vide(self):
        self.ligne("a" * 40, "zeta", "toutes", "oui")
        self.assertTrue(self.prouvee("a" * 40, self.ens(base=("alpha_base",), e2e=True)))
        self.assertTrue(self.prouvee("a" * 40, self.ens(base="toutes", e2e=True)))
        self.ligne("b" * 40, "zeta", "aucune", "oui")
        self.assertTrue(self.prouvee("b" * 40, self.ens(base=(), e2e=True)))
        self.assertFalse(self.prouvee("b" * 40, self.ens(base=("alpha_base",), e2e=True)))

    def test_une_liste_nommee_ne_couvre_pas_toutes(self):
        self.ligne("a" * 40, "zeta", "alpha_base,db", "oui")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base="toutes", e2e=True)))

    def test_scenario_e2e_non_ne_couvre_pas_un_ensemble_qui_demande_le_e2e(self):
        self.ligne("a" * 40, "zeta", "alpha_base", "non")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base=("alpha_base",), e2e=True)))
        self.assertTrue(self.prouvee("a" * 40, self.ens(base=("alpha_base",), e2e=False)))

    def test_une_ligne_a_trois_champs_ne_couvre_qu_un_ensemble_sans_base_ni_e2e(self):
        self.ligne("a" * 40, "zeta")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base=("alpha_base",))))
        self.assertFalse(self.prouvee("a" * 40, self.ens(e2e=True)))

    def test_une_ligne_complet_couvre_tout(self):
        self.ligne("a" * 40, "complet")
        self.assertTrue(self.prouvee("a" * 40, self.ens(conteneur=("x", "y"), base="toutes", e2e=True)))

    def test_les_suites_du_conteneur_doivent_etre_couvertes(self):
        self.ligne("a" * 40, "autre", "alpha_base", "oui")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base=("alpha_base",), e2e=True)))

    def test_un_autre_arbre_ne_compte_pas_et_les_lignes_ne_s_additionnent_pas(self):
        self.ligne("b" * 40, "zeta", "alpha_base", "oui")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base=("alpha_base",), e2e=True)))
        self.ligne("a" * 40, "zeta", "alpha_base", "non")
        self.ligne("a" * 40, "zeta", "db", "oui")
        self.assertFalse(self.prouvee("a" * 40, self.ens(base=("alpha_base", "db"), e2e=True)))

    def test_un_fichier_absent_ne_couvre_rien(self):
        self.assertFalse(preuve_arbre.index_proven_suite("a" * 40, self.ens(), self.base_dossier / "absent"))

    def test_index_proven_portable_ignore_les_deux_champs_en_plus(self):
        # interface I7 : `index_proven` ne change pas de sens et lit une ligne à cinq champs comme sa partie portable
        self.ligne("a" * 40, "zeta,alpha", "alpha_base", "oui")
        self.assertTrue(preuve_arbre.index_proven("a" * 40, ["zeta"], self.index))
        self.assertFalse(preuve_arbre.index_proven("a" * 40, ["autre"], self.index))


class LigneDeCommandeSuite(AvecSuite):
    def test_une_suite_de_base_est_imprimee_avec_ses_phases(self):
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n"})
        r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "suite : identifiants_personnels secret_scan · base alpha_base · e2e non · mac aucune"), r.stderr)

    def test_un_besoin_e2e_imprime_e2e_oui_et_la_suite_du_mac_est_nommee(self):
        sommet = self.branche({"tests/e2e/spec.ts": "z\n", "tests/hooks/test_a.py": "z = 2\n"})
        r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(" · e2e oui · mac hooks", r.stdout.strip())

    def test_une_migration_donne_complete_requise_chemin_de_masquage_code_1(self):
        # le dépôt jetable porte une liste de masquage qui couvre db/ (comme la vraie liste couvre db/migrations/) ; masking-range est le vrai
        sommet = self.branche({"db/migrations/0200_a.sql": "SELECT 1;\n", "tests/alpha/test_a.py": "z = 2\n"})
        r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : chemin de masquage"), r.stderr)

    def test_le_compose_donne_complete_requise_image_ou_source_de_la_base_code_1(self):
        # décision d'Ulysse du 2026-12-07 : règle explicite (ici le vrai sélecteur rend 3 : aucun test ne nomme le compose)
        sommet = self.branche({"docker-compose.yml": "services: {}\n", "tests/alpha/test_a.py": "z = 2\n"})
        r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : image ou source de la base"), r.stderr)

    def test_rien_a_ajouter_donne_complete_requise_code_1(self):
        sommet = self.branche({"tests/alpha/test_a.py": "z = 2\n"})
        r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : aucune phase base ni e2e requise"), r.stderr)

    def test_un_cas_garde_donne_complete_requise_avec_sa_raison(self):
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n", "ci/Dockerfile": "FROM x\n"})
        r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : dépendances"), r.stderr)

    def test_avec_arbre_la_ligne_a_cinq_champs_du_sommet_donne_suite(self):
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n"})
        arbre = self.arbre_de(sommet)
        r = self.cli("--suite", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)
        with self.index_donnees().open("a") as f:
            f.write(f"{arbre}\tcle\tidentifiants_personnels,secret_scan\tbase:alpha_base\te2e:non\n")
        r = self.cli("--suite", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "suite"), r.stderr)

    def test_avec_arbre_e2e_non_contre_un_besoin_e2e_donne_aucune(self):
        sommet = self.branche({"tests/e2e/spec.ts": "z\n"})
        arbre = self.arbre_de(sommet)
        with self.index_donnees().open("a") as f:
            f.write(f"{arbre}\tcle\tidentifiants_personnels,secret_scan\tbase:aucune\te2e:non\n")
        r = self.cli("--suite", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)

    def test_avec_arbre_les_suites_du_mac_demandent_l_empreinte_ciblee(self):
        sommet = self.branche({"tests/alpha_base/test_a.py": "z = 2\n", "tests/hooks/test_a.py": "z = 2\n"})
        arbre = self.arbre_de(sommet)
        with self.index_donnees().open("a") as f:
            f.write(f"{arbre}\tcle\tidentifiants_personnels,secret_scan\tbase:alpha_base\te2e:non\n")
        r = self.cli("--suite", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "aucune"), r.stderr)
        (self.depot / ".git" / "pmzilla-run-branch-ok").write_text(f"{arbre}\thooks\n")
        r = self.cli("--suite", self.plage(sommet), "--arbre", arbre, "--repo", str(self.depot))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "suite"), r.stderr)

    def test_usage_et_plage_illisible_donnent_2(self):
        for arguments in (("--suite",), ("--suite", "sans-trois-points"), ("--suite", "a...b", "--bidon", "x"), ("--suite", "a...b", "--arbre", "pas-un-arbre")):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.cli(*arguments).returncode, 2)
        self.assertEqual(self.cli("--suite", "nul...nul2", "--repo", str(self.depot)).returncode, 2)

    def index_donnees(self):
        return self.index



class RevueArgusC4(AvecSuite):
    """Corrections de la revue d'Argus (feat/temps-preuve-c4) : P3 (D3 gardé par Ulysse : le code 3 du sélecteur donne l'exécution complète, même pour un chemin qu'une phase couvre) et
    P4 (les suites e2e et e2e_steps restent couvertes quelque part). Écrits avant le correctif, rouges pour la bonne raison : la tolérance du code 3 et le retrait d'e2e du conteneur existent."""

    def test_p3_le_code_3_du_vrai_selecteur_sur_un_chemin_de_la_liste_e2e_donne_la_complete(self):
        # le vrai sélecteur (outils=None, jamais ses doubles) ne sait rattacher « contrats/orphelin.txt » à aucune suite : code 3, chemin pourtant couvert par la phase e2e ; D3 : exécution complète
        sommet = self.branche({"contrats/orphelin.txt": "y\n"})
        self.assertEqual(preuve_arbre.ensemble_suite(self.depot, self.base, sommet), (None, "exécution complète requise par la sélection"))

    def test_p3_le_code_3_du_vrai_selecteur_sur_un_chemin_de_la_liste_e2e_et_une_suite_de_base_donne_la_complete(self):
        sommet = self.branche({"contrats/orphelin.txt": "y\n", "tests/alpha_base/test_a.py": "z = 2\n"})
        self.assertEqual(preuve_arbre.ensemble_suite(self.depot, self.base, sommet), (None, "exécution complète requise par la sélection"))

    def test_p3_le_code_3_donne_la_complete_pour_tout_chemin_avec_les_doubles(self):
        for chemin in ("contrats/orphelin.txt", "tests/e2e/orphelin.ts", "tools/x.py"):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: "y\n"})
                self.assertEqual(self.suite(sommet, plage=(f"select_suites : exécution complète requise : {chemin}\n", 3)),
                                 (None, "exécution complète requise par la sélection"))

    def test_p4_les_suites_e2e_et_e2e_steps_restent_dans_le_conteneur_et_la_phase_e2e_s_allume(self):
        for nom in ("e2e", "e2e_steps"):
            with self.subTest(suite=nom):
                sommet = self.branche({f"tools/{nom}.py": "y\n"})
                ens, raison = self.suite(sommet, plage=(sortie(nom, "zeta"), 0))
                self.assertIsNone(raison)
                self.assertIn(nom, ens.conteneur)
                self.assertTrue(ens.e2e)

    def test_p4_la_suite_e2e_steps_est_lancee_par_une_voie(self):
        # tests/e2e_steps/ (suite portable : test_role_vues_mothra.py, test_variables_heritees.py) doit tourner dans le conteneur, ou dans une phase nommée ; la phase e2e lance les étapes de
        # tools/e2e_steps.sh, pas ces tests : sans la suite dans le conteneur ni dans la base, une branche qui touche tools/e2e_steps.sh ne les lance nulle part
        sommet = self.branche({"tools/e2e_steps.sh": "y\n"})
        ens, raison = self.suite(sommet, plage=(sortie("e2e_steps"), 0))
        self.assertIsNone(raison)
        voies = list(ens.conteneur) + list(ens.mac) + (list(ens.base) if isinstance(ens.base, tuple) else [])
        self.assertIn("e2e_steps", voies, "tests/e2e_steps/ n'est lancé par aucune voie (ni conteneur, ni Mac, ni phase base)")
        racine = Path(__file__).resolve().parents[2]
        self.assertTrue((racine / "tests" / "e2e_steps").is_dir())



class CheminsDeLImageOuDeLaSourceDeLaBase(AvecSuite):
    """P10 d'Argus (feat/temps-preuve-c4) : dans le vrai dépôt, un test nomme docker-compose.yml et tools/dbtest.sh (tests/db_scripts/test_dbtest.sh) : le VRAI sélecteur les rattache à une suite
    (code 0). Décision d'Ulysse du 2026-12-07 : règle explicite « image ou source de la base » (complète, jamais « toutes » dans un ensemble suite), quel que soit le code du sélecteur.
    Écrits avant le correctif, rouges pour la bonne raison : ensemble_suite rend aujourd'hui base toutes et e2e vrai quand le sélecteur rend 0."""

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        self.ecrire("tests/alpha/test_compose.py", "CHEMINS = ('docker-compose.yml', 'tools/dbtest.sh')\n")
        self.valider("un test nomme le compose et la source de la liste")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")

    def test_le_vrai_selecteur_rattache_bien_ces_deux_chemins_a_une_suite(self):
        # précondition : sans elle, les cas ci-dessous ne prouveraient rien du vrai dépôt
        for chemin, texte in (("docker-compose.yml", "services: {a: 1}\n"), ("tools/dbtest.sh", DBTEST + "# autre\n")):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: texte})
                brut, raison = preuve_arbre._ensemble_brut(self.depot, self.base, sommet)
                self.assertIsNone(raison)
                self.assertIn("alpha", brut[0])

    def test_avec_le_vrai_selecteur_le_compose_et_la_source_de_la_liste_donnent_la_complete(self):
        for chemin, texte in (("docker-compose.yml", "services: {a: 1}\n"), ("tools/dbtest.sh", DBTEST + "# autre\n")):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: texte})
                self.assertEqual(preuve_arbre.ensemble_suite(self.depot, self.base, sommet), (None, "image ou source de la base"))

    def test_avec_un_double_a_code_0_le_compose_et_la_source_de_la_liste_donnent_la_complete(self):
        for chemin, texte in (("docker-compose.yml", "services: {a: 1}\n"), ("tools/dbtest.sh", DBTEST + "# autre\n")):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: texte})
                self.assertEqual(self.suite(sommet, plage=(sortie("alpha", "alpha_base"), 0)), (None, "image ou source de la base"))

    def test_ligne_de_commande_avec_le_vrai_selecteur_complete_requise_code_1(self):
        for chemin, texte in (("docker-compose.yml", "services: {a: 1}\n"), ("tools/dbtest.sh", DBTEST + "# autre\n")):
            with self.subTest(chemin=chemin):
                sommet = self.branche({chemin: texte})
                r = self.cli("--suite", self.plage(sommet), "--repo", str(self.depot))
                self.assertEqual((r.returncode, r.stdout.strip()), (1, "complete requise : image ou source de la base"), r.stderr)
                self.assertNotIn("base toutes", r.stdout)


if __name__ == "__main__":
    unittest.main()
