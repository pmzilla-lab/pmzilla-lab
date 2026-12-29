"""Real form: the modules the launcher loads are those of the pinned copy (finding P2 of the review), and the caller's own variables do
not choose what the server reads (finding P6)."""
import unittest

from fixtures import FLUX, LAUNCHER, Lab

MODULES = ("flux_config", "lab_paths", "yaml_strict")


class OtherTree(Lab):
    def test_launcher_from_a_second_tree_with_a_changed_module_reads_no_password(self):
        """The launcher itself is identical to the pinned copy; one module it imports differs by one line."""
        for module in MODULES:
            with self.subTest(module):
                tree = self.lab / ("second-" + module)
                self.git("worktree", "add", "-q", "--detach", str(tree))
                with open(tree / "tools" / (module + ".py"), "a") as handle:
                    handle.write("# one more line\n")
                self.assertEqual((tree / LAUNCHER).read_bytes(), (self.pinned / LAUNCHER).read_bytes())
                self.code_tree = tree
                run = self.start(["--vraie-base"], cwd=tree)
                run.wait_for(lambda: run.poll() is not None or run.echo_off(), "an answer")
                self.assertIsNotNone(run.poll(), "the start went on past the checks\n" + run.all)
                self.assertEqual(run.wait(), 78, run.all)
                self.assertIn("pas encore prêt : ", run.all)
                self.assert_nothing_opened()


class CallerVariables(Lab):
    def test_names_lists_of_the_caller_are_not_passed_to_the_server_in_real_form(self):
        self.put("Flux-Lab/autre-liste.txt", "nom-temoin\n")
        other = str(self.workspace / "Flux-Lab/autre-liste.txt")
        self.git("status", "--porcelain")
        run = self.serve(env=self.environment(MOTHRA_SENSITIVE_NAMES_FILE=other, MOTHRA_TEAM_NAMES_FILE=other))
        env = self.record("server.json")["env"]
        self.assertEqual(self.stop(run), 0, run.all)
        self.assertEqual(env["MOTHRA_SENSITIVE_NAMES_FILE"], str(self.workspace / "Flux-Lab/noms-sensibles.txt"))
        self.assertEqual(env["MOTHRA_TEAM_NAMES_FILE"], str(self.workspace / "Flux-Lab/equipes-lisibles.yaml"))

    def test_flow_settings_of_the_caller_only_change_the_filters_shown(self):
        other = self.root / "other-flux.yaml"
        other.write_text(FLUX.replace("AAA", "CCC"))
        run = self.serve(env=self.environment(PMZILLA_LAB_FLOW_CONFIG=str(other)))
        env = self.record("server.json")["env"]
        self.assertEqual(self.stop(run), 0, run.all)
        self.assertIn("(project = CCC)", run.tty)
        self.assertNotIn("CCC", run.journal)
        self.assertNotIn("PMZILLA_LAB_FLOW_CONFIG", env)


if __name__ == "__main__":
    unittest.main()
