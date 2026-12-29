"""Session guard, author's decision of 23/12 (finding B1 of the daily read): two families of git commands are refused.

1. `git credential` and the `git credential-...` programs, which can print the token held by the credential helper.
2. Git commands that launch another command which the guard does not analyse (bisect run, submodule foreach and the like).

Only these two families. Current git commands keep passing, and the admitted cases of test_cles_retirees.py are unchanged.
The refusal key is left to the implementation: a test only requires that the command is refused.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def refused(self, commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNotNone(self.a.cle(command, self.a.wt))

    def passes(self, commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(self.a.cle(command, self.a.wt))


class CredentialFamily(Base):
    def test_git_credential_is_refused(self):
        self.refused(("git credential fill", "git credential approve", "git credential reject", f"git -C {self.a.wt} credential fill",
                      "git --no-pager credential fill", "echo url=https://example.org | git credential fill", f"cd {self.a.wt} && git credential fill"))

    def test_git_credential_helper_programs_are_refused(self):
        self.refused(("git credential-osxkeychain get", "git credential-store get", "git credential-cache get", "git-credential fill",
                      "git-credential-osxkeychain get", f"git -C {self.a.wt} credential-store get"))


class LaunchingFamily(Base):
    def test_bisect_run_is_refused(self):
        self.refused(("git bisect run ./x.sh", "git bisect run sh -c true", f"git -C {self.a.wt} bisect run make"))

    def test_submodule_foreach_is_refused(self):
        self.refused(("git submodule foreach ls", "git submodule foreach --recursive 'git status'", "git submodule --quiet foreach ls",
                      f"git -C {self.a.wt} submodule foreach ls"))

    def test_filter_branch_with_a_filter_is_refused(self):
        self.refused(tuple(f"git filter-branch {option} 'true' HEAD" for option in (
            "--setup", "--env-filter", "--tree-filter", "--index-filter", "--parent-filter", "--msg-filter", "--commit-filter", "--tag-name-filter")))

    def test_difftool_with_an_external_command_is_refused(self):
        self.refused(("git difftool -x cat", "git difftool -y -x cat HEAD~1", "git difftool -yx cat", "git difftool --extcmd=cat",
                      "git difftool --extcmd cat HEAD~1", f"git -C {self.a.wt} difftool -x cat"))

    def test_other_subcommands_that_launch_a_command_are_refused(self):
        self.refused(("git merge-index ./x.sh -a", "git for-each-repo --config=maintenance.repo gc"))


class Bypasses(Base):
    """The four detours of the review of db9f1503b: each one stays inside the two refused families."""

    def test_an_unknown_global_option_does_not_hide_the_subcommand(self):
        self.refused(tuple(f"git {option} {rest}" for option in ("--no-literal-pathspecs", "--shallow-file x")
                           for rest in ("push", "push origin main", "credential fill", "bisect run ./x.sh", "submodule foreach ls")))

    def test_capital_letters_do_not_hide_the_subcommand(self):
        self.refused(("git Credential fill", "git Credential-osxkeychain get", "git CREDENTIAL-STORE get", "git Submodule foreach ls",
                      "git Bisect run ./x.sh", "git Filter-branch --env-filter 'true' HEAD"))

    def test_submodule_helper_foreach_is_refused(self):
        self.refused(("git submodule--helper foreach ls", "git-submodule--helper foreach ls", f"git -C {self.a.wt} submodule--helper foreach ls"))

    def test_send_email_with_a_command_option_is_refused(self):
        self.refused(tuple(f"git send-email {option}{separator}./x.sh x.patch" for option in ("--sendmail-cmd", "--to-cmd", "--cc-cmd", "--header-cmd")
                           for separator in ("=", " ")))

    def test_send_email_is_refused_whatever_its_options(self):
        """Second review (C1): Getopt::Long takes other cases, `+`, abbreviations and a program path, so the options are not filtered."""
        self.refused(("git send-email", "git send-email x.patch", "git send-email --to=a@example.org x.patch", "git send-email --To-Cmd=./x.sh x.patch",
                      "git send-email +to-cmd=./x.sh x.patch", "git send-email --he=./x.sh x.patch", "git send-email --smtp-server=/tmp/x.sh x.patch"))

    def test_remote_ext_is_refused(self):
        """Second review (C2): `git remote-ext <remote> <command>` runs the command given as text."""
        self.refused(("git remote-ext x ./x.sh", "git-remote-ext x ./x.sh", "echo 'connect git-upload-pack' | git remote-ext x ./x.sh"))

    def test_send_email_and_remote_ext_stay_refused_in_other_writings(self):
        """One word `git-...`, capital letters and global options."""
        self.refused(("git-send-email x.patch", "git Send-Email x.patch", "git SEND-EMAIL x.patch", "git-Send-Email x.patch",
                      "git Remote-Ext x ./x.sh", "git REMOTE-EXT x ./x.sh", "git-Remote-Ext x ./x.sh",
                      f"git -C {self.a.wt} send-email x.patch", "git --no-pager send-email x.patch", "git --no-literal-pathspecs send-email x.patch",
                      f"git -C {self.a.wt} remote-ext x ./x.sh", "git --no-pager remote-ext x ./x.sh", "git --shallow-file x remote-ext x ./x.sh",
                      "git -v send-email x.patch", "git -v push"))

    def test_an_unreadable_word_that_chooses_the_action_is_refused(self):
        self.refused(('git bisect "$X" ./x.sh', "git bisect $X ./x.sh", 'git bisect "$(cat f)" ./x.sh', 'git submodule "$X" ls',
                      "git submodule $X ls", 'git submodule --quiet "$(cat f)" ls'))


class CurrentCommandsStillPass(Base):
    def test_current_git_commands_pass(self):
        self.passes(("git status", "git log --oneline -5", "git diff main...HEAD", "git show HEAD", "git add x", "git commit -m x", "git rebase main",
                     "git branch x", "git switch x", "git checkout main", "git fetch origin", "git worktree list", "git restore --staged x",
                     "git cherry-pick -x HEAD", "git stash list", "git blame x", "git grep -n x", f"git -C {self.a.wt} log"))

    def test_neighbours_of_the_launching_commands_pass(self):
        self.passes(("git bisect start", "git bisect good", "git bisect bad", "git bisect log", "git bisect reset", "git submodule status",
                     "git submodule update --init", "git difftool", "git difftool HEAD~1", "git config --get credential.helper"))

    def test_readable_forms_next_to_the_detours_pass(self):
        self.passes(("git --no-pager log", f"git -C {self.a.wt} --no-pager log", 'git bisect good "$SHA"', 'git bisect bad "$SHA"',
                     'git submodule update --init "$DIR"'))

    def test_the_short_version_option_and_the_remote_list_pass(self):
        self.passes(("git -v", "git --version", "git remote -v", f"git -C {self.a.wt} remote -v", "git log --grep send-email", "echo git remote-ext"))

    def test_the_words_outside_the_subcommand_pass(self):
        self.passes(("git log --grep credential", "git commit -m 'refuse git credential and bisect run'", "git grep -n foreach",
                     "git log --oneline -- docs/filter-branch.md", "grep -n difftool docs/x.md", "echo git credential"))


if __name__ == "__main__":
    unittest.main()
