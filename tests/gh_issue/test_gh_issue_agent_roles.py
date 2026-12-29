"""
--agent in a tree that ships no workshop agent sheet (the public edition): the role names are those the queue settings declare
(tools/roadmap_settings.yaml, key agent_roles), in addition to the sheets and to the orchestrator (R-912).

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/gh_issue -p test_gh_issue_agent_roles.py
"""
import unittest
from unittest import mock

import test_gh_issue as base          # first: it puts tools/ on the module path
import test_gh_issue_tickets_project as tickets

g = base.g


class DeclaredAgentRolesTest(tickets.TicketsBase):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(g, "RACINE_CODE", self.root)      # as on a fresh install: one root, no .claude/agents folder
        p.start()
        self.addCleanup(p.stop)
        self.settings("tickets_repository: owner-x/repo-y", "first_key_number: 1", "agent_roles: [cartographer]")

    def test_a_declared_role_is_accepted_without_any_agent_sheet(self):
        code, _, err = self.run_cli("status", "R-1", "Code", "--agent", "Cartographer")
        self.assertEqual(code, 0, err)
        self.assertEqual((self.item()["status"], self.item()["Agent"]), ("Code", "Cartographer"))

    def test_an_undeclared_role_is_still_refused(self):
        code, _, err = self.run_cli("status", "R-1", "Code", "--agent", "surveyor")
        self.assertEqual(code, 2, err)
        self.assertIn("--agent must be the role name", err)
        self.assertEqual(self.calls(writes_only=True), [])


if __name__ == "__main__":
    unittest.main()
