"""
The copyright sentence of the public edition (author's decision of 26/12): the identifier scanner tolerates that exact
sentence as the last line of the root README.md, and nothing else. The sentence is composed here in two halves so that
this tracked file never holds the identifier itself.

    uv run python -m unittest discover -s tests/identifiants_personnels -v
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE_REELLE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE_REELLE / "tools"))
import identifiants_personnels as ip  # noqa: E402

ID = "edo" "nis"
PHRASE = ("© 2026 " + ID + ". All rights reserved. You may read this code; any other use requires written permission. "
          "Third-party components keep their own licenses.")
AVANT = "# Title\n\ntext\n\n"


class MentionLicence(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.racine = Path(self.temp.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=self.racine, check=True)
        (self.racine / ".pmzilla").mkdir()
        (self.racine / ".pmzilla" / "identifiants.txt").write_text(ID + "\n", encoding="utf-8")
        variable = mock.patch.dict(os.environ, {"PMZILLA_LAB_WORKSPACE": str(self.racine)})
        variable.start()
        self.addCleanup(variable.stop)

    def ecrire(self, nom, texte):
        chemin = self.racine / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        subprocess.run(["git", "add", nom], cwd=self.racine, check=True)

    def resultats(self):
        """Both modes used by the guards: tracked files and a generated tree."""
        return {"tracked": ip.chercher(self.racine, ip.EXCLUS_PAR_DEFAUT), "tree": ip.chercher_arbre(self.racine, self.racine)}

    def affirmer(self, nom, lignes):
        for mode, trouves in self.resultats().items():
            with self.subTest(mode=mode):
                self.assertEqual(trouves.get(nom, []), lignes)

    def test_exact_sentence_at_the_end_of_readme_passes(self):
        for fin in ("\n", ""):
            with self.subTest(final_newline=fin):
                self.ecrire("README.md", AVANT + PHRASE + fin)
                self.affirmer("README.md", [])

    def test_modified_sentence_is_reported(self):
        variantes = {"word changed": PHRASE.replace("may read", "may copy"), "text before": "Note: " + PHRASE,
                     "text after": PHRASE + " Contact " + ID + ".", "trailing space": PHRASE + " ",
                     "other year": PHRASE.replace("2026", "2027"), "other case": PHRASE.replace(ID, ID.upper()),
                     "final dot removed": PHRASE[:-1]}
        for nom, ligne in variantes.items():
            with self.subTest(nom):
                self.ecrire("README.md", AVANT + ligne + "\n")
                self.affirmer("README.md", [5])

    def test_sentence_elsewhere_than_the_end_is_reported(self):
        self.ecrire("README.md", "# Title\n\n" + PHRASE + "\n\nmore text\n")
        self.affirmer("README.md", [3])

    def test_a_second_copy_is_reported(self):
        self.ecrire("README.md", PHRASE + "\n\ntext\n\n" + PHRASE + "\n")
        self.affirmer("README.md", [1])

    def test_other_identifier_line_of_readme_is_still_reported(self):
        self.ecrire("README.md", "by " + ID + "\n\n" + PHRASE + "\n")
        self.affirmer("README.md", [1])

    def test_exact_sentence_in_another_file_is_reported(self):
        for nom in ("docs/README.md", "docs/a.md", "readme.txt", "NOTICE.md"):
            with self.subTest(nom):
                self.ecrire(nom, AVANT + PHRASE + "\n")
                self.affirmer(nom, [5])

    def test_message_file_mode_keeps_reporting_it(self):
        self.ecrire("message.txt", PHRASE + "\n")
        chemin = self.racine / "message.txt"
        self.assertEqual(ip.chercher_dans_un_fichier(chemin, [ID]), {str(chemin): [1]})


class ReadmeReel(unittest.TestCase):
    def test_readme_ends_with_the_copyright_sentence(self):
        lignes = (RACINE_REELLE / "README.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lignes[-1], PHRASE)


if __name__ == "__main__":
    unittest.main()
