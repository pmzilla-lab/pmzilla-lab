"""
Unit tests of the ticket project helpers of tools/roadmap_model.py.

    uv run --with pyyaml python -W ignore -m unittest tests/roadmap_model/test_tickets_model_unit.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import roadmap_model as m  # noqa: E402


class AuthorLabelTest(unittest.TestCase):
    def test_local_setting_wins_over_the_account_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".pmzilla").mkdir()
            (Path(tmp) / ".pmzilla" / "tickets-author.txt").write_text("invented-author\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"PMZILLA_LAB_WORKSPACE": tmp}):
                self.assertEqual(m._author_label(), "invented-author")

    def test_account_name_without_the_local_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"PMZILLA_LAB_WORKSPACE": tmp}), \
                    mock.patch.object(m.getpass, "getuser", lambda: "invented-account"):
                self.assertEqual(m._author_label(), "invented-account")


class RedactTest(unittest.TestCase):
    def test_token_shapes_and_environment_values_are_withheld(self):
        fake = "ghp_" + "F" * 36
        with mock.patch.dict(os.environ, {"GH_TOKEN": "plain-fake-value"}):
            said = m.redact_tokens(f"refused {fake} and plain-fake-value")
        self.assertNotIn(fake, said)
        self.assertNotIn("plain-fake-value", said)


class SettingsTest(unittest.TestCase):
    def test_ticket_keys_are_returned_when_written(self):
        self.assertEqual(m.parse_settings("tickets_repository: owner-x/tickets\nfirst_key_number: 700\n"),
                         {"current_release": "", "tickets_repository": "owner-x/tickets", "first_key_number": 700})

    def test_malformed_values_are_refused(self):
        for text in ("tickets_repository: no-slash\n", "first_key_number: 0\n", "first_key_number: many\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                m.parse_settings(text)


class RankTest(unittest.TestCase):
    def test_rank_is_required_only_when_asked(self):
        block = {"id": "R-1", "theme": "outillage", "estimate": "tbd", "method": "direct-prompt", "model": "tbd", "conditions": ""}
        self.assertEqual(m.validate_block(block, rank_required=False), [])
        self.assertTrue(m.validate_block(block, rank_required=True))


if __name__ == "__main__":
    unittest.main()
