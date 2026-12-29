"""
Change test-strategy-slow-suites-split (D5.2, D5.3) : Classes du worktree des enveloppes figées déplacées de test_outils_figes.py (création, retrait, fichiers), textes inchangés.
Le socle (constantes, doublures, `Dossier`, `git`) reste dans tests/outils_figes/test_outils_figes.py, importé ici.

    uv run python -m unittest discover -s tests/outils_figes_worktree -v
"""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_outils_figes.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
from test_outils_figes import (  # noqa: E402
    SOURCE, L97, L96_ARG, Dossier, git, L95, L97_PATCHS, RETRAIT_PATCH, RETRAIT_DEJA_DANS_MAIN,
)
import sandbox_config  # noqa: E402


class Worktree(Dossier):
    def test_run_index_et_run_travail_acceptent_un_worktree_existant(self):
        wt = self.worktree()
        for forme in (("run", "--index", "--worktree", str(wt)), ("run", "--travail", "--worktree", str(wt), "sandbox_config"),
                      ("run", "--worktree", str(wt), "--travail"), ("run", "--index", f"--worktree={wt}", "doctor")):
            with self.subTest(forme=forme):
                r = self.lance("ci_local.sh", *forme)
                self.assertEqual(r.returncode, 0, r.stderr)
                trace = self.args_ci()
                self.assertEqual(trace[0], str(wt.resolve()))          # le script figé tourne dans ce worktree
                self.assertEqual(trace[1], "run")
                self.assertNotIn("--worktree", trace)                   # l'option n'est pas transmise
                self.assertFalse([a for a in trace if a.startswith("--worktree")])
                self.assertIn(forme[1] if forme[1] != "--worktree" else "--travail", trace)

    def test_delai_suite_passe_inchange_au_script_fige(self):
        """reduire-gestes-auteur-session, D2 : `--delai-suite <n>` juste après `run` est transmis tel quel (l'enveloppe ne passe que des arguments) ; --worktree reste retiré."""
        wt = self.worktree()
        for forme in (("run", "--delai-suite", "1200", "--travail", "--worktree", str(wt), "doctor"), ("run", "--delai-suite", "900", "--index", f"--worktree={wt}")):
            with self.subTest(forme=forme):
                r = self.lance("ci_local.sh", *forme)
                self.assertEqual(r.returncode, 0, r.stderr)
                trace = self.args_ci()
                self.assertEqual(trace[0], str(wt.resolve()))
                self.assertEqual(trace[1:4], ["run", "--delai-suite", forme[2]])
                self.assertFalse([a for a in trace if a.startswith("--worktree")])

    def test_sans_worktree_le_script_fige_tourne_dans_le_workspace_jamais_dans_le_dossier_courant(self):
        """B2 : la forme inverse de l'ancien test : le dossier courant de la session ne décide de rien."""
        wt = self.worktree()
        for cwd in (wt, self.hors, self.base, self.worktrees):
            with self.subTest(cwd=str(cwd)):
                self.assertEqual(self.lance("ci_local.sh", "places", cwd=cwd).returncode, 0)
                self.assertEqual(self.args_ci()[0], str(self.workspace.resolve()))
                self.assertEqual(self.lance("ci_local.sh", "run", cwd=cwd).returncode, 0)
                self.assertEqual(self.args_ci()[0], str(self.workspace.resolve()))

    def test_worktree_non_inscrit_par_le_workspace_code_96(self):
        """B2 : un dossier qui a un fichier .git sous les worktrees mais que le workspace n'inscrit pas (ou inscrit sous un autre chemin) est refusé."""
        wt = self.worktree("wt-libre", inscrit=False)
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(wt)), 96, L96_ARG.format("--worktree"))
        self.ecrire(self.workspace / ".git" / "worktrees" / "autre" / "gitdir", f"{self.hors.resolve()}/.git\n")      # une inscription qui vise ailleurs
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(wt)), 96, L96_ARG.format("--worktree"))
        self.ecrire(self.workspace / ".git" / "worktrees" / "wt-libre" / "gitdir", f"{wt.resolve()}/.git\n")           # inscrit : accepté
        self.assertEqual(self.lance("ci_local.sh", "run", "--index", "--worktree", str(wt)).returncode, 0)

    def test_worktree_inscrit_mais_sous_un_sous_dossier_code_96(self):
        wt = self.worktree()
        (wt / "mothra").mkdir()
        self.ecrire(wt / "mothra" / ".git", "gitdir: x\n")
        self.ecrire(self.workspace / ".git" / "worktrees" / "m" / "gitdir", f"{(wt / 'mothra').resolve()}/.git\n")
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(wt / "mothra")), 96, L96_ARG.format("--worktree"))
        niveau2 = self.worktrees / "groupe" / "wt-b"
        self.ecrire(niveau2 / ".git", "gitdir: x\n")
        self.ecrire(self.workspace / ".git" / "worktrees" / "b" / "gitdir", f"{niveau2.resolve()}/.git\n")
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(niveau2)), 96, L96_ARG.format("--worktree"))

    def test_worktree_hors_du_dossier_des_worktrees_code_96(self):
        dehors = self.hors / "wt"
        self.ecrire(dehors / ".git", "gitdir: x\n")
        for cible in (dehors, self.base / "inexistant", self.worktrees, self.worktrees / "absent", Path("relatif/wt-a")):
            with self.subTest(cible=str(cible)):
                r = self.lance("ci_local.sh", "run", "--index", "--worktree", str(cible))
                self.refuse(r, 96, L96_ARG.format("--worktree"), secrets=(cible,) if cible.is_absolute() else ())

    def test_dossier_sous_les_worktrees_sans_fichier_git_code_96(self):
        (self.worktrees / "simple").mkdir()
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(self.worktrees / "simple")), 96, L96_ARG.format("--worktree"))

    def test_sous_dossier_d_un_worktree_code_96(self):
        wt = self.worktree()
        (wt / "mothra").mkdir()
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(wt / "mothra")), 96, L96_ARG.format("--worktree"))

    def test_lien_vers_l_exterieur_code_96(self):
        dehors = self.hors / "vrai"
        self.ecrire(dehors / ".git", "gitdir: x\n")
        (self.worktrees / "lien").symlink_to(dehors)
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", str(self.worktrees / "lien")), 96, L96_ARG.format("--worktree"))

    def test_dotdot_dans_le_chemin_code_96(self):
        wt = self.worktree()
        chemin = f"{self.worktrees}/../worktrees/{wt.name}"
        self.refuse(self.lance("ci_local.sh", "run", "--index", "--worktree", chemin), 96, L96_ARG.format("--worktree"))

    def test_worktree_refuse_hors_de_run_index_et_run_travail(self):
        wt = str(self.worktree())
        for forme in (("places", "--worktree", wt), ("run", "--worktree", wt), ("run", "--rejeu", "portable", "x", "--worktree", wt),
                      ("run", "--index", "--worktree"), ("run", "--index", "--worktree", "")):
            with self.subTest(forme=forme):
                self.refuse(self.lance("ci_local.sh", *forme), 96, L96_ARG.format("--worktree"))

    def test_code_7_quand_le_worktree_est_dans_la_liste_du_verrou_de_fin(self):
        """Le script figé tourne dans le worktree nommé : son gel ciblé (règle de finish_lock, évaluée sur son dossier de travail) rend 7 ;
        la doublure lit une liste du verrou et rend 7 quand son dossier de travail y figure."""
        gele, libre = self.worktree("wt-gele"), self.worktree("wt-libre")
        self.ecrire(self.aux / "verrou-liste.txt", f"{gele.resolve()}\n")
        r = self.lance("ci_local.sh", "run", "--index", "--worktree", str(gele))
        self.assertEqual(r.returncode, 7, r.stderr)
        self.assertEqual(self.args_ci()[0], str(gele.resolve()))        # il a bien été lancé dans ce worktree-là
        r = self.lance("ci_local.sh", "run", "--index", "--worktree", str(libre))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.args_ci()[0], str(libre.resolve()))


class Fichiers(Dossier):
    def appel(self, *args):
        return self.lance("gh_issue.sh", *args)

    def test_body_file_et_comment_file_acceptes_sous_le_scratchpad_et_les_etapes(self):
        for dossier in (self.scratch, self.etapes, self.sessions / "s2" / "scratchpad"):
            (dossier).mkdir(parents=True, exist_ok=True)
            fichier = dossier / "corps.md"
            fichier.write_text("texte\n", encoding="utf-8")
            for option in ("--body-file", "--comment-file", "--description-file"):
                with self.subTest(dossier=str(dossier), option=option):
                    sous = {"--body-file": "new-idea", "--comment-file": "comment-idea", "--description-file": "edit-milestone"}[option]
                    r = self.appel(sous, "x", option, str(fichier))
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertEqual(self.trace("gh")["argv"], [sous, "x", option, str(fichier)])
                    (self.aux / "trace-gh.json").unlink()

    def test_fichier_hors_des_dossiers_permis_code_96_sans_la_valeur(self):
        dehors = self.hors / "corps.md"
        dehors.write_text("x\n", encoding="utf-8")
        for option in ("--body-file", "--comment-file", "--description-file"):
            with self.subTest(option=option, forme="séparée"):
                self.refuse(self.appel("new-idea", option, str(dehors)), 96, L96_ARG.format(option), secrets=(dehors, self.hors))
            with self.subTest(option=option, forme="égal"):
                self.refuse(self.appel("new-idea", f"{option}={dehors}"), 96, L96_ARG.format(option), secrets=(dehors, self.hors))

    def test_les_abreviations_de_l_option_ne_contournent_pas_le_controle(self):
        dehors = self.hors / "corps.md"
        dehors.write_text("x\n", encoding="utf-8")
        for abrege, complet in (("--body-f", "--body-file"), ("--body-", "--body-file"), ("--comment", "--comment-file"),
                                ("--comment-f", "--comment-file"), ("--descr", "--description-file"), ("--sort", "--sortie"),
                                ("--so", "--sortie")):
            with self.subTest(abrege=abrege):
                self.refuse(self.appel("new-idea", abrege, str(dehors)), 96, L96_ARG.format(complet), secrets=(dehors,))
                self.refuse(self.appel("new-idea", f"{abrege}={dehors}"), 96, L96_ARG.format(complet), secrets=(dehors,))

    def test_body_texte_n_est_pas_une_option_de_fichier(self):
        r = self.appel("new-idea", "--title", "T", "--body", str(self.hors / "texte-libre"))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_chemins_refuses_relatif_dotdot_et_liens(self):
        dedans = self.scratch / "corps.md"
        dedans.write_text("x\n", encoding="utf-8")
        dehors = self.hors / "secret.md"
        dehors.write_text("x\n", encoding="utf-8")
        (self.scratch / "lien.md").symlink_to(dehors)                       # un fichier lien, sous le scratchpad, vers l'extérieur
        (self.sessions / "s1" / "dossier-lien").symlink_to(self.hors)       # un dossier lien vers l'extérieur
        cas = {"relatif": "corps.md", "dotdot": f"{self.scratch}/../../../ailleurs/secret.md", "lien-fichier": str(self.scratch / "lien.md"),
               "lien-dossier": str(self.sessions / "s1" / "dossier-lien" / "secret.md"),
               "dossier-parent-absent": str(self.scratch / "absent" / "corps.md"), "vide": ""}
        for nom, valeur in cas.items():
            with self.subTest(cas=nom):
                self.refuse(self.appel("new-idea", "--body-file", valeur), 96, L96_ARG.format("--body-file"))

    def test_option_de_fichier_sans_valeur_code_96(self):
        self.refuse(self.appel("new-idea", "--body-file"), 96, L96_ARG.format("--body-file"))

    def test_sortie_sous_le_scratchpad_acceptee_et_ailleurs_refusee(self):
        dedans = self.scratch / "lecture.json"
        r = self.appel("list", "--sortie", str(dedans))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(dedans.exists())                                    # la doublure écrit le fichier de --sortie
        self.assertEqual(self.trace("gh")["argv"], ["list", "--sortie", str(dedans)])
        (self.aux / "trace-gh.json").unlink()
        r = self.appel("view", "R-1", f"--sortie={dedans}")
        self.assertEqual(r.returncode, 0, r.stderr)
        for dehors in (self.etapes / "lecture.json", self.hors / "lecture.json", self.maison / "lecture.json"):
            with self.subTest(dehors=str(dehors)):
                (self.aux / "trace-gh.json").unlink(missing_ok=True)
                self.refuse(self.appel("list", "--sortie", str(dehors)), 96, L96_ARG.format("--sortie"), secrets=(dehors,))
                self.refuse(self.appel("view", "R-1", f"--sortie={dehors}"), 96, L96_ARG.format("--sortie"), secrets=(dehors,))

    def test_les_options_apres_le_double_tiret_sont_laissees_telles_quelles(self):
        r = self.appel("new-idea", "--title", "T", "--", "--body-file")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.trace("gh")["argv"], ["new-idea", "--title", "T", "--", "--body-file"])


class CreationDeWorktree(Dossier):
    def setUp(self):
        super().setUp()
        git("init", "-q", cwd=self.workspace)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.workspace)
        self.ecrire(self.workspace / "README.md", "base\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "initial", cwd=self.workspace)
        git("branch", "base-ok", cwd=self.workspace)
        git("tag", "une-etiquette", cwd=self.workspace)
        self.commit = git("rev-parse", "HEAD", cwd=self.workspace)

    def ajoute(self, branche, base, **kw):
        return self.lance("worktree.sh", "add", branche, base, **kw)

    def dossiers_des_worktrees(self):
        return sorted(p.name for p in self.worktrees.iterdir())

    def test_cree_la_branche_depuis_la_base_et_le_worktree_sous_le_dossier_des_worktrees(self):
        r = self.ajoute("spec/exemple-n2", "base-ok")
        self.assertEqual(r.returncode, 0, r.stderr)
        dossier = self.worktrees / "wt-spec-exemple-n2"
        self.assertTrue((dossier / ".git").is_file())
        self.assertTrue((dossier / "README.md").is_file())
        self.assertEqual(git("rev-parse", "spec/exemple-n2", cwd=self.workspace), self.commit)
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=dossier), "spec/exemple-n2")
        self.assertEqual(self.dossiers_des_worktrees(), ["wt-spec-exemple-n2"])
        self.assertEqual(git("worktree", "list", "--porcelain", cwd=self.workspace).count("worktree "), 2)

    def test_chaque_barre_oblique_devient_un_tiret(self):
        self.assertEqual(self.ajoute("feat/a/b", "main").returncode, 0)
        self.assertTrue((self.worktrees / "wt-feat-a-b").is_dir())
        self.assertEqual(self.ajoute("simple", "main").returncode, 0)
        self.assertTrue((self.worktrees / "wt-simple").is_dir())

    def test_nom_vide_ou_commencant_par_main_code_96_et_rien_cree(self):
        for nom in ("", "main", "main-x", "mainline", "main/x"):
            with self.subTest(nom=nom):
                r = self.ajoute(nom, "base-ok")
                self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("branche")), r.stdout)
        self.assertEqual(self.dossiers_des_worktrees(), [])
        self.assertEqual(git("branch", "--list", cwd=self.workspace).count("\n"), 1)         # main et base-ok seulement

    def test_nom_invalide_pour_git_code_96(self):
        for nom in ("-x", "--force", "a..b", "x y", "a~1", "x/", ".cache", "a.lock", "x:y"):
            with self.subTest(nom=nom):
                r = self.ajoute(nom, "base-ok")
                self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("branche")))
        self.assertEqual(self.dossiers_des_worktrees(), [])

    def test_les_noms_que_git_developperait_sont_refuses(self):
        """R3 : `HEAD` et tout nom qui contient `@{` (`@{-1}`, `main@{1}`) ne sont ni une branche ni une base."""
        for nom in ("HEAD", "@{-1}", "feat@{1}", "x@{u}"):
            with self.subTest(branche=nom):
                r = self.ajoute(nom, "base-ok")
                self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("branche")), r.stdout)
            with self.subTest(base=nom):
                r = self.ajoute("feat/y", nom)
                self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("base")), r.stdout)
        self.assertEqual(self.dossiers_des_worktrees(), [])

    def test_le_nombre_d_arguments_est_controle_en_premier(self):
        """R3 : quatre arguments ou plus : « argument refusé : base », même quand la branche est elle-même refusée."""
        for args in (("add", "-x", "main", "en-trop"), ("add", "", "", "a", "b"), ("add", "feat/x", "absente", "en-trop")):
            with self.subTest(args=args):
                r = self.lance("worktree.sh", *args)
                self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("base")))
        self.assertEqual(self.dossiers_des_worktrees(), [])

    def test_la_base_est_lue_dans_refs_heads_meme_quand_une_etiquette_porte_le_meme_nom(self):
        git("branch", "double", cwd=self.workspace)                                    # la branche : le commit initial
        self.ecrire(self.workspace / "suite.md", "suite\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "suite", cwd=self.workspace)
        git("tag", "double", cwd=self.workspace)                                       # l'étiquette de même nom : le commit suivant
        etiquette = git("rev-parse", "refs/tags/double", cwd=self.workspace)
        self.assertNotEqual(etiquette, self.commit)
        r = self.ajoute("feat/double", "double")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(git("rev-parse", "feat/double", cwd=self.workspace), self.commit)

    def test_les_crochets_et_la_configuration_de_git_viennent_de_dossiers_conf(self):
        """Ceinture de B1 : core.hooksPath posé par l'environnement l'emporte sur celui du dépôt, que la session peut écrire."""
        du_depot = self.hors / "crochets-du-depot"
        for dossier, marque in ((self.crochets, "conf"), (du_depot, "depot")):
            dossier.mkdir(parents=True, exist_ok=True)
            crochet = dossier / "post-checkout"
            crochet.write_text(f'#!/bin/sh\necho {marque} >> "{self.aux}/crochet-{marque}.txt"\n', encoding="utf-8")
            crochet.chmod(0o755)
        git("config", "core.hooksPath", str(du_depot), cwd=self.workspace)
        r = self.ajoute("feat/crochets", "main", env={"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": str(du_depot)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.aux / "crochet-conf.txt").exists())
        self.assertFalse((self.aux / "crochet-depot.txt").exists())

    def test_sans_argument_la_branche_est_refusee_puis_la_base(self):
        r = self.lance("worktree.sh", "add")
        self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("branche")))
        r = self.lance("worktree.sh", "add", "feat/x")
        self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("base")))
        r = self.lance("worktree.sh", "add", "feat/x", "main", "en-trop")
        self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("base")))
        self.assertEqual(self.dossiers_des_worktrees(), [])

    def test_base_qui_n_est_pas_une_branche_locale_code_96(self):
        for base in ("", "absente", "une-etiquette", self.commit, self.commit[:8], "origin/main", "refs/heads/absente", "HEAD", "-x", "--detach"):
            with self.subTest(base=base):
                r = self.ajoute("feat/x", base)
                self.assertEqual((r.returncode, r.stderr.strip()), (96, L96_ARG.format("base")), r.stdout)
        self.assertEqual(self.dossiers_des_worktrees(), [])
        self.assertNotIn("feat/x", git("branch", "--list", cwd=self.workspace))

    def test_branche_existante_ouverte_nulle_part_est_rouverte_sans_etre_recreee(self):
        # R-20261110-22 (Q10), remplace test_branche_deja_existante_rend_le_code_de_git : une branche locale qui existe et n'est ouverte dans aucun
        # worktree est reprise telle quelle (git worktree add sans -b), jamais recréée ni ramenée sur la base.
        self.ecrire(self.workspace / "suite.md", "suite\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "suite", cwd=self.workspace)                    # main avance ; la branche reste sur le commit initial
        git("branch", "reprise", self.commit, cwd=self.workspace)
        self.assertNotEqual(git("rev-parse", "main", cwd=self.workspace), self.commit)
        r = self.ajoute("reprise", "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        dossier = self.worktrees / "wt-reprise"
        self.assertTrue((dossier / ".git").is_file())
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=dossier), "reprise")
        self.assertEqual(git("rev-parse", "reprise", cwd=self.workspace), self.commit)       # non ramenée sur main
        self.assertFalse((dossier / "suite.md").exists())
        self.assertEqual(self.dossiers_des_worktrees(), ["wt-reprise"])

    def test_branche_ouverte_dans_un_autre_worktree_rend_le_code_de_git(self):
        # Le code de refus de git dépend de sa version (128 sur le Mac, 255 dans l'image de la CI) : il est mesuré sur le même git,
        # par la même commande lancée directement, puis comparé à celui que rend l'enveloppe. Aucun code de l'enveloppe n'est ajouté.
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.workspace), "GIT_CONFIG_NOSYSTEM": "1"}
        git("branch", "occupee", cwd=self.workspace)
        git("worktree", "add", "-q", str(self.hors / "ouvert"), "occupee", cwd=self.workspace)
        direct = subprocess.run(["git", "worktree", "add", str(self.hors / "direct"), "occupee"], cwd=str(self.workspace),
                                capture_output=True, text=True, env=env)
        self.assertNotEqual(direct.returncode, 0, direct.stderr)
        r = self.ajoute("occupee", "main")
        self.assertEqual(r.returncode, direct.returncode, r.stderr)
        self.assertIn("occupee", r.stderr)
        self.assertEqual(self.dossiers_des_worktrees(), [])
        self.assertFalse((self.hors / "direct").exists())

    def test_reglage_local_du_chemin_de_la_liste_pose_et_ignore_par_git(self):
        # Comme tools/worktree.sh : .claude/settings.local.json porte le chemin de la liste des noms sensibles de dossiers.conf. La liste n'est jamais
        # ouverte (test d'existence seulement). Posé seulement quand git l'ignore dans le worktree créé ; sinon rien n'est écrit et le code reste 0.
        reglage = ".claude/settings.local.json"
        r = self.ajoute("feat/sans-ignore", "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.worktrees / "wt-feat-sans-ignore" / reglage).exists())
        self.ecrire(self.workspace / ".gitignore", f"{reglage}\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "ignorer le réglage local", cwd=self.workspace)
        r = self.ajoute("feat/avec-ignore", "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        dossier = self.worktrees / "wt-feat-avec-ignore"
        contenu = json.loads((dossier / reglage).read_text(encoding="utf-8"))
        self.assertEqual(contenu["env"], {"PMZILLA_LAB_SENSITIVE_NAMES": str(self.noms), "PMZILLA_NOMS": str(self.noms)})
        git("check-ignore", "-q", reglage, cwd=dossier)
        self.assertEqual(git("status", "--porcelain", cwd=dossier), "")
        self.assertEqual(self.noms.read_text(encoding="utf-8"), "fictif\n")

    def test_reglage_local_jamais_ecrit_par_un_lien_de_la_branche(self):
        """Le dossier .claude d'une branche qui est un lien : l'enveloppe, hors du bac à sable, n'écrit rien à travers lui. Ici le chemin passe par la
        branche « non ignoré » : git check-ignore échoue au-delà d'un lien, donc le réglage est jugé non ignoré et rien n'est écrit."""
        cible = self.hors / "cible"
        cible.mkdir()
        self.ecrire(self.workspace / ".gitignore", ".claude/settings.local.json\n")
        os.symlink(cible, self.workspace / ".claude")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "un lien .claude", cwd=self.workspace)
        r = self.ajoute("feat/lien", "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(list(cible.iterdir()), [])

    def test_les_variables_git_de_la_session_ne_passent_pas(self):
        autre = self.hors / "autre-depot"
        autre.mkdir()
        git("init", "-q", cwd=autre)
        r = self.ajoute("feat/env", "main", env={"GIT_DIR": str(autre / ".git"), "GIT_WORK_TREE": str(autre), "GIT_INDEX_FILE": str(autre / "x"),
                                                 "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": "/inexistant"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(git("rev-parse", "feat/env", cwd=self.workspace), self.commit)
        self.assertNotIn("feat/env", git("branch", "--list", cwd=autre))

    def test_empreinte_controlee_avant_tout(self):
        (self.figes / "dossiers.conf").write_text((self.figes / "dossiers.conf").read_text(encoding="utf-8") + "# x\n", encoding="utf-8")
        r = self.ajoute("feat/x", "main")
        self.assertEqual((r.returncode, r.stderr.strip()), (97, L97.format("dossiers.conf")))
        self.assertEqual(self.dossiers_des_worktrees(), [])

    def test_liste_des_noms_absente_code_3_rien_cree(self):
        self.noms.unlink()
        r = self.ajoute("feat/sans-liste", "main")
        self.assertEqual((r.returncode, r.stderr.strip()), (3, "outil figé : liste des noms sensibles absente ; rien n'est créé"), r.stdout)
        self.assertEqual(self.dossiers_des_worktrees(), [])
        self.assertNotIn("feat/sans-liste", git("branch", "--list", cwd=self.workspace))

    # --- 7.7 : ni npm ni aucun autre programme que git ----------------------------------------------------------------------------------
    def test_aucun_npm_ni_script_d_installation_meme_quand_la_base_en_declare_un(self):
        bin_faux = self.base / "bin-faux"
        bin_faux.mkdir()
        appels = self.aux / "appels-npm.txt"
        for programme in ("npm", "npx", "node"):
            faux = bin_faux / programme
            faux.write_text(f'#!/bin/sh\necho "{programme} $@" >> "{appels}"\n', encoding="utf-8")
            faux.chmod(0o755)
        marqueur = self.aux / "marqueur-installation"
        paquet = {"name": "x", "version": "1.0.0", "scripts": {"install": f"touch {marqueur}", "postinstall": f"touch {marqueur}",
                                                                "prepare": f"touch {marqueur}"}}
        self.ecrire(self.workspace / "mothra" / "package.json", json.dumps(paquet))
        self.ecrire(self.workspace / "mothra" / "package-lock.json", json.dumps({"name": "x", "lockfileVersion": 3, "packages": {}}))
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "paquet avec un script d'installation", cwd=self.workspace)
        git("branch", "base-npm", cwd=self.workspace)
        env = {"PATH": f"{bin_faux}:/usr/bin:/bin", "WORKTREE_NPM": str(bin_faux / "npm"), "npm_config_ignore_scripts": "false"}
        r = self.ajoute("feat/npm", "base-npm", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.worktrees / "wt-feat-npm" / "mothra" / "package.json").is_file())
        self.assertFalse(appels.exists(), "un faux npm, npx ou node a été appelé")
        self.assertFalse(marqueur.exists(), "un script d'installation a tourné")
        self.assertFalse((self.worktrees / "wt-feat-npm" / "mothra" / "node_modules").exists())

    def test_l_enveloppe_n_appelle_que_git_et_les_outils_du_relevé(self):
        """Lecture statique des lignes de code (hors commentaires) de l'enveloppe : aucun programme d'installation n'y figure."""
        code = [l for l in (SOURCE / "worktree.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        for mot in ("npm", "npx", "node", "yarn", "pnpm", "uv", "python", "pip", "make", "docker", "gh"):
            for ligne in code:
                self.assertIsNone(re.search(rf"(?<![\w-]){re.escape(mot)}(?![\w-])", ligne), f"{mot} : {ligne}")


class RetraitDeWorktree(Dossier):
    """`worktree.sh remove <branche>` (change session-gestures-transfer, tâche 1.3, design D3 ; R-20261118-03 (3), R-20261118-05 (1) et (4)) : les contrôles de D3 dans leur
    ordre, le patch écrit puis relu, l'étiquette locale archive/<branche> sur le sommet exact, le retrait du worktree propre sans --force, la branche supprimée après relecture
    de l'étiquette, rien poussé. Le dépôt, ses worktrees et son remote sont jetables ; aucun nom de branche n'est imprimé."""

    def setUp(self):
        super().setUp()
        git("init", "-q", cwd=self.workspace)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.workspace)
        self.ecrire(self.workspace / "README.md", "base\n")
        git("add", "-A", cwd=self.workspace)
        git("commit", "-q", "-m", "initial", cwd=self.workspace)
        self.patchs = self.base / "patchs"
        self.patchs.mkdir()
        self.ecrire_conf(patchs=self.patchs)
        self.releve()
        self.processus = []
        self.addCleanup(self.tuer)

    def tuer(self):
        for p in self.processus:
            p.kill()
            p.wait()

    def branche(self, nom, garder_le_worktree=True, commit=True, fichier="nouveau.txt"):
        """La branche <nom> depuis main, son worktree sous le dossier des worktrees, un commit de plus (un fichier texte et un fichier binaire)."""
        dossier = self.worktrees / ("wt-" + nom.replace("/", "-"))
        git("worktree", "add", "-q", "-b", nom, str(dossier), "main", cwd=self.workspace)
        if commit:
            self.ecrire(dossier / fichier, "du texte\n")
            (dossier / "binaire.bin").write_bytes(bytes(range(256)) * 4)
            git("add", "-A", cwd=dossier)
            git("commit", "-q", "-m", "travail", cwd=dossier)
        if not garder_le_worktree:
            git("worktree", "remove", str(dossier), cwd=self.workspace)
        return dossier

    def retire(self, *args, **kw):
        return self.lance("worktree.sh", "remove", *args, **kw)

    def etat(self, avec_patchs=True):
        """Ce qu'un refus ne change pas : références (branches et étiquettes), worktrees et leurs dossiers, patchs."""
        return (git("for-each-ref", "--format=%(refname) %(objectname)", cwd=self.workspace), git("worktree", "list", "--porcelain", cwd=self.workspace),
                sorted(p.name for p in self.worktrees.iterdir()), sorted(p.name for p in self.patchs.iterdir()) if avec_patchs else None)

    def refuse_retrait(self, r, code, ligne, avant, branche, avec_patchs=True):
        self.assertEqual((r.returncode, r.stderr.strip()), (code, ligne), r.stdout)
        self.assertNotIn(branche, r.stdout + r.stderr)
        self.assertEqual(self.etat(avec_patchs), avant)

    def verrou(self, pid):
        dossier = self.workspace / ".git" / "pmzilla-fin-en-cours"
        dossier.mkdir(exist_ok=True)
        (dossier / "pid").unlink(missing_ok=True)
        if pid is not None:
            (dossier / "pid").write_text(f"{pid}\n", encoding="utf-8")
        return dossier

    # --- ce qui est fait ---------------------------------------------------------------------------------------------------------------
    def test_retire_le_worktree_et_la_branche_apres_patch_et_etiquette(self):
        dossier = self.branche("feat/exemple")
        sommet = git("rev-parse", "feat/exemple", cwd=self.workspace)
        principal = git("rev-parse", "main", cwd=self.workspace)
        r = self.retire("feat/exemple")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_PATCH), r.stdout)
        self.assertNotIn("feat/exemple", r.stdout + r.stderr)
        self.assertFalse(dossier.exists())
        self.assertEqual(git("branch", "--list", "feat/exemple", cwd=self.workspace), "")
        self.assertEqual(git("rev-parse", "refs/tags/archive/feat/exemple", cwd=self.workspace), sommet)       # l'étiquette locale, sur le sommet exact
        self.assertEqual(git("rev-parse", "main", cwd=self.workspace), principal)
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.workspace), "main")
        self.assertEqual(git("worktree", "list", "--porcelain", cwd=self.workspace).count("worktree "), 1)

    def test_le_patch_est_ecrit_relu_et_applicable_a_main(self):
        self.branche("feat/exemple")
        sommet = git("rev-parse", "feat/exemple", cwd=self.workspace)
        self.assertEqual(self.retire("feat/exemple").returncode, 0)
        fichiers = sorted(self.patchs.iterdir())
        self.assertEqual(len(fichiers), 1, fichiers)
        patch = fichiers[0]
        self.assertTrue(patch.name.endswith(".patch") and sommet[:12] in patch.name, patch.name)
        self.assertTrue(patch.name.startswith("feat-exemple-"), patch.name)          # le nom du fichier : la branche (chaque barre devient un tiret) et son sommet
        self.assertGreater(patch.stat().st_size, 0)
        git("apply", "--check", str(patch), cwd=self.workspace)                     # le patch s'applique à main : texte et binaire
        attendu = subprocess.run(["git", "diff", "--binary", f"main...{sommet}"], cwd=str(self.workspace), capture_output=True, check=True,
                                 env={"PATH": "/usr/bin:/bin", "HOME": str(self.base)}).stdout
        self.assertEqual(patch.read_bytes(), attendu)

    def test_une_branche_deja_dans_main_n_a_pas_besoin_de_patch(self):
        self.branche("feat/deja", commit=False)
        r = self.retire("feat/deja")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_DEJA_DANS_MAIN), r.stdout)
        self.assertEqual(sorted(self.patchs.iterdir()), [])
        self.assertEqual(git("rev-parse", "refs/tags/archive/feat/deja", cwd=self.workspace), git("rev-parse", "main", cwd=self.workspace))
        self.assertEqual(git("branch", "--list", "feat/deja", cwd=self.workspace), "")

    def test_une_branche_sans_worktree_est_retiree_de_meme(self):
        self.branche("feat/seule", garder_le_worktree=False)
        sommet = git("rev-parse", "feat/seule", cwd=self.workspace)
        r = self.retire("feat/seule")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_PATCH), r.stdout)
        self.assertEqual(git("rev-parse", "refs/tags/archive/feat/seule", cwd=self.workspace), sommet)
        self.assertEqual(git("branch", "--list", "feat/seule", cwd=self.workspace), "")

    def test_une_etiquette_deja_sur_le_sommet_est_gardee(self):
        self.branche("feat/exemple")
        git("tag", "archive/feat/exemple", "feat/exemple", cwd=self.workspace)
        r = self.retire("feat/exemple")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_PATCH), r.stdout)
        self.assertEqual(git("branch", "--list", "feat/exemple", cwd=self.workspace), "")

    def test_un_verrou_perime_n_arrete_pas_le_retrait(self):
        self.branche("feat/exemple")
        mort = subprocess.Popen(["true"])
        mort.wait()
        self.verrou(mort.pid)
        r = self.retire("feat/exemple")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_PATCH), r.stdout)

    def test_rien_n_est_pousse(self):
        """Un remote jetable : après le retrait, il ne porte ni l'étiquette, ni la branche, ni rien de plus que main."""
        distant = self.base / "distant.git"
        git("init", "-q", "--bare", str(distant), cwd=self.base)
        git("remote", "add", "origin", str(distant), cwd=self.workspace)
        git("push", "-q", "origin", "main", cwd=self.workspace)
        avant = git("for-each-ref", "--format=%(refname) %(objectname)", cwd=distant)
        self.branche("feat/exemple")
        self.assertEqual(self.retire("feat/exemple").returncode, 0)
        self.assertEqual(git("for-each-ref", "--format=%(refname) %(objectname)", cwd=distant), avant)
        self.assertEqual(git("config", "--get", "remote.origin.url", cwd=self.workspace), str(distant))

    def test_le_code_de_l_enveloppe_n_a_ni_force_ni_push(self):
        code = [l for l in (SOURCE / "worktree.sh").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        for ligne in code:
            self.assertIsNone(re.search(r"--force|\bpush\b|\bworktree\s+remove\b.*\s-f\b|\bworktree\s+prune\b|\bgc\b", ligne), ligne)
        self.assertTrue([l for l in code if re.search(r"worktree remove", l)], "le retrait du worktree n'est pas dans le code")

    # --- ce qui est refusé, dans l'ordre de D3 -------------------------------------------------------------------------------------------
    def test_le_nombre_d_arguments_est_exactement_un(self):
        self.branche("feat/exemple")
        avant = self.etat()
        for args in ((), ("feat/exemple", "en-trop"), ("", "x")):
            with self.subTest(args=args):
                r = self.retire(*args)
                self.refuse_retrait(r, 96, L96_ARG.format("branche"), avant, "feat/exemple")

    def test_noms_refuses_ou_branche_non_locale_code_96(self):
        self.branche("feat/exemple")
        git("tag", "feat/etiquette", "main", cwd=self.workspace)
        avant = self.etat()
        for nom in ("", "main", "main-x", "mainline", "-x", "--force", "HEAD", "@{-1}", "feat@{1}", "a..b", "x y", "a~1", "x/", ".cache", "a.lock", "x:y",
                    "absente", "feat/etiquette", "origin/main", "refs/heads/feat/exemple"):
            with self.subTest(nom=nom):
                r = self.retire(nom)
                self.refuse_retrait(r, 96, L96_ARG.format("branche"), avant, "feat/exemple")

    def test_fin_en_cours_code_95_rien_n_est_change(self):
        self.branche("feat/exemple")
        for pid in (os.getpid(), None):                          # un verrou dont le processus vit ; un verrou sans pid lisible (échec fermé)
            with self.subTest(pid=pid):
                dossier = self.verrou(pid)
                avant = self.etat()
                r = self.retire("feat/exemple")
                self.refuse_retrait(r, 95, L95.format("fin en cours"), avant, "feat/exemple")
                for f in dossier.iterdir():
                    f.unlink()
                dossier.rmdir()

    def test_worktree_non_propre_code_95(self):
        dossier = self.branche("feat/exemple")
        for modif in ("suivi", "non suivi"):
            with self.subTest(modif=modif):
                if modif == "suivi":
                    self.ecrire(dossier / "README.md", "modifié\n")
                else:
                    self.ecrire(dossier / "brouillon.txt", "en cours\n")
                avant = self.etat()
                r = self.retire("feat/exemple")
                self.refuse_retrait(r, 95, L95.format("worktree non propre"), avant, "feat/exemple")
                git("checkout", "--", "README.md", cwd=dossier) if modif == "suivi" else (dossier / "brouillon.txt").unlink()

    def test_fichier_non_suivi_vu_meme_quand_la_configuration_du_depot_le_cache_code_95(self):
        """Revue de C1, R3 : `status.showUntrackedFiles=no`, que la session peut écrire dans la configuration du dépôt, ne cache pas un fichier non suivi."""
        dossier = self.branche("feat/exemple")
        git("config", "status.showUntrackedFiles", "no", cwd=self.workspace)
        self.ecrire(dossier / "brouillon.txt", "en cours\n")
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("worktree non propre"), avant, "feat/exemple")

    def test_worktree_hors_du_dossier_des_worktrees_code_95(self):
        ailleurs = self.hors / "wt-ailleurs"
        git("worktree", "add", "-q", "-b", "feat/ailleurs", str(ailleurs), "main", cwd=self.workspace)
        avant = self.etat()
        r = self.retire("feat/ailleurs")
        self.refuse_retrait(r, 95, L95.format("worktree non propre"), avant, "feat/ailleurs")
        self.assertTrue(ailleurs.is_dir())

    def test_branche_ouverte_dans_l_espace_de_travail_code_95(self):
        git("checkout", "-q", "-b", "feat/ici", cwd=self.workspace)
        avant = self.etat()
        r = self.retire("feat/ici")
        self.refuse_retrait(r, 95, L95.format("worktree non propre"), avant, "feat/ici")

    def test_processus_dans_le_worktree_code_95(self):
        dossier = self.branche("feat/exemple")
        self.processus.append(subprocess.Popen(["sleep", "60"], cwd=str(dossier)))
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("processus actif dans le worktree"), avant, "feat/exemple")

    def test_processus_dans_un_sous_dossier_du_worktree_code_95(self):
        dossier = self.branche("feat/exemple")
        (dossier / "sous").mkdir()
        self.processus.append(subprocess.Popen(["sleep", "60"], cwd=str(dossier / "sous")))
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("processus actif dans le worktree"), avant, "feat/exemple")

    def test_un_processus_d_un_autre_worktree_ne_bloque_pas(self):
        self.branche("feat/exemple")
        autre = self.branche("feat/autre")
        self.processus.append(subprocess.Popen(["sleep", "60"], cwd=str(autre)))
        r = self.retire("feat/exemple")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_patch_non_verifie_code_95_quand_le_diff_est_vide(self):
        """Un sommet qui n'est pas dans main mais dont l'arbre est celui de main : le diff est vide, le patch ne se vérifie pas."""
        dossier = self.branche("feat/vide", commit=False)
        git("commit", "-q", "--allow-empty", "-m", "vide", cwd=dossier)
        avant = self.etat()
        r = self.retire("feat/vide")
        self.refuse_retrait(r, 95, L95.format("patch non vérifié"), avant, "feat/vide")           # le fichier non vérifié n'est pas laissé
        self.assertEqual(git("tag", "--list", "archive/*", cwd=self.workspace), "")                # aucune étiquette avant un patch vérifié

    def test_cle_patchs_absente_ou_mauvaise_code_97_quand_un_patch_est_necessaire(self):
        self.branche("feat/exemple")
        self.branche("feat/deja", commit=False)
        for conf in ({"patchs": None}, {"patchs": "relatif/patchs"}, {"patchs": self.base / "absent"}, {"patchs": self.base / "patchs-fichier"}):
            with self.subTest(conf=conf):
                self.ecrire(self.base / "patchs-fichier", "pas un dossier\n")
                self.ecrire_conf(**conf)
                self.releve()
                avant = self.etat()
                r = self.retire("feat/exemple")
                self.refuse_retrait(r, 97, L97.format("dossiers.conf"), avant, "feat/exemple")
        self.ecrire_conf(patchs=None)
        self.releve()
        r = self.retire("feat/deja")                                                     # déjà dans main : aucun patch, la clé n'est pas lue
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_DEJA_DANS_MAIN), r.stdout)

    # --- revue Opus de C1, B2 : le patch ne s'écrit ni à travers un lien, ni sur un fichier déjà là ; la clé patchs reste hors des dossiers où la session écrit ------
    def nom_du_patch(self, branche):
        return f"{branche.replace('/', '-')}-{git('rev-parse', branche, cwd=self.workspace)[:12]}.patch"

    def test_un_lien_pose_d_avance_au_nom_du_patch_n_est_jamais_suivi_code_95(self):
        self.branche("feat/exemple")
        cible = self.base / "cible-du-lien.txt"
        self.ecrire(cible, "intact\n")
        (self.patchs / self.nom_du_patch("feat/exemple")).symlink_to(cible)
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("patch non vérifié"), avant, "feat/exemple")
        self.assertEqual(cible.read_text(encoding="utf-8"), "intact\n")                  # le diff n'a pas été écrit à travers le lien
        self.assertTrue((self.patchs / self.nom_du_patch("feat/exemple")).is_symlink())
        self.assertEqual(git("tag", "--list", "archive/*", cwd=self.workspace), "")

    def test_un_lien_sans_cible_pose_d_avance_n_est_jamais_suivi_code_95(self):
        self.branche("feat/exemple")
        cible = self.base / "cible-absente.txt"
        (self.patchs / self.nom_du_patch("feat/exemple")).symlink_to(cible)
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("patch non vérifié"), avant, "feat/exemple")
        self.assertFalse(cible.exists())                                                 # rien n'a été créé à l'autre bout du lien

    def test_un_fichier_deja_au_nom_du_patch_n_est_pas_ecrase_code_95(self):
        self.branche("feat/exemple")
        patch = self.patchs / self.nom_du_patch("feat/exemple")
        self.ecrire(patch, "posé d'avance\n")
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("patch non vérifié"), avant, "feat/exemple")
        self.assertEqual(patch.read_text(encoding="utf-8"), "posé d'avance\n")

    def test_cle_patchs_sous_un_dossier_ou_la_session_ecrit_code_97(self):
        self.branche("feat/exemple")
        (self.base / "brouillons").mkdir()
        for dossier in (self.etapes, self.worktrees, self.workspace, self.scratch.parent, self.base / "brouillons"):
            for sous in ("", "patchs"):
                with self.subTest(dossier=dossier.name, sous=sous):
                    cible = dossier / sous if sous else dossier
                    cible.mkdir(exist_ok=True)
                    self.ecrire_conf(patchs=cible)
                    self.releve()
                    avant = self.etat(avec_patchs=False)
                    r = self.retire("feat/exemple")
                    self.refuse_retrait(r, 97, L97_PATCHS, avant, "feat/exemple", avec_patchs=False)
                    self.assertEqual(sorted(p.name for p in cible.iterdir() if p.suffix == ".patch"), [])
        lien = self.base / "lien-vers-etapes"                                              # un lien qui mène sous un de ces dossiers est refusé de même
        lien.symlink_to(self.etapes)
        self.ecrire_conf(patchs=lien)
        self.releve()
        r = self.retire("feat/exemple")
        self.assertEqual((r.returncode, r.stderr.strip()), (97, L97_PATCHS), r.stdout)

    def test_cle_patchs_sous_le_cache_uv_code_97(self):
        # Seconde revue de C1, R9 : cache_uv, où le bac à sable laisse la session écrire, est refusé de même.
        self.branche("feat/exemple")
        self.cache_uv.mkdir(parents=True, exist_ok=True)
        for dossier in (self.cache_uv,):
            for sous in ("", "patchs"):
                with self.subTest(dossier=dossier.name, sous=sous):
                    cible = dossier / sous if sous else dossier
                    cible.mkdir(exist_ok=True)
                    self.ecrire_conf(patchs=cible)
                    self.releve()
                    avant = self.etat(avec_patchs=False)
                    r = self.retire("feat/exemple")
                    self.refuse_retrait(r, 97, L97_PATCHS, avant, "feat/exemple", avec_patchs=False)
                    self.assertEqual(sorted(p.name for p in cible.iterdir() if p.suffix == ".patch"), [])

    def test_cle_patchs_voisine_d_un_dossier_de_la_session_est_acceptee(self):
        self.branche("feat/exemple")
        voisin = self.base / "etapes-patchs"                                               # voisin de etapes, pas dessous
        voisin.mkdir()
        self.ecrire_conf(patchs=voisin)
        self.releve()
        r = self.retire("feat/exemple")
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_PATCH), r.stdout)
        self.assertEqual(len(list(voisin.glob("*.patch"))), 1)

    def test_etiquette_archive_sur_un_autre_sommet_code_95(self):
        dossier = self.branche("feat/exemple")
        git("tag", "archive/feat/exemple", "main", cwd=self.workspace)
        avant = self.etat(avec_patchs=False)
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("étiquette archive sur un autre sommet"), avant, "feat/exemple", avec_patchs=False)
        self.assertTrue(dossier.is_dir())

    def test_etiquette_impossible_a_poser_code_95_et_la_branche_reste(self):
        dossier = self.branche("feat/exemple")
        git("tag", "archive/feat", "main", cwd=self.workspace)                           # archive/feat/exemple ne peut plus exister
        avant = self.etat(avec_patchs=False)
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 95, L95.format("étiquette archive absente"), avant, "feat/exemple", avec_patchs=False)
        self.assertTrue(dossier.is_dir())

    def test_le_code_de_git_est_rendu_quand_le_retrait_du_worktree_echoue_et_la_branche_reste(self):
        dossier = self.branche("feat/exemple")
        git("worktree", "lock", str(dossier), cwd=self.workspace)                        # git refuse de retirer un worktree verrouillé sans --force
        r = self.retire("feat/exemple")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn(r.returncode, (95, 96, 97), r.stderr)
        self.assertNotIn("feat/exemple", r.stdout)
        self.assertTrue(dossier.is_dir())
        self.assertNotEqual(git("branch", "--list", "feat/exemple", cwd=self.workspace), "")      # la branche n'est supprimée qu'après le retrait du worktree
        self.assertEqual(git("rev-parse", "refs/tags/archive/feat/exemple", cwd=self.workspace), git("rev-parse", "feat/exemple", cwd=self.workspace))

    def test_empreinte_controlee_avant_tout(self):
        self.branche("feat/exemple")
        (self.figes / "dossiers.conf").write_text((self.figes / "dossiers.conf").read_text(encoding="utf-8") + "# modifié\n", encoding="utf-8")
        avant = self.etat()
        r = self.retire("feat/exemple")
        self.refuse_retrait(r, 97, L97.format("dossiers.conf"), avant, "feat/exemple")

    def test_les_variables_git_de_la_session_ne_passent_pas(self):
        self.branche("feat/exemple")
        autre = self.base / "autre-depot"
        autre.mkdir()
        git("init", "-q", cwd=autre)
        r = self.retire("feat/exemple", env={"GIT_DIR": str(autre / ".git"), "GIT_WORK_TREE": str(autre), "GIT_INDEX_FILE": str(autre / "idx")})
        self.assertEqual((r.returncode, r.stderr.strip()), (0, RETRAIT_PATCH), r.stderr)
        self.assertEqual(git("branch", "--list", "feat/exemple", cwd=self.workspace), "")


if __name__ == "__main__":
    unittest.main()
