"""Audit R-912, B7: the publication search for personal identifiers reads a text that is not UTF-8 and judges the paths.
Invented identifier.

    bash tests/run_all.sh identifiants_personnels
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import identifiants_personnels as ids  # noqa: E402

NAME = "zz-testperson"


class PublicationSearch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tree = Path(tmp.name)
        patch = mock.patch.object(ids, "identifiants", lambda root: [NAME])
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_latin_1_file_is_searched(self):
        (self.tree / "latin.txt").write_bytes(("café " + NAME + "\n").encode("latin-1"))
        self.assertIn("latin.txt", ids.chercher_arbre(self.tree, self.tree))

    def test_a_path_holding_the_identifier_is_found(self):
        (self.tree / (NAME + ".txt")).write_text("nothing\n", encoding="utf-8")
        self.assertIn(NAME + ".txt", ids.chercher_arbre(self.tree, self.tree))


if __name__ == "__main__":
    unittest.main()
