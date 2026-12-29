"""
Change test-strategy-slow-suites-split (D5.2, D5.3) : Classes du socle des enveloppes figées déplacées de test_outils_figes.py (empreintes, sous-commandes, ci_local up et build, environnement fermé, script de copie), textes inchangés.
Le socle (constantes, doublures, `Dossier`, `git`) reste dans tests/outils_figes/test_outils_figes.py, importé ici.

    uv run python -m unittest discover -s tests/outils_figes_environnement -v
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_outils_figes.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
from test_outils_figes import (  # noqa: E402
    RACINE, SOURCE, SANS_SOURCE_GEREE, L97, L96_SOUS, L96_ARG, ENV_FERME, ENV_GH_EN_PLUS, CLES_CONF, AJOUTES_PAR_LES_INTERPRETEURS, sha, liste_figee, Dossier, L95_UP, TeteSurMain, L95_BUILD, git,
)
import sandbox_config  # noqa: E402


class Empreintes(Dossier):
    def test_relevé_egal_l_outil_est_lance(self):
        r = self.lance("ci_local.sh", "places", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.args_ci()[1:], ["places", "--json"])

    def test_chaque_enveloppe_refuse_un_fichier_different(self):
        casse = {"ci_local.sh": ("copie/tools/finish_lock.py", ("run",)),
                 "gh_issue.sh": ("copie/tools/gh_issue.py", ("list",)),
                 "flow_views.sh": ("copie/tools/db.py", ("show", "v_team_status")),
                 "worktree.sh": ("dossiers.conf", ("add", "feat/x", "main"))}
        for enveloppe, (nom, args) in casse.items():
            with self.subTest(enveloppe=enveloppe):
                chemin = self.figes / nom
                avant = chemin.read_text(encoding="utf-8")
                chemin.write_text(avant + "# modifié\n", encoding="utf-8")
                r = self.lance(enveloppe, *args)
                self.refuse(r, 97, L97.format(nom))
                chemin.write_text(avant, encoding="utf-8")

    def test_la_bibliotheque_commune_est_aussi_relevee(self):
        for enveloppe, args in (("ci_local.sh", ("places",)), ("gh_issue.sh", ("list",)), ("flow_views.sh", ("show", "v")),
                                ("worktree.sh", ("add", "x", "main"))):
            with self.subTest(enveloppe=enveloppe):
                chemin = self.figes / "enveloppe.sh"
                avant = chemin.read_text(encoding="utf-8")
                chemin.write_text(avant + "\n# modifié\n", encoding="utf-8")
                self.refuse(self.lance(enveloppe, *args), 97, L97.format("enveloppe.sh"))
                chemin.write_text(avant, encoding="utf-8")

    def test_relevé_absent_code_97(self):
        (self.figes / "empreintes.sha256").unlink()
        self.refuse(self.lance("gh_issue.sh", "list"), 97, L97.format("empreintes.sha256"))

    def test_relevé_mal_forme_code_97(self):
        for contenu in ("pas un relevé\n", "abc  ci_local.sh\n", f"{'0' * 64} ci_local.sh\n", f"{'0' * 64}  ../x\n"):
            with self.subTest(contenu=contenu):
                self.ecrire(self.figes / "empreintes.sha256", contenu)
                self.refuse(self.lance("ci_local.sh", "places"), 97, L97.format("empreintes.sha256"))

    def test_fichier_figé_absent_du_dossier_code_97(self):
        (self.figes / "copie" / "tools" / "db.py").unlink()
        self.refuse(self.lance("flow_views.sh", "show", "v"), 97, L97.format("copie/tools/db.py"))

    def test_fichier_figé_qui_est_un_lien_code_97(self):
        cible = self.hors / "db.py"
        self.ecrire(cible, "# doublure\n")
        chemin = self.figes / "copie" / "tools" / "db.py"
        chemin.unlink()
        chemin.symlink_to(cible)
        self.refuse(self.lance("flow_views.sh", "show", "v"), 97, L97.format("copie/tools/db.py"))

    def test_un_fichier_necessaire_absent_du_relevé_code_97(self):
        lignes = (self.figes / "empreintes.sha256").read_text(encoding="utf-8").splitlines()
        self.ecrire(self.figes / "empreintes.sha256", "\n".join(l for l in lignes if not l.endswith("copie/tools/messages.py")) + "\n")
        self.refuse(self.lance("flow_views.sh", "show", "v"), 97, L97.format("copie/tools/messages.py"))

    def test_dossiers_conf_modifie_ou_absent_code_97(self):
        self.ecrire_conf(worktrees="/ailleurs")        # modifié sans réécrire le relevé
        self.refuse(self.lance("ci_local.sh", "places"), 97, L97.format("dossiers.conf"))
        self.releve()
        self.ecrire_conf(worktrees="relatif")           # relevé à jour, mais valeur non absolue : refus à la lecture de la clé
        self.releve()
        r = self.lance("ci_local.sh", "run", "--travail", "--worktree", str(self.worktree()))
        self.assertEqual((r.returncode, r.stderr.strip()), (97, L97.format("dossiers.conf")))

    def test_le_calcul_de_l_empreinte_ignore_l_environnement_de_la_session(self):
        """B6 : un vrai fichier BASH_ENV, PERL5OPT (un module qui note son passage) et une fonction exportée qui remplace shasum. Rien ne doit passer par le
        calcul de l'empreinte : aucun marqueur de Perl ni de la fonction, et le fichier BASH_ENV n'est lu que par l'interpréteur de l'enveloppe elle-même
        (son marqueur porte le nom du script qui le charge : aucun autre script, donc aucun programme lancé par l'enveloppe, ne l'a chargé)."""
        marques = self.base / "marqueurs"
        marques.mkdir()
        bash_env = self.base / "bash_env.sh"
        bash_env.write_text(f'echo "bash_env:$PPID" >> "{marques}/bash_env.txt"\n', encoding="utf-8")   # R-20261111-13 : lecteur reconnu par $PPID (ce test), pas par $0 (fixé après la lecture, variable selon la version de bash)
        modules = self.base / "perl"
        modules.mkdir()
        (modules / "marqueur.pm").write_text(f'package marqueur;\nopen(my $f, ">>", "{marques}/perl.txt");\nprint $f "perl\\n";\nclose($f);\n1;\n', encoding="utf-8")
        fonction = f'() {{ echo fonction >> "{marques}/fonction.txt"; command shasum "$@"; }}'
        session = {"BASH_ENV": str(bash_env), "PERL5OPT": f"-I{modules} -Mmarqueur", "BASH_FUNC_shasum%%": fonction, "shasum": fonction}
        for enveloppe, args in (("ci_local.sh", ("places",)), ("gh_issue.sh", ("list",)), ("flow_views.sh", ("show", "v")), ("worktree.sh", ("remove",))):
            with self.subTest(enveloppe=enveloppe):
                r = self.lance(enveloppe, *args, env=session)
                self.assertIn(r.returncode, (0, 96), r.stderr)                    # le relevé est passé (sinon 97)
                self.assertFalse((marques / "perl.txt").exists(), "PERL5OPT a atteint le calcul de l'empreinte")
                self.assertFalse((marques / "fonction.txt").exists(), "la fonction exportée a remplacé shasum")
                propre = marques / "bash_env.txt"
                lignes = set(propre.read_text(encoding="utf-8").splitlines()) if propre.exists() else set()
                self.assertLessEqual(lignes, {f"bash_env:{os.getpid()}"})
                lecteurs = propre.read_text(encoding="utf-8").splitlines() if propre.exists() else []
                self.assertEqual(lecteurs, [f"bash_env:{os.getpid()}"], "R-20261111-23 : BASH_ENV lu exactement une fois par lancement")
                propre.unlink(missing_ok=True)

    def test_apres_la_relance_videe_aucun_enfant_ne_voit_bash_env_env_ni_fonction_exportee(self):
        """R-20261111-15 (2) : l'enveloppe se relance sous `env -i` avec --noprofile --norc. Le fichier BASH_ENV n'est lu que par le premier bash (son
        parent est ce test : $PPID) ; aucun enfant n'en reçoit ni la variable, ni ENV, ni une fonction exportée."""
        marques = self.base / "marqueurs"
        marques.mkdir()
        bash_env = self.base / "bash_env.sh"
        bash_env.write_text(f'echo "$PPID" >> "{marques}/bash_env.txt"\n', encoding="utf-8")
        fonction = '() { echo fonction; }'
        session = {"BASH_ENV": str(bash_env), "ENV": str(bash_env), "BASH_FUNC_cut%%": fonction, "BASH_FUNC_dirname%%": fonction, "cut": fonction}
        suivi = marques / "bash_env.txt"
        for enveloppe, args in (("gh_issue.sh", ("list",)), ("flow_views.sh", ("show", "v")), ("ci_local.sh", ("places",))):
            suivi.unlink(missing_ok=True)   # R-20261111-23 : remis à zéro entre deux lancements, exactement une ligne par lancement
            self.assertEqual(self.lance(enveloppe, *args, env=session).returncode, 0)
            self.assertEqual(suivi.read_text(encoding="utf-8").splitlines() if suivi.exists() else [], [str(os.getpid())], enveloppe)
        env_ci = dict(l.split("=", 1) for l in (self.aux / "trace-ci-env.txt").read_text(encoding="utf-8").splitlines() if "=" in l)
        for nom, env in (("gh", self.trace("gh")["env"]), ("flow", self.trace("flow")["env"]), ("ci", env_ci)):
            with self.subTest(outil=nom):
                self.assertEqual([c for c in env if c in ("BASH_ENV", "ENV") or c.startswith("BASH_FUNC_")], [])
        lignes = set((marques / "bash_env.txt").read_text(encoding="utf-8").splitlines()) if (marques / "bash_env.txt").exists() else set()
        self.assertLessEqual(lignes, {str(os.getpid())})

    def test_une_fonction_exportee_dirname_n_atteint_pas_l_enveloppe_relancee(self):
        """R-20261111-23 : `dirname` remplacé par une fonction exportée qui note son passage et rendrait un faux chemin : le code de retour est celui d'un
        lancement sans fonction, et la fonction n'a jamais tourné (elle n'atteint pas l'enveloppe relancée)."""
        marques = self.base / "marqueurs"
        marques.mkdir()
        sortie = self.scratch / "lecture-dirname.json"   # `list --sortie <fichier sous le scratchpad>` : le cas où l'enveloppe appelle fige_sous, donc dirname
        sans = self.lance("gh_issue.sh", "list", "--sortie", str(sortie)).returncode
        self.assertEqual(sans, 0)
        self.assertTrue(sortie.exists(), "le lancement sans fonction a tourné jusqu'à fige_sous")
        sortie.unlink()
        fonction = f'() {{ echo fonction >> "{marques}/dirname.txt"; echo /inexistant; }}'
        r = self.lance("gh_issue.sh", "list", "--sortie", str(sortie), env={"BASH_FUNC_dirname%%": fonction, "dirname": fonction})
        self.assertEqual(r.returncode, sans, r.stderr)
        self.assertTrue(sortie.exists(), "fige_sous a tourné avec le vrai dirname : la doublure a écrit le fichier de --sortie")
        self.assertFalse((marques / "dirname.txt").exists(), "la fonction exportée a remplacé dirname")

    def test_une_fonction_exportee_cut_ne_masque_pas_un_fichier_modifie_code_97(self):
        """R-20261111-15 (3) : un fichier figé modifié et une fonction exportée `cut` qui rend l'empreinte attendue (celle du fichier d'origine) : le code
        reste 97. Sans la relance vidée, la fonction remplace `cut` dans le tube du calcul de l'empreinte et le contournement réussit."""
        hashes = self.base / "hashes"
        hashes.mkdir()
        for chemin in self.figes.rglob("*"):
            if chemin.is_file() and chemin.name != "empreintes.sha256":
                (hashes / str(chemin).replace("/", "_")).write_text(sha(chemin) + "\n", encoding="utf-8")
        cible = self.figes / "copie" / "tools" / "gh_issue.py"
        cible.write_text(cible.read_text(encoding="utf-8") + "# modifié\n", encoding="utf-8")
        fonction = rf'() {{ local h f; read -r h f; command cat "{hashes}/${{f//\//_}}"; }}'
        r = self.lance("gh_issue.sh", "list", env={"BASH_FUNC_cut%%": fonction, "cut": fonction})
        self.refuse(r, 97, L97.format("copie/tools/gh_issue.py"))

    def test_aucun_effet_avant_la_verification(self):
        (self.figes / "empreintes.sha256").unlink()
        self.lance("gh_issue.sh", "new-idea", "--title", "T", "--body-file", str(self.scratch / "x.md"))
        self.rien_lance()


class SousCommandes(Dossier):
    def test_ci_local_ne_permet_que_run_et_places(self):
        # Réécriture de ce cas (tâche 1.2 de session-gestures-transfer ; R-20261112-42 : application littérale d'une décision déjà prise, aucune assertion retirée ni affaiblie ;
        # R-20261118-05 (1) et (5), R-20261118-12, R-20261118-03 (1)) : `up` est admise (seule, sur main : classe CiLocalUp) ; elle n'est plus refusée comme sous-commande. Les autres
        # sous-commandes, `build` comprise, restent refusées telles quelles ; le nom de ce cas reste celui d'origine (précédent : test_worktree_ne_permet_que_add).
        # Levées du point 10 (R-20261130-31, D1) : `build` est admise (classe CiLocalBuild) ; elle est retirée de cette liste (assertion modifiée, déclarée : elle y était refusée 96).
        for sous in ("cle", "--help", "", "x; rm", "Build", "build;x"):
            with self.subTest(sous=sous):
                attendu = L96_SOUS.format(sous if re.fullmatch(r"[A-Za-z0-9-]+", sous) else "?")
                self.refuse(self.lance("ci_local.sh", *([sous] if sous else [])), 96, attendu)
        for sous in ("run", "places"):
            self.assertEqual(self.lance("ci_local.sh", sous).returncode, 0)

    def test_flow_views_ne_permet_que_show(self):
        for sous in ("list", "version-share", "masked-cells", "team-ids-check"):
            with self.subTest(sous=sous):
                self.refuse(self.lance("flow_views.sh", sous), 96, L96_SOUS.format(sous))
        self.assertEqual(self.lance("flow_views.sh", "show", "v_team_status", "--min-cell", "7").returncode, 0)
        self.assertEqual(self.trace("flow")["argv"], ["show", "v_team_status", "--min-cell", "7"])

    def test_gh_issue_ne_permet_que_les_sous_commandes_de_l_outil(self):
        for sous in ("bogus", "api", "delete-issue", ""):
            with self.subTest(sous=sous):
                attendu = L96_SOUS.format(sous if sous else "?")
                self.refuse(self.lance("gh_issue.sh", *([sous] if sous else [])), 96, attendu)
        for sous in ("view", "list", "status", "sub-issues"):
            self.assertEqual(self.lance("gh_issue.sh", sous).returncode, 0, sous)

    def test_la_liste_de_l_enveloppe_est_celle_du_parseur_de_l_outil(self):
        """Source : le parseur de tools/gh_issue.py ; un écart (sous-commande ajoutée ou retirée d'un seul côté) fait échouer ce test."""
        import argparse
        import gh_issue
        actions = [a for a in gh_issue.build_parser()._actions if isinstance(a, argparse._SubParsersAction)]
        parseur = set(actions[0].choices)
        texte = (SOURCE / "gh_issue.sh").read_text(encoding="utf-8")
        m = re.search(r'^SOUS_COMMANDES="(.*?)"$', texte, re.M | re.S)
        self.assertIsNotNone(m)
        enveloppe = set(m.group(1).replace("\\\n", " ").split())
        self.assertEqual(enveloppe, parseur)
        self.assertLessEqual({"view", "list"}, parseur)

    def test_worktree_ne_permet_que_add(self):
        # R-20261118-05 (1) et (4), R-20261112-42 (application littérale d'une décision) : `remove <branche>` est admise (tâche 1.3 de session-gestures-transfer) ; elle n'est plus
        # refusée comme sous-commande, elle l'est par ses arguments (96, « argument refusé : branche »). Les autres sous-commandes restent refusées telles quelles.
        for sous in ("list", "prune", ""):
            with self.subTest(sous=sous):
                attendu = L96_SOUS.format(sous if sous else "?")
                self.refuse(self.lance("worktree.sh", *([sous] if sous else [])), 96, attendu)
        self.refuse(self.lance("worktree.sh", "remove"), 96, L96_ARG.format("branche"))


class CiLocalUp(TeteSurMain):
    """Tâche 1.2 de session-gestures-transfer (design D1, « Exit codes and messages » ; R-20261118-03 (1), R-20261118-05 (1) et (5), R-20261118-12) : `ci_local.sh up` admise par l'enveloppe,
    seule, depuis l'espace de travail, sur main : 96 avec tout argument (`--worktree` compris), 95 hors de main ; `build` reste refusée (96, classe SousCommandes). L'enveloppe ne passe
    aucune variable ni aucun argument destiné à lever le refus du script (le 61 est levé par le chemin résolu du script, tâche 1.2a). La branche de l'espace de travail est lue dans
    .git/HEAD sans lancer git : un .git qui ne porte qu'un fichier HEAD suffit. Remplace : rien. Retrait : avec le bac à sable."""

    def test_up_seule_sur_main_lance_la_copie_figee_dans_le_espace_de_travail(self):
        for cwd in (None, self.hors, self.worktree()):
            with self.subTest(cwd=str(cwd)):
                r = self.lance("ci_local.sh", "up", cwd=cwd)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.args_ci(), [str(self.workspace.resolve()), "up"])      # le dossier courant de la session ne décide de rien ; aucun autre argument

    def test_tout_argument_hors_un_nom_de_branche_est_refuse_code_96_et_rien_n_est_lance(self):
        # Levées du point 10 (R-20261130-31, D1) : un nom de branche valide est admis (test suivant) ; (« feat-secret-xyz »,) et (« main »,) quittent cette liste (assertions modifiées, déclarées) ;
        # les autres formes restent refusées, et s'y ajoutent les noms qui seraient une option ou un chemin.
        wt = self.worktree()
        for args in (("--worktree", str(wt)), (f"--worktree={wt}",), ("--colima-seulement",), ("--",), ("",), ("main", "autre"), ("-n",), ("--index",), ("-feat",), (".feat",), ("/feat",), ("feat/",),
                     ("feat/../x",), ("feat//x",), ("feat x",), ("feat;x",), ("feat$x",), ("feat*",), ("feat\nx",), ("feat'x",), ("é",), ("feat", "--worktree", str(wt)), ("feat", ""), (str(wt),)):
            with self.subTest(args=args):
                self.refuse(self.lance("ci_local.sh", "up", *args), 96, L96_ARG.format("up"), secrets=[a for a in args if len(a) > 8])

    def test_up_avec_un_nom_de_branche_lance_la_copie_figee_dans_le_espace_de_travail(self):
        """Levées du point 10 (R-20261130-31, D1) : `up <branche>` construit au besoin l'image de la clé de cette branche ; l'enveloppe passe le nom tel quel, sans autre argument."""
        for branche in ("feat/x", "chore/levees-point-10", "main", "fix/a.b_c-1", "x"):
            for cwd in (None, self.hors, self.worktree()):
                with self.subTest(branche=branche, cwd=str(cwd)):
                    r = self.lance("ci_local.sh", "up", branche, cwd=cwd)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertEqual(self.args_ci(), [str(self.workspace.resolve()), "up", branche])     # le dossier courant de la session ne décide de rien

    def test_up_avec_une_branche_hors_de_main_code_95(self):
        self.tete("ref: refs/heads/autre\n")
        self.refuse(self.lance("ci_local.sh", "up", "feat/x"), 95, L95_UP)

    def test_hors_de_main_code_95_et_rien_n_est_lance(self):
        for texte in ("ref: refs/heads/autre\n", "ref: refs/heads/main-bis\n", "ref: refs/heads/feat/main\n", "0123456789abcdef0123456789abcdef01234567\n", "", "ref: refs/heads/main \n",
                      "ref: refs/heads/MAIN\n", "ref: refs/remotes/origin/main\n"):
            with self.subTest(tete=texte):
                self.tete(texte)
                self.refuse(self.lance("ci_local.sh", "up"), 95, L95_UP)

    def test_pas_de_dossier_git_lisible_code_95(self):
        (self.workspace / ".git" / "HEAD").unlink()
        self.refuse(self.lance("ci_local.sh", "up"), 95, L95_UP)
        (self.workspace / ".git").rmdir()
        self.refuse(self.lance("ci_local.sh", "up"), 95, L95_UP)
        self.ecrire(self.workspace / ".git", "gitdir: ailleurs\n")              # un worktree lié (fichier .git) n'est pas l'espace de travail principal
        self.refuse(self.lance("ci_local.sh", "up"), 95, L95_UP)

    def test_une_tete_qui_est_un_lien_est_refusee_code_95(self):
        (self.workspace / ".git" / "HEAD").unlink()
        autre = self.base / "tete-ailleurs"
        self.ecrire(autre, "ref: refs/heads/main\n")
        (self.workspace / ".git" / "HEAD").symlink_to(autre)
        self.refuse(self.lance("ci_local.sh", "up"), 95, L95_UP)

    def test_les_arguments_sont_controles_avant_la_branche(self):
        # Levées du point 10 : « up main » est un nom de branche valide (95 hors de main) ; l'ordre « arguments, puis branche » se montre avec deux arguments (assertion modifiée, déclarée)
        self.tete("ref: refs/heads/autre\n")
        self.refuse(self.lance("ci_local.sh", "up", "main", "autre"), 96, L96_ARG.format("up"))
        self.refuse(self.lance("ci_local.sh", "up", "--colima-seulement"), 96, L96_ARG.format("up"))

    def test_l_environnement_de_la_session_ne_passe_pas_et_aucun_argument_ne_leve_le_refus_du_script(self):
        r = self.lance("ci_local.sh", "up", env={"CLAUDECODE": "1", "CI_LOCAL_COLIMA_PROFIL": "/x", "CI_LOCAL_DOCKER": "/x", "CI_LOCAL_COLIMA": "/x", "FINISH_LOCK_TOKEN": "t",
                                                  "BASH_ENV": "/x", "FIGE_RELANCE": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        cles = {l.split("=", 1)[0] for l in (self.aux / "trace-ci-env.txt").read_text(encoding="utf-8").splitlines() if "=" in l}
        self.assertLessEqual(cles - AJOUTES_PAR_LES_INTERPRETEURS, ENV_FERME)
        for interdite in ("CLAUDECODE", "CI_LOCAL_COLIMA_PROFIL", "CI_LOCAL_DOCKER", "CI_LOCAL_COLIMA", "FINISH_LOCK_TOKEN", "BASH_ENV", "FIGE_RELANCE"):
            self.assertNotIn(interdite, cles)
        self.assertEqual(self.args_ci()[1:], ["up"])

    def test_une_copie_modifiee_code_97_rien_n_est_lance(self):
        cible = self.figes / "copie" / "tools" / "ci_local.sh"
        cible.write_text(cible.read_text(encoding="utf-8") + "# modifié\n", encoding="utf-8")
        self.refuse(self.lance("ci_local.sh", "up"), 97, L97.format("copie/tools/ci_local.sh"))


class CiLocalBuild(TeteSurMain):
    """Levées du point 10 (R-20261130-31, D1) : `ci_local.sh build` admise par l'enveloppe, seule, sans aucun argument, depuis l'espace de travail sur main ; 96 avec tout argument,
    95 hors de main. Remplace : `build` refusée comme sous-commande (96), dont le test était `test_build_reste_refusee_comme_sous_commande` (retiré avec elle). Retrait : avec le bac à sable."""

    def test_build_seule_sur_main_lance_la_copie_figee_dans_le_espace_de_travail(self):
        for cwd in (None, self.hors, self.worktree()):
            with self.subTest(cwd=str(cwd)):
                r = self.lance("ci_local.sh", "build", cwd=cwd)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.args_ci(), [str(self.workspace.resolve()), "build"])

    def test_tout_argument_de_build_est_refuse_code_96(self):
        wt = self.worktree()
        for args in (("main",), ("feat/x",), ("up",), ("--worktree", str(wt)), (f"--worktree={wt}",), ("--",), ("",), ("-n",)):
            with self.subTest(args=args):
                self.refuse(self.lance("ci_local.sh", "build", *args), 96, L96_ARG.format("build"), secrets=[a for a in args if len(a) > 8])

    def test_hors_de_main_code_95(self):
        for texte in ("ref: refs/heads/autre\n", "0123456789abcdef0123456789abcdef01234567\n", "", "ref: refs/heads/main \n"):
            with self.subTest(tete=texte):
                self.tete(texte)
                self.refuse(self.lance("ci_local.sh", "build"), 95, L95_BUILD)

    def test_pas_de_dossier_git_lisible_code_95(self):
        (self.workspace / ".git" / "HEAD").unlink()
        self.refuse(self.lance("ci_local.sh", "build"), 95, L95_BUILD)

    def test_l_environnement_de_la_session_ne_passe_pas(self):
        r = self.lance("ci_local.sh", "build", env={"CLAUDECODE": "1", "CI_LOCAL_DOCKER": "/x", "FINISH_LOCK_TOKEN": "t", "BASH_ENV": "/x", "FIGE_RELANCE": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        cles = {l.split("=", 1)[0] for l in (self.aux / "trace-ci-env.txt").read_text(encoding="utf-8").splitlines() if "=" in l}
        for interdite in ("CLAUDECODE", "CI_LOCAL_DOCKER", "FINISH_LOCK_TOKEN", "BASH_ENV", "FIGE_RELANCE"):
            self.assertNotIn(interdite, cles)
        self.assertEqual(self.args_ci()[1:], ["build"])

    def test_une_copie_modifiee_code_97_rien_n_est_lance(self):
        cible = self.figes / "copie" / "tools" / "ci_local.sh"
        cible.write_text(cible.read_text(encoding="utf-8") + "# modifié\n", encoding="utf-8")
        self.refuse(self.lance("ci_local.sh", "build"), 97, L97.format("copie/tools/ci_local.sh"))


class Environnement(Dossier):
    SESSION = {"PMZILLA_GH": "/bin/false", "FINISH_LOCK_TOKEN": "jeton", "CI_LOCAL_DOCKER": "faux-docker", "GH_TOKEN": "secret-session",
               "GIT_DIR": "/inexistant", "GIT_WORK_TREE": "/inexistant", "PMZILLA_LAB_DATA": "/session/donnees", "PMZILLA_LAB_WORKSPACE": "/session/ws",
               "PMZILLA_LAB_SENSITIVE_NAMES": "/session/noms", "UV_OFFLINE": "0", "HOME": "/session/maison", "BASH_ENV": "/session/bashenv",
               "ENV": "/session/env", "CDPATH": "/session", "LD_PRELOAD": "/session/lib", "FOO": "bar", "PYTHONPATH": "/session/py"}

    def verifie(self, env, en_plus=()):
        attendu = {"HOME": str(self.maison), "UV_OFFLINE": "1", "UV_NO_CONFIG": "1", "UV_CACHE_DIR": str(self.cache_uv), "UV_PYTHON": sys.executable,
                   "GH_PROMPT_DISABLED": "1", "GIT_TERMINAL_PROMPT": "0", "PMZILLA_LAB_WORKSPACE": str(self.workspace),
                   "PMZILLA_LAB_DATA": str(self.donnees), "PMZILLA_LAB_SENSITIVE_NAMES": str(self.noms), "LANG": "en_US.UTF-8",
                   "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": str(self.crochets),
                   "GIT_CONFIG_KEY_1": "core.fsmonitor", "GIT_CONFIG_VALUE_1": "false"}
        for cle, valeur in attendu.items():
            self.assertEqual(env.get(cle), valeur, cle)
        self.assertTrue(env["PATH"].startswith(f"{self.maison}/.local/bin:"))
        self.assertEqual(set(env) - ENV_FERME - set(en_plus) - AJOUTES_PAR_LES_INTERPRETEURS, set())
        for cle in set(self.SESSION) - ENV_FERME:
            self.assertNotIn(cle, env)
        self.assertNotIn("secret-session", json.dumps(env))

    def test_les_variables_de_la_session_sont_ignorees(self):
        for enveloppe, args, trace, en_plus in (("gh_issue.sh", ("list",), "gh", ENV_GH_EN_PLUS), ("flow_views.sh", ("show", "v"), "flow", ())):
            with self.subTest(enveloppe=enveloppe):
                self.assertEqual(self.lance(enveloppe, *args, env=self.SESSION).returncode, 0)
                self.verifie(self.trace(trace)["env"], en_plus)
        self.assertEqual(self.lance("ci_local.sh", "places", env=self.SESSION).returncode, 0)
        env = dict(l.split("=", 1) for l in (self.aux / "trace-ci-env.txt").read_text(encoding="utf-8").splitlines() if "=" in l)
        self.verifie(env)

    def test_la_valeur_de_la_session_pour_cf_user_text_encoding_ne_passe_jamais(self):
        """R-20261111-13 : sous macOS, CoreFoundation pose __CF_USER_TEXT_ENCODING dans l'interpréteur lancé (elle est donc admise, voir
        AJOUTES_PAR_LES_INTERPRETEURS), mais la valeur de la session ne doit jamais atteindre l'outil : une valeur repérable posée par la session
        n'est jamais celle que l'outil trace. Sur les autres plateformes la variable est absente de l'environnement de l'outil."""
        repere = "0xDEAD:0xBEEF:0x42"
        session = {"__CF_USER_TEXT_ENCODING": repere}
        self.assertEqual(self.lance("gh_issue.sh", "list", env=session).returncode, 0)
        self.assertEqual(self.lance("flow_views.sh", "show", "v", env=session).returncode, 0)
        self.assertEqual(self.lance("ci_local.sh", "places", env=session).returncode, 0)
        env_ci = dict(l.split("=", 1) for l in (self.aux / "trace-ci-env.txt").read_text(encoding="utf-8").splitlines() if "=" in l)
        for nom, env in (("gh", self.trace("gh")["env"]), ("flow", self.trace("flow")["env"]), ("ci", env_ci)):
            with self.subTest(outil=nom):
                self.assertNotEqual(env.get("__CF_USER_TEXT_ENCODING"), repere)
                self.assertNotIn(repere, json.dumps(env))

    def test_cf_user_text_encoding_est_admise_seulement_sous_darwin(self):
        self.assertEqual("__CF_USER_TEXT_ENCODING" in AJOUTES_PAR_LES_INTERPRETEURS, sys.platform == "darwin")

    def test_les_variables_propres_a_l_outil_de_file_sont_ignorees_quand_la_session_les_pose(self):
        """B4 et B5 : la racine et les dossiers permis viennent de dossiers.conf et du dossier courant contrôlé, jamais de la session."""
        session = {"PMZILLA_GH_ISSUE_RACINE": str(self.hors), "PMZILLA_GH_ISSUE_BASES_LECTURE": str(self.hors), "PMZILLA_GH_ISSUE_BASES_SORTIE": str(self.hors)}
        self.assertEqual(self.lance("gh_issue.sh", "list", env=session).returncode, 0)
        env = self.trace("gh")["env"]
        self.assertEqual(env["PMZILLA_GH_ISSUE_RACINE"], str(self.workspace))
        self.assertEqual(env["PMZILLA_GH_ISSUE_BASES_LECTURE"], f"{self.sessions}:{self.etapes}")
        self.assertEqual(env["PMZILLA_GH_ISSUE_BASES_SORTIE"], str(self.sessions))

    def test_la_racine_de_l_outil_de_file(self):
        """B4 : le dossier courant physique s'il est le workspace ou un worktree inscrit, sinon le workspace."""
        inscrit, libre = self.worktree("wt-inscrit"), self.worktree("wt-libre", inscrit=False)
        (inscrit / "mothra").mkdir()
        lien = self.base / "lien-vers-le-worktree"
        lien.symlink_to(inscrit)
        cas = ((self.workspace, self.workspace), (inscrit, inscrit), (lien, inscrit), (libre, self.workspace), (inscrit / "mothra", self.workspace),
               (self.hors, self.workspace), (self.worktrees, self.workspace), (self.base, self.workspace))
        for cwd, attendu in cas:
            with self.subTest(cwd=str(cwd)):
                (self.aux / "trace-gh.json").unlink(missing_ok=True)
                self.assertEqual(self.lance("gh_issue.sh", "list", cwd=cwd).returncode, 0)
                self.assertEqual(self.trace("gh")["env"]["PMZILLA_GH_ISSUE_RACINE"], str(attendu.resolve()))

    def test_l_outil_tourne_depuis_le_dossier_des_copies_figees(self):
        """B3 : ni la configuration de uv du dossier courant de la session, ni son .python-version ne sont lus."""
        for enveloppe, args, trace in (("gh_issue.sh", ("list",), "gh"), ("flow_views.sh", ("show", "v"), "flow")):
            with self.subTest(enveloppe=enveloppe):
                self.assertEqual(self.lance(enveloppe, *args, cwd=self.hors).returncode, 0)
                self.assertEqual(self.trace(trace)["cwd"], str((self.figes / "copie").resolve()))

    def test_sans_liste_des_noms_code_97(self):
        """La liste des noms sensibles est obligatoire (elle ne l'était pas : sans elle, la variable restait absente)."""
        self.ecrire_conf(noms=None)
        self.releve()
        self.refuse(self.lance("gh_issue.sh", "list"), 97, L97.format("dossiers.conf"))

    def test_une_cle_manquante_ou_non_absolue_de_dossiers_conf_code_97(self):
        for cle in CLES_CONF:
            for valeur in (None, "relatif"):
                with self.subTest(cle=cle, valeur=valeur):
                    self.ecrire_conf(**{cle: valeur})
                    self.releve()
                    for enveloppe, args in (("gh_issue.sh", ("list",)), ("flow_views.sh", ("show", "v")), ("ci_local.sh", ("places",)),
                                            ("worktree.sh", ("add", "feat/x", "main"))):
                        self.refuse(self.lance(enveloppe, *args), 97, L97.format("dossiers.conf"))

    def test_le_scratchpad_doit_etre_un_chemin_physique_propre_au_compte(self):
        """Point (c) : jamais `/`, `/tmp`, `/private/tmp` ; ni « ~ », ni « / » final, ni lien, ni dossier absent."""
        lien = self.base / "lien-sessions"
        lien.symlink_to(self.sessions)
        mauvais = ("/", "/tmp", "/private/tmp", f"{self.sessions}/", "~/sessions", f"{self.base}/~x", str(lien), str(self.base / "absent"),
                   f"{self.sessions}:{self.etapes}", f"{self.base}/./sessions")
        for valeur in mauvais:
            with self.subTest(scratchpad=valeur):
                self.ecrire_conf(scratchpad=valeur)
                self.releve()
                self.refuse(self.lance("gh_issue.sh", "list"), 97, L97.format("dossiers.conf"))
        self.ecrire_conf()
        self.releve()
        self.assertEqual(self.lance("gh_issue.sh", "list").returncode, 0)

    def test_le_code_de_l_outil_figé_est_rendu(self):
        for enveloppe, args, code in (("ci_local.sh", ("run",), 5), ("gh_issue.sh", ("status", "R-1", "Ready"), 3), ("flow_views.sh", ("show", "v"), 78)):
            with self.subTest(enveloppe=enveloppe):
                nom = {"ci_local.sh": "ci", "gh_issue.sh": "gh", "flow_views.sh": "flow"}[enveloppe]
                self.ecrire(self.aux / f"code-{nom}.txt", str(code))
                self.assertEqual(self.lance(enveloppe, *args).returncode, code)

    def test_aucune_ligne_n_imprime_la_valeur_d_un_argument(self):
        canari = "VALEUR-SECRETE-9137"
        # Une sous-commande refusée est imprimée par son nom quand elle a la forme d'un mot (la ligne « sous-commande refusée : <nom> » de D12) ;
        # un texte qui n'a pas cette forme (ici avec des points) n'est jamais repris.
        libre = "valeur.secrete.9137"
        refus = (("ci_local.sh", ("run", "--index", "--worktree", f"/{canari}")), ("ci_local.sh", (libre,)),
                 ("gh_issue.sh", (libre,)), ("gh_issue.sh", ("new-idea", "--body-file", f"/{canari}/x.md")),
                 ("gh_issue.sh", ("list", f"--sortie=/{canari}/x.json")), ("flow_views.sh", (libre,)),
                 ("worktree.sh", ("add", f"main-{canari}", "main")), ("worktree.sh", ("add", f"bonne/{canari}", f"absente-{canari}")),
                 ("worktree.sh", (libre,)))
        for enveloppe, args in refus:
            with self.subTest(enveloppe=enveloppe, args=args):
                r = self.lance(enveloppe, *args)
                self.assertEqual(r.returncode, 96, r.stdout + r.stderr)
                self.assertNotIn(canari, r.stdout + r.stderr)
                self.assertNotIn(libre, r.stdout + r.stderr)
                self.assertEqual(r.stdout, "")


class Rafraichissement(unittest.TestCase):
    """Le script de copie (tâche 7.3) : liste fermée, copies à l'identique, relevé lu par les enveloppes et par le contrôle du doctor."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.dest = self.base / "outils-figes"
        self.dest.mkdir()
        (self.base / "sessions").mkdir()
        (self.dest / "dossiers.conf").write_text("".join(f"{cle}={self.base / dossier}\n" for cle, dossier in
                                                         (("maison", "maison"), ("workspace", "workspace"), ("worktrees", "worktrees"),
                                                          ("etapes", "etapes"), ("scratchpad", "sessions"), ("donnees", "donnees"),
                                                          ("noms", "noms.txt"), ("crochets", "crochets"), ("cache_uv", "cache-uv"))) +
                                                 f"python={sys.executable}\n", encoding="utf-8")

    def depot_sans_git(self):
        """Une image des fichiers de la liste, sans .git (comme le dossier de préparation de la fin d'un train) : les contrôles Git de R-20261110-06 n'y valent pas."""
        depot = self.base / "image"
        for genre, chemin in liste_figee():
            source = SOURCE / chemin if genre == "E" else RACINE / chemin
            cible = (depot / "tools" / "outils_figes" / chemin) if genre == "E" else depot / chemin
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(source.read_bytes())
        (depot / "tools" / "outils_figes" / "liste.txt").write_bytes((SOURCE / "liste.txt").read_bytes())
        return depot

    def copie(self, depot=None, dest=None):
        depot = depot or self.depot_sans_git()
        return subprocess.run(["/bin/bash", str(SOURCE / "rafraichir.sh"), str(depot), str(dest or self.dest), "--extrait-du-train"], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin"})

    def test_copie_chaque_fichier_de_la_liste_et_ecrit_le_relevé(self):
        r = self.copie()
        self.assertEqual(r.returncode, 0, r.stderr)
        liste = liste_figee()
        attendus = {}
        for genre, chemin in liste:
            source = SOURCE / chemin if genre == "E" else RACINE / chemin
            cible = self.dest / (chemin if genre == "E" else f"copie/{chemin}")
            self.assertTrue(cible.is_file() and not cible.is_symlink(), chemin)
            self.assertEqual(cible.read_bytes(), source.read_bytes(), chemin)
            attendus[cible.relative_to(self.dest).as_posix()] = sha(cible)
        attendus["dossiers.conf"] = sha(self.dest / "dossiers.conf")
        lignes = (self.dest / "empreintes.sha256").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lignes), len(attendus))
        for ligne in lignes:
            self.assertRegex(ligne, r"^[0-9a-f]{64}  \S+$")
        self.assertEqual({l.split("  ", 1)[1]: l.split("  ", 1)[0] for l in lignes}, attendus)
        self.assertEqual([l.split("  ", 1)[1] for l in lignes], sorted(l.split("  ", 1)[1] for l in lignes))
        self.assertNotIn("empreintes.sha256", "".join(lignes))
        self.assertEqual(sorted(p.name for p in self.dest.glob("*nouveau*")), [])         # aucun fichier temporaire laissé

    @SANS_SOURCE_GEREE
    def test_le_relevé_est_lu_par_le_module_partage_et_couvre_les_enveloppes_exclues(self):
        self.assertEqual(self.copie().returncode, 0)
        self.assertIsNotNone(sandbox_config.lire_releve(self.dest))
        self.assertEqual(sandbox_config.ecarts_releve(self.dest, RACINE), [])       # aucune enveloppe exclue ne manque, aucune copie ne diffère

    def test_les_enveloppes_reelles_acceptent_le_relevé_reel(self):
        self.assertEqual(self.copie().returncode, 0)
        for enveloppe, args in (("ci_local.sh", ("bogus",)), ("gh_issue.sh", ("bogus",)), ("flow_views.sh", ("list",)), ("worktree.sh", ("remove",))):
            with self.subTest(enveloppe=enveloppe):
                r = subprocess.run(["/bin/bash", str(self.dest / enveloppe), *args], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
                self.assertEqual(r.returncode, 96, r.stderr)          # le relevé est passé (sinon 97) ; la sous-commande est refusée

    @SANS_SOURCE_GEREE
    def test_une_copie_modifiee_apres_coup_est_vue_par_l_enveloppe_et_par_le_module(self):
        self.assertEqual(self.copie().returncode, 0)
        (self.dest / "copie" / "tools" / "db.py").write_text("# modifié\n", encoding="utf-8")
        r = subprocess.run(["/bin/bash", str(self.dest / "flow_views.sh"), "show", "v"], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
        self.assertEqual((r.returncode, r.stderr.strip()), (97, L97.format("copie/tools/db.py")))
        self.assertEqual(sandbox_config.ecarts_releve(self.dest, RACINE), ["copie/tools/db.py"])

    def test_un_second_passage_donne_le_meme_relevé(self):
        self.assertEqual(self.copie().returncode, 0)
        premier = (self.dest / "empreintes.sha256").read_bytes()
        self.assertEqual(self.copie().returncode, 0)
        self.assertEqual((self.dest / "empreintes.sha256").read_bytes(), premier)

    def test_sans_dossiers_conf_code_4_et_rien_n_est_copie(self):
        (self.dest / "dossiers.conf").unlink()
        r = self.copie()
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), [])

    def test_source_absente_code_4_avant_toute_copie(self):
        depot = self.base / "depot"
        (depot / "tools" / "outils_figes").mkdir(parents=True)
        (depot / "tools" / "outils_figes" / "liste.txt").write_text("E ci_local.sh\nC tools/absent.py\n", encoding="utf-8")
        (depot / "tools" / "outils_figes" / "ci_local.sh").write_text("x\n", encoding="utf-8")
        r = self.copie(depot)
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["dossiers.conf"])

    def test_ligne_de_liste_refusee_code_4(self):
        for ligne in ("C ../hors.py", "C /absolu.py", "X tools/x.py", "C tools/avec espace.py"):
            with self.subTest(ligne=ligne):
                depot = self.base / "depot"
                (depot / "tools" / "outils_figes").mkdir(parents=True, exist_ok=True)
                (depot / "tools" / "outils_figes" / "liste.txt").write_text(ligne + "\n", encoding="utf-8")
                r = self.copie(depot)
                self.assertEqual(r.returncode, 4, r.stderr)

    def test_usage_code_2(self):
        r = subprocess.run(["/bin/bash", str(SOURCE / "rafraichir.sh")], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.copie(RACINE, self.base / "absent").returncode, 2)


if __name__ == "__main__":
    unittest.main()
