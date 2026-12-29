"""Tâche 1.5 : le vrai script sur un dépôt jetable (archive, dépôt d'une seule validation, `npm ci` hors ligne, `--portable` sous l'environnement
fermé du design D3, un seul relancement des noms rouges, la ligne écrite, l'arbre retiré) et l'isolement : rien ne change dans les quatre lieux
de l'essai jetable, l'arbre d'exécution et le dossier de contexte du lab factice."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, Laboratoire, ligne_durees  # noqa: E402

CLES_DU_LANCEUR = {"HOME", "PATH", "UV_OFFLINE", "RUN_ALL_SUITE_TIMEOUT", "PMZILLA_LAB_WORKSPACE", "PMZILLA_LAB_DATA", "PMZILLA_LAB_WORKTREES",
                   "PMZILLA_LAB_RUN", "PMZILLA_LAB_CONTEXT"}
ROUGE_1 = [ligne_durees("ESSAI-1", "alpha", "python", "2.0", "échec"), ligne_durees("ESSAI-1", "beta", "shell", "3.0", "échec"),
           ligne_durees("ESSAI-1", "gamma", "python", "4.0", "ok")]


class Preparation(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)

    def test_archive_et_depot_d_une_seule_validation_dans_l_arbre_jetable(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        cwd = (lab.faux / "lanceur.cwd.1").read_text(encoding="utf-8").strip()
        self.assertEqual(cwd, str(lab.job / "lab" / "arbre"))
        self.assertEqual((lab.faux / "lanceur.commits.1").read_text(encoding="utf-8").strip(), "1")
        self.assertEqual((lab.faux / "lanceur.arbre.1").read_text(encoding="utf-8").strip(), lab.git("rev-parse", "main^{tree}"))
        fichiers = (lab.faux / "lanceur.fichiers.1").read_text(encoding="utf-8").split()
        self.assertIn("tools/lab_paths.sh", fichiers)
        self.assertIn("mothra/package.json", fichiers)

    def test_l_arbre_vient_de_main_meme_quand_la_tete_est_detachee_ailleurs(self):
        lab = self.lab
        (lab.espace / "AJOUT").write_text("sur main\n", encoding="utf-8")
        lab.git("add", "-A")
        lab.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "deux")
        lab.git("checkout", "-q", "--detach", "HEAD~1")
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual((lab.faux / "lanceur.arbre.1").read_text(encoding="utf-8").strip(), lab.git("rev-parse", "main^{tree}"))
        self.assertEqual(lab.lignes_resultats()[-1][3], lab.sommet())

    def test_npm_ci_hors_ligne_dans_le_dossier_mothra_de_l_arbre(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual((lab.faux / "npm.args.1").read_text(encoding="utf-8").split(), ["ci", "--offline", "--ignore-scripts"])
        self.assertEqual((lab.faux / "npm.cwd.1").read_text(encoding="utf-8").strip(), str(lab.job / "lab" / "arbre" / "mothra"))

    def test_npm_ci_en_echec_donne_impossible_a_l_etape_npm_sans_lancer_les_suites(self):
        lab = self.lab
        lab.npm(1)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 0)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[5], ligne[6]), ("impossible", "npm", "0"))
        self.assertIn(PREFIXE + "passe impossible : npm", sortie)
        self.assertFalse((lab.job / "lab" / "arbre").exists())


class Lancement(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)

    def test_portable_sous_l_environnement_ferme(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual((lab.faux / "lanceur.args.1").read_text(encoding="utf-8").split(), ["--portable"])
        env = lab.env_de("lanceur", 1)
        self.assertEqual(set(env), CLES_DU_LANCEUR)
        self.assertEqual(env["RUN_ALL_SUITE_TIMEOUT"], "3600")
        self.assertEqual(env["UV_OFFLINE"], "1")
        self.assertEqual(env["HOME"], str(lab.maison))
        self.assertEqual(env["PATH"], lab.environnement()["PATH"])
        job = str(lab.job) + "/"
        self.assertEqual(env["PMZILLA_LAB_WORKSPACE"], str(lab.job / "lab" / "arbre"))
        for cle in ("PMZILLA_LAB_DATA", "PMZILLA_LAB_WORKTREES", "PMZILLA_LAB_RUN", "PMZILLA_LAB_CONTEXT"):
            self.assertTrue(env[cle].startswith(job + "lab/"), f"{cle} sort du dossier de la tâche : {env[cle]}")
            self.assertTrue(Path(env[cle]).is_dir() or cle == "PMZILLA_LAB_DATA", cle)

    def test_ni_jeton_ni_age_maximal_ni_marqueur_de_session_dans_le_lanceur(self):
        lab = self.lab
        lab.rejouer(PMZILLA_FINISH_LOCK_MAX_AGE="1", FINISH_LOCK_TOKEN="un-jeton", DBTEST_PORT="5432", PORTABLES_MAC_PLAFOND="60")
        env = lab.env_de("lanceur", 1)
        for absente in ("FINISH_LOCK_TOKEN", "PMZILLA_FINISH_LOCK_MAX_AGE", "CLAUDECODE", "DBTEST_PORT", "PORTABLES_MAC_LANCEUR", "PORTABLES_MAC_LECTEUR",
                        "PORTABLES_MAC_GARDE_MATIN", "PORTABLES_MAC_INTERVALLE", "PORTABLES_MAC_PLAFOND"):
            self.assertNotIn(absente, env)

    def test_chaque_suite_rouge_est_relancee_une_fois_seule_et_les_vertes_jamais(self):   # test-strategy-mac-part, D7
        lab = self.lab
        lab.lanceur([{"code": 1, "lignes": ROUGE_1},
                     {"code": 0, "lignes": [ligne_durees("ESSAI-2", "alpha", "python", "2.0", "ok")]},
                     {"code": 0, "lignes": [ligne_durees("ESSAI-3", "beta", "shell", "3.0", "ok")]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 3)
        for n, suite in ((2, "alpha"), (3, "beta")):
            self.assertEqual((lab.faux / f"lanceur.args.{n}").read_text(encoding="utf-8").split(), [suite])
            self.assertEqual(lab.env_de("lanceur", n), lab.env_de("lanceur", 1))   # même environnement fermé
            self.assertEqual((lab.faux / f"lanceur.cwd.{n}").read_text(encoding="utf-8"), (lab.faux / "lanceur.cwd.1").read_text(encoding="utf-8"))
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[5], ligne[6], ligne[7], ligne[8], ligne[9]), ("rouge non reproduit", "", "3", "", "alpha,beta", ""))
        self.assertIn(PREFIXE + "passe rouge non reproduit : 3 suite(s), 0 rouge(s) confirmée(s), 2 rouge(s) non reproduite(s), 0 lente(s) sur le Mac, 0 min",
                      sortie)

    def test_rouge_confirme_quand_un_nom_est_rouge_deux_fois(self):
        lab = self.lab
        lab.lanceur([{"code": 1, "lignes": ROUGE_1},
                     {"code": 1, "lignes": [ligne_durees("ESSAI-2", "alpha", "python", "2.0", "échec")]},
                     {"code": 0, "lignes": [ligne_durees("ESSAI-3", "beta", "shell", "3.0", "ok")]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[7], ligne[8]), ("rouge confirmé", "alpha", "beta"))
        self.assertEqual(lab.appels("lanceur"), 3)   # un par suite rouge, jamais un second relancement d'une suite

    def test_vert_au_premier_lancement_ne_relance_rien(self):
        lab = self.lab
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "alpha", "python", "2.0", "ok"), ligne_durees("ESSAI-1", "lente", "shell", "1200.5", "ok")]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[6], ligne[9]), ("vert", "2", "lente"))
        self.assertIn(PREFIXE + "passe vert : 2 suite(s), 0 rouge(s) confirmée(s), 0 rouge(s) non reproduite(s), 1 lente(s) sur le Mac, 0 min", sortie)

    def test_code_du_lanceur_autre_que_0_ou_1_donne_impossible_lanceur(self):
        for code_lanceur in (2, 127):
            with self.subTest(code=code_lanceur):
                lab = Laboratoire(self)
                lab.lanceur([{"code": code_lanceur}])
                code, sortie, _ = lab.rejouer()
                self.assertEqual(code, 0, sortie)
                (ligne,) = lab.lignes_resultats()
                self.assertEqual((ligne[4], ligne[5]), ("impossible", "lanceur"))
                self.assertIn(PREFIXE + f"passe impossible : lanceur (code {code_lanceur})", sortie)

    def test_un_relancement_sorti_en_0_sans_ligne_de_durees_donne_impossible_lanceur_avec_sa_ligne(self):
        verte = {"code": 0, "lignes": [ligne_durees("ESSAI-2", "alpha", "python", "2.0", "ok")]}
        # la seule suite rouge, puis la seconde de deux : dans les deux cas le dernier lancement n'écrit aucune ligne dans le fichier des durées
        for rouges, relancements in ((ROUGE_1[:1] + ROUGE_1[2:], [{"code": 0}]), (ROUGE_1, [verte, {"code": 0}])):
            with self.subTest(relancements=len(relancements)):
                lab = Laboratoire(self)
                lab.lanceur([{"code": 1, "lignes": rouges}, *relancements])
                code, sortie, _ = lab.rejouer()
                self.assertEqual(code, 0, sortie)
                self.assertEqual(lab.appels("lanceur"), 1 + len(relancements))
                (ligne,) = lab.lignes_resultats()
                self.assertEqual((ligne[4], ligne[5]), ("impossible", "lanceur"))
                self.assertIn(PREFIXE + "passe impossible : lanceur (code 0)", sortie)
                self.assertNotIn("non inscriptible", sortie)

    def test_premier_lancement_sorti_en_0_sans_aucune_ligne_de_durees_donne_impossible_lanceur(self):   # R9 (R-20261126-05)
        lab = self.lab
        lab.lanceur([{"code": 0}])   # le lanceur sort en 0 sans rien écrire dans le fichier des durées
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[5], ligne[6]), ("impossible", "lanceur", "0"))
        self.assertIn(PREFIXE + "passe impossible : lanceur (code 0)", sortie)
        self.assertNotIn("passe vert", sortie)

    def test_premier_lancement_sorti_en_0_sans_aucune_suite_comptee_donne_impossible_lanceur(self):   # R9 (R-20261126-05)
        lab = self.lab
        lab.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "preparation", "uv", "1.0", "ok")]}])   # la seule ligne est la préparation
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual((ligne[4], ligne[5], ligne[6]), ("impossible", "lanceur", "0"))
        self.assertIn(PREFIXE + "passe impossible : lanceur (code 0)", sortie)
        self.assertNotIn("passe vert", sortie)

    def test_code_1_sans_aucun_nom_rouge_lisible_donne_impossible_lanceur(self):
        lab = self.lab
        lab.lanceur([{"code": 1}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.lignes_resultats()[-1][4:6], ["impossible", "lanceur"])
        self.assertEqual(lab.appels("lanceur"), 1)

    def test_la_ligne_ecrite_porte_le_sommet_les_heures_et_aucun_chemin(self):
        lab = self.lab
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        (ligne,) = lab.lignes_resultats()
        self.assertEqual(ligne[3], lab.sommet())
        self.assertRegex(ligne[0], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertRegex(ligne[1], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertRegex(ligne[2], r"^\d+$")
        texte = lab.resultats.read_text(encoding="utf-8")
        for fragment in (str(lab.base), str(lab.maison), "/"):
            self.assertNotIn(fragment, texte)
        self.assertEqual(oct(lab.resultats.stat().st_mode & 0o777), "0o600")

    def test_l_arbre_est_retire_et_les_sorties_restent_dans_le_dossier_de_donnees_de_la_tache(self):
        lab = self.lab
        lab.lanceur([{"code": 1, "lignes": ROUGE_1}, {"code": 1, "lignes": [ligne_durees("ESSAI-2", "alpha", "python", "2.0", "échec")]}])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertFalse((lab.job / "lab" / "arbre").exists())
        self.assertTrue((lab.job / "lab" / "data" / "mesures" / "run_all-durees.tsv").is_file())

    def test_les_dossiers_du_lab_de_la_passe_sont_recrees_a_chaque_passe(self):
        lab = self.lab
        lab.rejouer()
        vieux = lab.job / "lab" / "data" / "vieux.txt"
        vieux.write_text("reste de la passe précédente\n", encoding="utf-8")
        (lab.espace / "AJOUT").write_text("un second commit\n", encoding="utf-8")
        lab.git("add", "-A")
        lab.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "deux")
        (lab.faux / "lanceur.n").unlink()
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertFalse(vieux.exists())
        self.assertEqual(len(lab.lignes_resultats()), 2)

    def test_main_inchange_depuis_la_derniere_passe_verte_ne_lance_rien(self):
        lab = self.lab
        lab.rejouer()
        self.assertEqual(lab.appels("lanceur"), 1)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertIn(PREFIXE + "main inchangé depuis la dernière passe verte : rien à faire", sortie)
        self.assertEqual(lab.appels("lanceur"), 1)
        self.assertEqual(lab.appels("npm"), 1)
        self.assertEqual([ligne[4] for ligne in lab.lignes_resultats()], ["vert", "inchangé"])
        self.assertEqual(lab.lignes_resultats()[-1][6], "0")


class Isolement(unittest.TestCase):
    def test_rien_ne_change_dans_les_lieux_surveilles_ni_dans_l_arbre_d_execution_et_le_contexte(self):
        lab = Laboratoire(self)
        lab.lanceur([{"code": 1, "lignes": ROUGE_1}, {"code": 0, "lignes": [ligne_durees("ESSAI-2", "alpha", "python", "2.0", "ok")]}])
        surveilles = [lab.espace / ".git", lab.donnees, lab.lab / "worktrees", lab.lab / "run", lab.lab / "contexte"]
        avant = lab.instantane(*surveilles)
        self.assertGreater(len(avant), 8)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        apres = lab.instantane(*surveilles)
        self.assertEqual(apres, avant)

    def test_lab_paths_sous_l_environnement_du_lanceur_reste_dans_le_dossier_de_la_tache(self):
        lab = Laboratoire(self)
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        lignes = (lab.faux / "lanceur.chemins.1").read_text(encoding="utf-8").splitlines()
        chemins = dict(ligne.split("=", 1) for ligne in lignes if re.match(r"^[a-z_]+=/", ligne))
        self.assertEqual(set(chemins), {"code_root", "content_root", "lab_folder", "run_tree", "data_folder", "backups_folder", "context_folder",
                                        "worktrees_folder"})
        job = str(lab.job)
        for nom, chemin in chemins.items():
            self.assertTrue(chemin == job or chemin.startswith(job + "/"), f"{nom} sort du dossier de la tâche : {chemin}")


if __name__ == "__main__":
    unittest.main()
