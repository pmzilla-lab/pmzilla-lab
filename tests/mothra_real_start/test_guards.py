"""Real database only by a typed option (task 1.4, finding 3 of the review) and session refusal (P8: the marker exists, even empty)."""
import unittest

from fixtures import Lab, LAUNCHER

USAGE = ("--vraie-base", "--base-jetable")


class OptionRequired(Lab):
    def test_without_option_prints_the_usage_and_opens_nothing(self):
        run = self.assert_refused([], 2)
        for option in USAGE:
            self.assertIn(option, run.all)

    def test_doubtful_options_open_nothing(self):
        for argv in (["--vraie-base", "--base-jetable"], ["--vraie"], ["--base"]):
            with self.subTest(argv=argv):
                self.assert_refused(argv, 2)

    def test_real_option_with_a_throwaway_port_declared_opens_nothing(self):
        self.assert_refused(["--vraie-base"], 2, env=self.environment(DBTEST_PORT="54999"))

    def test_unknown_option_prints_the_usage_and_starts_nothing(self):
        for argv in (["--sans-cle"], ["--vraie-base", "--sans-cle"]):
            with self.subTest(argv=argv):
                run = self.assert_refused(argv, 2)
                self.assertIn("--vraie-base", run.all)


class SessionRefused(Lab):
    def test_real_form_in_a_session_is_refused(self):
        self.assert_refused(["--vraie-base"], 3, "refusé dans une session Claude Code", self.environment(CLAUDECODE="1"))

    def test_real_form_with_an_empty_marker_is_refused(self):
        self.assert_refused(["--vraie-base"], 3, "refusé dans une session Claude Code", self.environment(CLAUDECODE=""))


class PinnedCopy(Lab):
    def test_launcher_differing_by_one_line_from_the_pinned_copy_opens_nothing(self):
        with open(self.workspace / LAUNCHER, "a") as handle:
            handle.write("# one more line\n")
        self.git("commit", "-q", "-am", "drift")
        self.assert_refused(["--vraie-base"], 78, "pas encore prêt : le code diffère de la copie épinglée")


if __name__ == "__main__":
    unittest.main()
