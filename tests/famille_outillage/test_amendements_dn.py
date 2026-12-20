"""
Change train-proof-time-tooling-family, tâche 2.9 (amendements du 2026-12-07, revue de code DN2 à DN4, réponses Q4 et Q5), design D2, niveau U : `famille_outillage.lectures` sur des faux arbres Git.
DN2 : une dépendance tierce déclarée (PEP 723) est résolue sans chemin ajouté ; non déclarée, ou à bloc illisible : `lectures non déterminées`.
DN3 : un chemin non littéral (lecture, lancement, import dynamique, enveloppe de lecture), une enveloppe passée comme valeur (cas B2), un lancement dont le répertoire courant est la racine avec une chaîne shell (cas B3) :
`lectures non déterminées` ; les formes littérales ajoutent leur chemin.
DN4 : les imports transitifs d'aides d'autres dossiers de tests sont suivis, avec leurs propres copies, lectures et imports.
Tests écrits avant le code de la tâche 2.10 : rouges tant que les règles 4 et 5 de D2 et DN2, DN4 ne sont pas dans tools/famille_outillage.py.

    bash tests/run_all.sh famille_outillage
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_arbre import RAISON, AvecArbre  # noqa: E402

TETE = "import importlib\nimport os\nimport shutil\nimport subprocess\nfrom pathlib import Path\nRACINE = Path(__file__).resolve().parents[2]\nOUTILS = RACINE / 'tools'\n"
FIXTURES = ("tools/copie_a.py", "tools/script_z.sh", "tools/outil_a.py")


class AvecOutils(AvecArbre):
    def setUp(self):
        super().setUp()
        for chemin in FIXTURES:
            self.ecrire(chemin, "x = 1\n")

    def poser_test(self, corps, nom="tests/famille_a/test_a.py"):
        self.ecrire(nom, TETE + corps)
        self.valider()


class DependancesTierces(AvecArbre):
    """DN2 : table distribution / module, déclaration du fichier importeur ou d'un fichier de tools/ de l'ensemble, bloc illisible fermé."""

    def test_scenario_dependance_declaree_par_le_fichier_importeur_se_resout_sans_chemin(self):
        # scénario « A declared third-party dependency » : la table lit pyyaml -> yaml
        self.ecrire("tests/famille_a/test_a.py", '# /// script\n# dependencies = ["pyyaml"]\n# ///\nimport yaml\n')
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_la_table_donne_le_nom_du_module_jamais_devine_depuis_le_nom_de_la_distribution(self):
        # pyyaml fournit yaml : une distribution dont le nom diffère du module et qui n'est pas dans la table ne résout pas l'import
        self.ecrire("tests/famille_a/test_a.py", '# /// script\n# dependencies = ["distribution-bizarre"]\n# ///\nimport modulebizarre\n')
        self.valider()
        self.indetermine("famille_a")

    def test_un_module_egal_au_nom_declare_se_resout(self):
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = ["numpy"]\n# ///\nimport numpy\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/outil_a.py"}), None))

    def test_un_extra_de_la_distribution_ne_change_pas_le_module(self):
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = ["psycopg[binary]>=3.1", "pyyaml==6.0"]\n# ///\nimport psycopg\nimport yaml\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/outil_a.py"}), None))

    def test_scenario_import_tiers_non_declare_donne_lectures_non_determinees(self):
        # scénario « An undeclared third-party import » : une déclaration existe, elle ne nomme pas ce module
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = ["pyyaml"]\n# ///\nimport yaml\nimport requests\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\n")
        self.valider()
        self.indetermine("famille_a")

    def test_une_declaration_d_un_fichier_de_tools_hors_de_l_ensemble_ne_compte_pas(self):
        self.ecrire("tools/autre.py", '# /// script\n# dependencies = ["pyyaml"]\n# ///\nx = 1\n')
        self.ecrire("tests/famille_a/test_a.py", "import yaml\n")
        self.valider()
        self.indetermine("famille_a")

    def test_un_bloc_illisible_comme_litteraux_donne_lectures_non_determinees(self):
        # liste écrite sur plusieurs lignes : que le lecteur ne parse pas (fermé), même quand le module importé figure dans le bloc
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = [\n#   "pyyaml",\n# ]\n# ///\nimport yaml\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\n")
        self.valider()
        self.indetermine("famille_a")

    def test_un_bloc_dont_la_liste_n_est_pas_faite_de_litteraux_donne_lectures_non_determinees(self):
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = [nom_calcule]\n# ///\nimport yaml\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\n")
        self.valider()
        self.indetermine("famille_a")

    def test_le_fichier_qui_declare_reste_dans_l_ensemble_pour_qu_un_changement_de_declaration_garde_la_suite(self):
        self.ecrire("tools/outil_a.py", '# /// script\n# dependencies = ["pyyaml"]\n# ///\nimport yaml\n')
        self.ecrire("tests/famille_a/test_a.py", "import outil_a\nimport yaml\n")
        self.valider()
        lu, raison = self.lectures("famille_a")
        self.assertIsNone(raison)
        self.assertEqual(lu, frozenset({"tools/outil_a.py"}))


class LecturesEtLancementsNonLitteraux(AvecOutils):
    """DN3, règle 5 : lecture ou lancement hors d'une copie."""

    def test_scenario_lecture_par_une_racine_et_une_variable_donne_lectures_non_determinees(self):
        # scénario « A read by a non-literal repository path »
        self.poser_test("\n\ndef lire(nom):\n    return open(OUTILS / nom).read()\n")
        self.indetermine("famille_a")

    def test_une_lecture_litterale_hors_copie_ajoute_son_chemin(self):
        self.poser_test("\nTEXTE = open(OUTILS / 'copie_a.py').read()\nAUTRE = (RACINE / 'tools' / 'script_z.sh').read_text()\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py", "tools/script_z.sh"}), None))

    def test_os_path_join_de_la_racine_et_d_une_variable(self):
        self.poser_test("\n\ndef lire(nom):\n    return open(os.path.join(RACINE, nom)).read()\n")
        self.indetermine("famille_a")

    def test_un_f_string_qui_mentionne_la_racine(self):
        self.poser_test("\n\ndef lire(nom):\n    return Path(f'{RACINE}/tools/{nom}').read_text()\n")
        self.indetermine("famille_a")

    def test_un_resultat_d_appel_joint_a_la_racine(self):
        self.poser_test("\n\ndef lire():\n    return (OUTILS / choisir()).read_bytes()\n\n\ndef choisir():\n    return 'copie_a.py'\n")
        self.indetermine("famille_a")

    def test_chaque_forme_de_lecture_nommee_par_la_spec(self):
        for forme in ("open(OUTILS / nom)", "io.open(OUTILS / nom)", "(OUTILS / nom).open()", "(OUTILS / nom).read_text()", "(OUTILS / nom).read_bytes()"):
            with self.subTest(forme=forme):
                self.setUp()   # un dépôt neuf par forme
                self.poser_test(f"import io\n\n\ndef lire(nom):\n    return {forme}\n")
                self.indetermine("famille_a")

    def test_une_variable_locale_tiree_d_une_racine_porte_le_nom_de_racine(self):
        self.poser_test("\n\ndef lire(nom):\n    chemin = OUTILS / nom\n    return open(chemin).read()\n")
        self.indetermine("famille_a")

    def test_une_variable_locale_tiree_d_une_racine_et_de_litteraux_ajoute_son_chemin(self):
        self.poser_test("\n\ndef lire():\n    chemin = OUTILS / 'copie_a.py'\n    return open(chemin).read()\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))

    def test_un_chemin_sans_nom_de_racine_n_est_pas_une_lecture_du_depot(self):
        self.poser_test("\n\ndef lire(dossier, nom):\n    return open(Path(dossier) / nom).read()\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_un_lancement_d_un_chemin_non_litteral_donne_lectures_non_determinees(self):
        for forme in ("subprocess.run([str(OUTILS / nom)])", "subprocess.check_output(['bash', str(OUTILS / nom)])", "os.system(f'bash {OUTILS}/{nom}')",
                      "os.execv(str(OUTILS / nom), [nom])", "os.spawnl(os.P_WAIT, str(OUTILS / nom), nom)"):
            with self.subTest(forme=forme):
                self.setUp()
                self.poser_test(f"\n\ndef lancer(nom):\n    return {forme}\n")
                self.indetermine("famille_a")

    def test_un_lancement_litteral_ajoute_son_chemin(self):
        self.poser_test("\n\ndef lancer():\n    return subprocess.run(['bash', str(OUTILS / 'script_z.sh')])\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/script_z.sh"}), None))

    def test_un_lancement_sans_nom_de_racine_n_ajoute_rien(self):
        self.poser_test("\n\ndef lancer(d):\n    return subprocess.run(['git', 'status'], cwd=d)\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_une_lecture_non_litterale_d_un_fichier_d_aide_est_jugee_comme_dans_un_fichier_de_test(self):
        self.ecrire("tests/famille_a/aide_a.py", TETE + "\n\ndef lire(nom):\n    return open(OUTILS / nom).read()\n")
        self.ecrire("tests/famille_a/test_a.py", "import aide_a\n")
        self.valider()
        self.indetermine("famille_a")


class ImportsDynamiques(AvecOutils):
    def test_scenario_import_dynamique_dont_le_nom_n_est_pas_litteral(self):
        # scénario « A dynamic import »
        for forme in ("importlib.import_module(nom)", "__import__(nom)", "importlib.util.spec_from_file_location('m', OUTILS / nom)",
                      "importlib.util.spec_from_file_location('m', str(RACINE / 'tools' / nom))"):
            with self.subTest(forme=forme):
                self.setUp()
                self.poser_test(f"import importlib.util\n\n\ndef charger(nom):\n    return {forme}\n")
                self.indetermine("famille_a")

    def test_un_import_dynamique_litteral_est_un_import(self):
        self.ecrire("tools/outil_b.py", "x = 1\n")
        self.ecrire("tools/outil_a.py", "import outil_b\n")
        self.poser_test("\nMODULE = importlib.import_module('outil_a')\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/outil_a.py", "tools/outil_b.py"}), None))

    def test_un_import_dynamique_litteral_par_dunder_import(self):
        self.poser_test("\nMODULE = __import__('outil_a')\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/outil_a.py"}), None))

    def test_un_chargement_par_chemin_litteral_est_un_chemin(self):
        self.poser_test("import importlib.util\n\nSPEC = importlib.util.spec_from_file_location('m', OUTILS / 'outil_a.py')\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/outil_a.py"}), None))


class Enveloppes(AvecOutils):
    """DN3 (enveloppes de lecture sur une racine) et cas B2 (enveloppe passée comme valeur)."""

    CORPS = "\n\ndef lire(chemin):\n    return open(OUTILS / chemin).read()\n"

    def test_une_enveloppe_de_lecture_appelee_avec_un_litteral_ajoute_le_dossier_de_la_racine_et_le_litteral(self):
        self.poser_test(self.CORPS + "\n\nTEXTE = lire('copie_a.py')\nAUTRE = lire('script_z.sh')\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py", "tools/script_z.sh"}), None))

    def test_une_enveloppe_de_lecture_appelee_avec_un_argument_non_litteral(self):
        self.poser_test(self.CORPS + "\n\ndef tout(noms):\n    return [lire(n) for n in noms]\n")
        self.indetermine("famille_a")

    def test_une_enveloppe_de_lecture_dont_un_appel_litteral_et_un_appel_non_litteral_coexistent(self):
        self.poser_test(self.CORPS + "\n\nTEXTE = lire('copie_a.py')\n\n\ndef autre(n):\n    return lire(n)\n")
        self.indetermine("famille_a")

    def test_une_enveloppe_de_lancement_appelee_avec_un_litteral(self):
        self.poser_test("\n\ndef lancer(chemin):\n    return subprocess.run(['bash', str(OUTILS / chemin)])\n\n\nlancer('script_z.sh')\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/script_z.sh"}), None))

    def test_cas_b2_une_enveloppe_passee_comme_valeur_donne_lectures_non_determinees(self):
        for usage in ("RESULTATS = list(map(lire, ['copie_a.py']))", "ALIAS = lire\nTEXTE = ALIAS('copie_a.py')", "TABLE = {'a': lire}\nTEXTE = TABLE['a']('copie_a.py')",
                      "import functools\nPARTIEL = functools.partial(lire, 'copie_a.py')\nTEXTE = PARTIEL()"):
            with self.subTest(usage=usage):
                self.setUp()
                self.poser_test(self.CORPS + "\n\n" + usage + "\n")
                self.indetermine("famille_a")

    def test_cas_b2_une_enveloppe_importee_sous_un_autre_nom(self):
        self.ecrire("tests/famille_a/aide_a.py", TETE + self.CORPS)
        self.ecrire("tests/famille_a/test_a.py", "from aide_a import lire as lecture\n\nTEXTE = lecture('copie_a.py')\n")
        self.valider()
        self.indetermine("famille_a")

    def test_cas_b2_une_enveloppe_de_copie_passee_comme_valeur(self):
        self.poser_test("\n\ndef copier(source, chemin):\n    shutil.copy(source, chemin)\n\n\nAPPLIQUER = list(map(copier, [OUTILS / 'copie_a.py'], ['ici']))\n")
        self.indetermine("famille_a")

    def test_une_enveloppe_de_methode_appelee_par_son_nom_reste_jugee_a_chaque_appel(self):
        # témoin : l'appel direct d'une méthode reste une forme admise (le cas fermé ne vise que la valeur)
        self.poser_test("\n\nclass Depot:\n    def lire(self, chemin):\n        return open(OUTILS / chemin).read()\n\n    def poser(self):\n        return self.lire('copie_a.py')\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))


class LancementDontLeRepertoireCourantEstLaRacine(AvecOutils):
    """DN3, cas B3 : un lancement dont `cwd=` mentionne une racine est jugé sur ses arguments."""

    def lancer(self, arguments, cwd="RACINE"):
        self.poser_test(f"\n\ndef lancer():\n    return subprocess.run({arguments}, cwd={cwd})\n")

    def test_un_argument_litteral_relatif_qui_nomme_un_fichier_du_depot_ajoute_ce_fichier_sous_la_racine(self):
        self.lancer("['bash', 'tools/script_z.sh']")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/script_z.sh"}), None))

    def test_la_racine_d_un_dossier_joint_a_des_litteraux_donne_le_meme_jugement(self):
        self.lancer("['python3', 'copie_a.py']", cwd="OUTILS")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tools/copie_a.py"}), None))

    def test_cas_b3_une_chaine_shell_donne_lectures_non_determinees(self):
        for arguments in ("['bash', '-c', 'tools/script_z.sh && tools/copie_a.py']", "['sh', '-c', 'cat tools/copie_a.py']", "'bash tools/script_z.sh', shell=True"):
            with self.subTest(arguments=arguments):
                self.setUp()
                self.lancer(arguments)
                self.indetermine("famille_a")

    def test_cas_b3_un_argument_non_litteral_donne_lectures_non_determinees(self):
        self.poser_test("\n\ndef lancer(nom):\n    return subprocess.run(['bash', nom], cwd=RACINE)\n")
        self.indetermine("famille_a")

    def test_un_argument_litteral_qui_ne_nomme_aucun_fichier_du_depot_n_ajoute_rien(self):
        self.lancer("['git', 'status', '--short']")
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))

    def test_un_repertoire_courant_sans_nom_de_racine_n_est_pas_juge(self):
        self.poser_test("\n\ndef lancer(d):\n    return subprocess.run(['bash', '-c', 'echo ok'], cwd=d)\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset(), None))


class ImportsTransitifsDAidesDAutresDossiers(AvecOutils):
    """DN4 : une aide d'un autre dossier de tests est dans l'ensemble, avec ses propres copies, lectures et imports."""

    SYS_PATH = "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aide_commune'))\n"

    def suite_sur(self, aide, nom="aide_c"):
        self.ecrire(f"tests/aide_commune/{nom}.py", aide)
        self.ecrire("tests/famille_a/test_a.py", self.SYS_PATH + f"import {nom}\n")
        self.valider()

    def test_scenario_l_aide_d_un_autre_dossier_est_dans_l_ensemble_avec_ses_copies_et_ses_imports(self):
        # scénario « A helper of another test folder »
        self.ecrire("tools/outil_b.py", "x = 1\n")
        self.ecrire("tools/outil_a.py", "import outil_b\n")
        self.suite_sur(TETE + "import outil_a\nCOPIES = ('copie_a.py',)\n\n\ndef poser(d):\n    for nom in COPIES:\n        shutil.copy(OUTILS / nom, d)\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tests/aide_commune/aide_c.py", "tools/copie_a.py", "tools/outil_a.py", "tools/outil_b.py"}), None))

    def test_l_aide_d_un_autre_dossier_ajoute_ses_chemins_litteraux(self):
        self.suite_sur(TETE + "SCRIPT = OUTILS / 'script_z.sh'\n")
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tests/aide_commune/aide_c.py", "tools/script_z.sh"}), None))

    def test_une_aide_qui_importe_une_aide_d_un_troisieme_dossier_est_suivie(self):
        self.ecrire("tests/aide_profonde/aide_p.py", TETE + "COPIES_P = ('copie_a.py',)\n")
        self.suite_sur("import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aide_profonde'))\nimport aide_p\n")
        lu, raison = self.lectures("famille_a")
        self.assertIsNone(raison)
        self.assertEqual(lu, frozenset({"tests/aide_commune/aide_c.py", "tests/aide_profonde/aide_p.py", "tools/copie_a.py"}))

    def test_l_aide_d_un_dossier_de_tests_est_suivie_qu_il_soit_une_suite_de_famille_ou_non(self):
        # l'aide du dossier d'une autre suite (ici une suite de famille, famille_b) et l'aide d'un dossier commun donnent le même jugement
        self.ecrire("tests/famille_b/aide_b.py", TETE + "COPIES_B = ('script_z.sh',)\n")
        self.ecrire("tests/aide_commune/aide_c.py", TETE + "COPIES_C = ('copie_a.py',)\n")
        self.ecrire("tests/famille_a/test_a.py", "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'famille_b'))\n"
                    "sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'aide_commune'))\nimport aide_b\nimport aide_c\n")
        self.valider()
        self.assertEqual(self.lectures("famille_a"), (frozenset({"tests/famille_b/aide_b.py", "tests/aide_commune/aide_c.py", "tools/script_z.sh", "tools/copie_a.py"}), None))

    def test_une_copie_non_litterale_dans_l_aide_d_un_autre_dossier_donne_lectures_non_determinees(self):
        self.suite_sur(TETE + "\n\ndef poser(d, nom):\n    shutil.copy(OUTILS / nom, d)\n")
        self.indetermine("famille_a")

    def test_une_lecture_non_litterale_dans_l_aide_d_un_autre_dossier_donne_lectures_non_determinees(self):
        self.suite_sur(TETE + "\n\ndef lire(nom):\n    return open(OUTILS / nom).read()\n")
        self.indetermine("famille_a")

    def test_un_import_tiers_non_declare_dans_l_aide_d_un_autre_dossier_donne_lectures_non_determinees(self):
        self.suite_sur("import module_tiers_absent\n")
        self.indetermine("famille_a")

    def test_une_aide_qui_ne_se_lit_pas_donne_lectures_non_determinees(self):
        self.suite_sur("def casse(:\n")
        self.indetermine("famille_a")

    def test_une_aide_importee_deux_fois_ou_en_cycle_ne_boucle_pas(self):
        self.ecrire("tests/aide_commune/aide_d.py", "import aide_c\n")
        self.suite_sur("import aide_d\nCOPIES = ('copie_a.py',)\n")
        lu, raison = self.lectures("famille_a")
        self.assertIsNone(raison)
        self.assertEqual(lu, frozenset({"tests/aide_commune/aide_c.py", "tests/aide_commune/aide_d.py", "tools/copie_a.py"}))


class LectureParUneFonctionNonReconnueCommeEnveloppe(AvecOutils):
    """Revue d'Argus, tour 2, P7 : une lecture dont le chemin vient d'un paramètre, sans que la fonction soit une enveloppe reconnue, donne `lectures non déterminées` (D2, règle 5)."""

    APPEL = "\n\ndef tout(nom):\n    return lire(OUTILS / nom)\n"

    def test_p7_un_lambda(self):
        self.poser_test("\nlire = lambda c: open(c).read()\n" + self.APPEL)
        self.indetermine("famille_a")

    def test_p7_un_parametre_nomme_seulement(self):
        self.poser_test("\n\ndef lire(*, chemin):\n    return open(chemin).read()\n\n\ndef tout(nom):\n    return lire(chemin=OUTILS / nom)\n")
        self.indetermine("famille_a")

    def test_p7_un_alias_local_d_un_parametre(self):
        self.poser_test("\n\ndef lire(nom):\n    p = nom\n    return open(p).read()\n" + self.APPEL)
        self.indetermine("famille_a")

    def test_p7_un_parametre_etoile(self):
        self.poser_test("\n\ndef lire(*noms):\n    for n in noms:\n        open(n)\n" + self.APPEL)
        self.indetermine("famille_a")


class ListeEtTauxDeReport(AvecOutils):
    """Scénario « Rate after the rules on non-literal reads » : la fonction de liste répond, par suite, un ensemble ou la raison."""

    def test_la_ligne_de_commande_donne_la_raison_pour_une_lecture_non_litterale_et_un_ensemble_pour_une_litterale(self):
        import json
        self.poser_test("\n\ndef lire(nom):\n    return open(OUTILS / nom).read()\n")
        self.ecrire("tests/famille_b/test_a.py", TETE + "TEXTE = open(OUTILS / 'copie_a.py').read()\n")
        self.valider()
        r = self.cli("--lectures", "famille_a", "--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["raison"], RAISON)
        r = self.cli("--lectures", "famille_b", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"suite": "famille_b", "lectures": ["tools/copie_a.py"], "raison": ""})


if __name__ == "__main__":
    unittest.main()
