"""Garde de session, change guard-radical-removal (D1, D2, D3), tâche 2.6 : les clés retirées laissent passer la commande, les variables retirées aussi.

Chaque scénario de la spec « tooling-session-guard » (requirement « The removed keys of the session guard let the command through ») a ici son test :
« Restore in the workspace », « Hooks-path key in a search », « Reflog expired », « Branch recreated », « Forced re-creation still refused »,
« Clean still refused », « No phrase left ». S'y ajoutent « Alias » et « Unknown subcommand with a moved hooks path » (D1, A2 ; H-7), « Removed variable »
(D2), « Quarantined skill » (D1, H) et « Hard reset in the workspace » (D3, H-6). Les commandes viennent des cas que la décision R-20261221-20 retire des suites
existantes (listés un à un dans le commit des retraits, pour Argus) : chacune devient ici un cas admis, jamais un cas supprimé sans remplaçant.

    bash tests/run_all.sh garde_session

Aucun processus, sauf les dépôts jetables de « Unknown subcommand with a moved hooks path ». Le contrôle de la configuration effective de Git est coupé
(voir test_configuration_effective.py) hors de ces dépôts.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, g  # noqa: E402
from test_configuration_effective import Depot  # noqa: E402  (dépôt jetable : la classe n'a aucun test)

CLES_RETIREES = ("A1-texte", "A2", "A3", "A6-texte", "A6-recree", "A6-reflog", "H")
# Les phrases retirées (D1) : aucune ne reste dans la garde.
PHRASES_RETIREES = ("texte push dans une commande git -C", "sous-commande git inconnue ou alias", "git qui écrit l'arbre de l'espace de travail ou de run",
                    "texte core.hooksPath ou GIT_CONFIG_ dans une commande", "git checkout -B ou git switch -C (recrée une branche existante et déplace sa pointe)",
                    "git reflog expire, delete, drop ou write", "skill en quarantaine")
# D2 : les variables retirées de la classe E, et celles qui restent (liste fermée de design.md, « Kept in VARIABLES_REGLAGE »).
VARIABLES_RETIREES = ("PMZILLA_SKIP_GREEN_CHECK", "FINISH_LOCK_TOKEN", "FINISH_LOCK_NAME", "PMZILLA_FINISH_LOCK_MAX_AGE", "PRE_PUSH_RUNNER", "PMZILLA_AFTER_COMMIT",
                      "PMZILLA_APRES_COMMIT", "PMZILLA_SANS_ESSAI", "PMZILLA_LAB_WORKTREES", "CI_LOCAL_PREUVES_INDEX")
VARIABLES_GARDEES = ("PMZILLA_LAB_SENSITIVE_NAMES", "PMZILLA_NOMS", "PMZILLA_LAB_DATA", "DB_BACKUP_SAUVEGARDES", "PMZILLA_LAB_CONTEXT", "CLAUDECODE", "CDPATH", "PMZILLA_GH",
                     "PMZILLA_LAB_WORKSPACE", "PMZILLA_LAB_RUN", "PMZILLA_LAB_PRODUCT_VERSIONS", "PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE", "PYTHONPLATLIBDIR",
                     "PYTHONWARNINGS", "PYTHONPYCACHEPREFIX", "ZDOTDIR", "BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS", "PS4", "FIGE_RELANCE")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def refuse(self, cle, commandes, cwd=None):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd), cle)

    def passe(self, commandes, cwd=None):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, cwd))


class RestaurerDansLEspace(Base):
    """Scénario « Restore in the workspace » (A3 retirée) : les écritures de git dans l'arbre de l'espace ou de run passent, par option globale et par cd aussi."""

    def test_dans_l_espace_de_travail(self):
        self.passe(("git restore x", "git restore --staged x", "git checkout -- .", "git checkout -- tools/x.py", "git checkout .", "git stash pop", "git stash apply",
                    "git apply p.diff"), cwd=self.a.espace)

    def test_par_option_globale_et_par_cd(self):
        e = self.a.espace
        self.passe((f"git -C {e} restore x", f"git -C {e}/ restore x", f"cd {e} && git restore x", "git -C ~/PMZilla-Lab/workspace restore x",
                    f"git -C {self.a.run} apply p"), cwd=self.a.wt)

    def test_dans_l_arbre_de_run(self):
        self.passe(("git restore x", "git apply p", "git stash pop"), cwd=self.a.run)

    def test_dossier_suivi_par_cd_pushd_et_popd(self):
        """Les cas du suivi de cd (Constat5DossierCourant) passent de l'ancienne sonde « git restore » à la redirection : ils testent le suivi, pas A3."""
        e = self.a.espace
        self.passe((f"cd {e} && git restore x", f'cd "$HOME/PMZilla-Lab/workspace" && git restore x', f"cd -P {e} && git restore x", f"cd -- {e} && git restore x",
                    f"pushd {e} && git restore x", "popd && git restore x", "pushd && git restore x", 'pushd "$X" && git restore x', 'cd "$PWD" && git restore x'),
                   cwd=self.a.wt)

    def test_arbre_inconnu(self):
        """Constat7CiblesInconnues : l'arbre d'une écriture git est inconnu (variable, substitution) : la lecture, dont la liste des tags, passe.
        Le commit, l'ajout, la restauration et la création de tag dans un arbre inconnu sont refusés sous clé A6 gardée (arbitrage d'Ulysse après la revue d'Argus d91af093a, B1) :
        cas refusés dans ArbreInconnuEtConfiguration ci-dessous, où la configuration de l'arbre est lisible."""
        lectures = ('cd "$X" && git tag', 'cd "$X" && git tag -l', 'git -C "$X" tag --list "v*"', 'cd "$X" && git status')
        self.passe(lectures, cwd=self.a.wt)
        self.passe(lectures)

    def test_les_lectures_et_les_commandes_voisines_passent_toujours(self):
        self.passe(("git status", "git log --oneline", 'cd "$X" && git status', 'git -C "$X" diff', "git checkout main", "git commit -m x"), cwd=self.a.espace)


class TexteDeReglageEtDePush(Base):
    """Scénarios « Hooks-path key in a search » (A6-texte retirée), « Push named in a message » et « Message from a file » (A1-texte retirée)."""

    def test_la_cle_de_reglage_nommee_dans_une_recherche(self):
        self.passe(("echo hookspath", "echo HOOKSPATH", "grep -n GIT_CONFIG_ docs/x.md", "echo x | grep Hookspath", 'git commit -m "documente core.hooksPath"',
                    'git commit -m "note GIT_CONFIG_COUNT"', f"git -C {self.a.wt} grep -n hooksPath docs", f"git -C {self.a.wt} log --grep HOOKSPATH",
                    "cat docs/core.HooksPath.md"))

    def test_push_nomme_apres_une_option_C_ou_git_dir(self):
        self.passe((f"git -C {self.a.wt} commit -m 'prêt à push'", f"git -C {self.a.wt} log --grep push", "git --git-dir=/x/.git log --grep push"))

    def test_message_lu_dans_un_fichier(self):
        self.passe((f"git -C {self.a.wt} commit -F msg.txt", f"git -C {self.a.wt} commit -F msg.txt --amend"))

    def test_le_vrai_push_et_les_actes_de_reglage_restent_refuses(self):
        self.refuse("A1", (f"git -C {self.a.wt} push", "git --git-dir=/x/.git push"))
        self.refuse("A6-config", ("git config core.hooksPath /x", "git config --global core.hookspath /x"))
        self.refuse("A6-reglage", ("git -c core.hooksPath=/x commit -m y",))
        self.refuse("A6-variable", ("GIT_CONFIG_COUNT=1 git status",))


class ReflogExpire(Base):
    """Scénario « Reflog expired » (A6-reflog retirée) : les quatre sous-commandes passent, la lecture aussi."""

    def test_les_quatre_sous_commandes(self):
        self.passe(("git reflog expire --expire=now --all", "git reflog expire --all", "git reflog expire", "git reflog delete HEAD@{1}",
                    "git reflog delete --rewrite HEAD@{2}", "git reflog drop", "git reflog drop HEAD@{1}", "git reflog drop --all", "git reflog write",
                    "git reflog write HEAD", "git reflog $X", f"git -C {self.a.wt} reflog expire --all", f"git -C {self.a.wt} reflog drop"), cwd=self.a.wt)

    def test_la_lecture_passe_toujours(self):
        self.passe(("git reflog", "git reflog show", "git reflog show HEAD", "git reflog -n 5", "git reflog main", "git reflog exists refs/heads/x"), cwd=self.a.wt)


class BrancheRecreeeEtRestes(Base):
    """Scénarios « Branch recreated » (A6-recree retirée), « Forced re-creation still refused » et « Clean still refused » (A6-destructif gardée)."""

    def test_checkout_B_et_switch_C_passent_dans_un_worktree(self):
        self.passe(("git checkout -B x", "git checkout -B x main", "git checkout -Bx", "git checkout -qB x", "git checkout main -B x", f"git -C {self.a.wt} checkout -B x",
                    "git switch -C x", "git switch -C x main", "git switch -Cx", "git switch -qC x", f"git -C {self.a.wt} switch -C x"), cwd=self.a.wt)

    def test_checkout_B_et_switch_C_passent_dans_l_espace_de_travail(self):
        self.passe(("git checkout -B x", "git switch -C x", f"git -C {self.a.wt} checkout -B x"), cwd=self.a.espace)

    def test_la_recreation_forcee_reste_refusee(self):
        self.refuse("A6-force", ("git switch --force-create x", "git switch --force-c x", "git checkout --force x"), cwd=self.a.wt)
        self.assertIn("option --force, ou ce texte, dans une commande git", g.message(g.verdict("A6-force")))

    def test_clean_reste_refuse(self):
        self.refuse("A6-destructif", ("git clean -fdx", "git clean -f", "git clean -fd", "git checkout -fB x", "git switch -f x", "git switch --discard-changes x"), cwd=self.a.wt)
        self.assertIn("git qui efface des fichiers ou des modifications (clean, checkout -f, switch --discard-changes)", g.message(g.verdict("A6-destructif")))


class SousCommandeInconnue(Base):
    """Scénarios « Alias » et « Unreadable subcommand » (A2 retirée ; H-7, H-11)."""

    def test_sous_commande_inconnue_ou_alias_passe(self):
        self.passe(("git bm x main", "git foo", "git clone x", "git ph origin", "git -C x ph", "git-update-ref refs/heads/x HEAD", "git-receive-pack /depot",
                    "git-upload-pack /depot", "git-foo", "xcrun git foo"), cwd=self.a.wt)

    def test_option_globale_inconnue_n_est_plus_un_refus_d_alias(self):
        self.assertIn(self.a.cle("git --weird status", self.a.wt), (None, "A1"))   # sans sous-commande lisible : A1 (H-11) ; sinon admise ; jamais l'ancienne clé A2

    def test_sous_commande_illisible_est_refusee_sous_a1(self):
        self.refuse("A1", ("echo push | xargs git", "xargs git", "xargs -n1 git status", "echo x | xargs git log", "find . -name x -exec git rm {} ;", "git $SOUS",
                           'git "$SOUS" origin'))

    def test_lecture_avec_option_globale(self):
        self.passe((f"git -C {self.a.wt} log", f"git -C {self.a.wt} log --oneline -3", "git -c core.quotepath=false status"), cwd=self.a.wt)


class SousCommandeInconnueEtConfiguration(Depot):
    """Scénario « Unknown subcommand with a moved hooks path » : la sous-commande inconnue passe par le contrôle de la configuration de la classe d'écriture (H-7)."""

    def test_configuration_conforme_la_sous_commande_inconnue_passe(self):
        for commande in ("git foo", "git bm x main", "git clone x", "git-foo"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.cle(commande))

    def test_chemin_des_crochets_deplace_la_cle_est_celle_du_controle(self):
        self.git("config", "core.hooksPath", "/ailleurs")
        for commande in ("git foo", "git bm x main", "git-foo"):
            with self.subTest(commande=commande):
                self.assertEqual(self.cle(commande), "A6-hookspath")

    def test_lien_de_crochet_rompu_meme_chose(self):
        import os
        os.unlink(self.lien("pre-commit"))
        self.assertEqual(self.cle("git foo"), "A6-liens")


class ArbreInconnuEtConfiguration(Depot):
    """Revue d'Argus d91af093a, B1 (arbitrage d'Ulysse, recommandation d'Argus) : une écriture git dont l'arbre est inconnu (variable, substitution) n'est pas admise sans contrôle
    de configuration. Quand le contrôle ne peut pas lire la configuration de l'arbre visé, l'écriture est refusée sous une clé gardée de la famille A6 (A6-hookspath, A6-liens) :
    ces clés gardent le crochet pre-commit et son contrôle des noms sensibles. Ce n'est pas le retour de A3 (refus de tout arbre inconnu hors des listes) : les lectures restent admises, la liste des tags comprise ; la création de tag est refusée comme le commit et l'ajout."""

    ECRITURES = ('cd "$X" && git commit -m x', 'git -C "$(pwd)" add x', 'git -C "$X" restore y', 'cd $(mktemp -d) && git add x', 'git -C "$X" ph',
                'cd "$X" && git tag v1', 'git -C "$X" tag -a v1 -m x', 'git -C "$(pwd)" tag -d v1')
    CLES = ("A6-hookspath", "A6-liens")

    def test_chemin_des_crochets_deplace_l_ecriture_en_arbre_inconnu_est_refusee(self):
        self.git("config", "core.hooksPath", "/ailleurs")
        for commande in self.ECRITURES:
            with self.subTest(commande=commande):
                self.assertIn(self.cle(commande), self.CLES)

    def test_lien_de_crochet_rompu_l_ecriture_en_arbre_inconnu_est_refusee(self):
        import os
        os.unlink(self.lien("pre-commit"))
        for commande in self.ECRITURES:
            with self.subTest(commande=commande):
                self.assertIn(self.cle(commande), self.CLES)

    def test_les_lectures_en_arbre_inconnu_restent_admises(self):
        self.git("config", "core.hooksPath", "/ailleurs")
        for commande in ('cd "$X" && git status', 'git -C "$X" diff', 'git -C "$X" log --oneline', 'cd "$X" && git tag', 'git -C "$X" tag --list "v*"'):
            with self.subTest(commande=commande):
                self.assertIsNone(self.cle(commande))


class SkillRetire(Base):
    """Scénario « Quarantined skill » (H retirée) : une commande qui nomme le skill retiré est décidée par les autres clés seulement."""

    def test_nommer_le_skill_passe(self):
        self.passe(("cat .claude/quarantaine/bmad-eval-runner/SKILL.md.quarantaine", "ls .claude/skills/bmad-eval-runner",
                    "python3 .claude/skills/bmad-eval-runner/scripts/run.py", "echo bmad-eval-runner", "grep -n bmad-eval-runner x"))

    def test_le_mot_n_est_plus_surveille(self):
        self.assertIsNone(g.MOTS_SURVEILLES.search("bmad-eval-runner"))


class ResetHardDansToutArbre(Base):
    """D3, H-6 : `reset --hard` sous toutes ses formes est refusé sous A6-reset, quel que soit l'arbre ; jamais sous A3."""

    def test_espace_run_worktree_et_arbre_inconnu(self):
        for cwd in (self.a.espace, self.a.run, self.a.wt):
            self.refuse("A6-reset", ("git reset --hard", "git reset --hard HEAD", "git reset --hard HEAD~1", "git reset --har", "git reset --ha", "git reset --h"), cwd=cwd)
        self.refuse("A6-reset", ('cd "$X" && git reset --hard', 'git -C "$X" reset --hard'), cwd=self.a.wt)

    def test_par_option_globale_et_par_cd(self):
        e = self.a.espace
        self.refuse("A6-reset", (f"git -C {e} reset --hard", f"git --work-tree={e} reset --hard", f"cd {e} && git reset --hard", f"git -C {self.a.run} reset --har"), cwd=self.a.wt)

    def test_la_phrase_est_celle_de_la_reprise_a6_reset(self):
        v = g.verdict("A6-reset")
        self.assertEqual(v.classe, "A6")
        self.assertIn("git reset --soft, --mixed, --keep ou --merge, ou avec un commit (--hard compris)", g.message(v))

    def test_le_deshabillage_d_un_fichier_passe(self):
        self.passe(("git reset", "git reset HEAD -- f", "git reset -- f"), cwd=self.a.espace)


class VariablesRetirees(Base):
    """D2, scénario « Removed variable » : une variable retirée de la classe E s'affecte sans refus ; chaque variable gardée garde son refus."""

    def test_la_liste_est_exactement_celle_du_design(self):
        self.assertEqual(set(g.VARIABLES_REGLAGE), set(VARIABLES_GARDEES))
        self.assertEqual(set(g.VARIABLES_REGLAGE) & set(VARIABLES_RETIREES), set())
        self.assertEqual(set(g.PREFIXES_REGLAGE), {"DB_BACKUP_", "BASH_FUNC_"})

    def test_une_variable_retiree_passe_sous_toutes_les_formes(self):
        for nom in VARIABLES_RETIREES:
            self.passe((f"{nom}=x git status", f"{nom}=x ls", f"export {nom}=x", f"env {nom}=x ls", f"unset {nom}", f"env -u {nom} ls", f"export {nom}",
                        f"printf -v {nom} %s x", f"declare {nom}", f"ls && {nom}=x ls"), cwd=self.a.wt)

    def test_une_variable_gardee_garde_son_refus(self):
        for nom in VARIABLES_GARDEES:
            self.refuse("E", (f"{nom}=x ls", f"export {nom}=x", f"env {nom}=x ls", f"unset {nom}", f"env -u {nom} ls"), cwd=self.a.wt)

    def test_les_prefixes_gardes(self):
        self.refuse("E", ("DB_BACKUP_FOO=1 ls", "unset DB_BACKUP_X", "BASH_FUNC_x=y ls", "export BASH_FUNC_zzz=y"), cwd=self.a.wt)

    def test_une_variable_python_hors_liste_passe(self):
        self.passe(("PYTHONDONTWRITEBYTECODE=1 python3 y.py", "echo $PYTHONPATH", "grep -n PYTHONPATH docs/x.md"), cwd=self.a.wt)


class AucunePhraseRestante(unittest.TestCase):
    """Scénario « No phrase left » : la table des phrases ne tient aucune des sept clés, ni leur phrase ; A6-destructif reste."""

    def test_aucune_cle_retiree_dans_les_tables(self):
        for cle in CLES_RETIREES:
            with self.subTest(cle=cle):
                self.assertNotIn(cle, g.FORMES)
                self.assertNotIn(cle, g.FORMES_REPRISES)

    def test_aucune_phrase_retiree_dans_les_tables(self):
        phrases = {forme for _, forme, _ in list(g.FORMES.values()) + list(g.FORMES_REPRISES.values())}
        for phrase in PHRASES_RETIREES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, phrases)

    def test_a6_destructif_reste(self):
        self.assertIn("A6-destructif", g.FORMES_REPRISES)
        self.assertEqual(g.FORMES_REPRISES["A6-destructif"][:2],
                         ("A6", "git qui efface des fichiers ou des modifications (clean, checkout -f, switch --discard-changes)"))

    def test_les_cles_gardees_de_la_liste_gardee_restent(self):
        for cle in ("A1", "A4", "A5", "A6-saute", "A6-reglage", "A6-config", "A6-variable", "A6-hookspath", "A6-liens", "B", "B-variable", "C3", "C", "E", "G"):
            with self.subTest(cle=cle):
                self.assertIn(cle, g.FORMES)
        for cle in ("A6-force", "A6-reset", "A6-destructif"):
            with self.subTest(cle=cle):
                self.assertIn(cle, g.FORMES_REPRISES)


if __name__ == "__main__":
    unittest.main()
