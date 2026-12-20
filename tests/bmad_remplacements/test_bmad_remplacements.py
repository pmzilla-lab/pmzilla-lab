"""
Tests de tools/bmad_remplacements.py : les remplacements imposés aux skills installés se rejouent après l'installeur.

    uv run python -m unittest discover -s tests/bmad_remplacements -v

Racine factice dans un dossier temporaire, textes génériques ; aucun appel réseau.
"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import bmad_remplacements as br  # noqa: E402

ANCIEN, NOUVEAU = "alpha-routes.md", "product-routes.md"


class TestRemplacements(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.racine = Path(self.temp.name).resolve()
        self.skill = self.racine / ".claude" / "skills" / "bmad-x" / "SKILL.md"
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text(f"Exemples : `{ANCIEN}`, `{ANCIEN}` et `autre.md`.\n", encoding="utf-8")
        self.regles = self.racine / ".pmzilla" / "remplacements-bmad.tsv"
        self.regles.parent.mkdir()
        # racine sans Git : le dossier de contenu du module partagé est donné par la variable (R-77)
        variable = mock.patch.dict(os.environ, {"PMZILLA_LAB_WORKSPACE": str(self.racine)})
        variable.start()
        self.addCleanup(variable.stop)
        self.regles.write_text(f"# commentaire\n\n.claude/skills/bmad-x/SKILL.md\t{ANCIEN}\t{NOUVEAU}\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def lancer(self, *options):
        sortie = io.StringIO()
        with redirect_stdout(sortie):
            code = br.main(["--racine", str(self.racine), *options])
        return code, sortie.getvalue()

    def test_remplace_toutes_les_occurrences(self):
        code, sortie = self.lancer()
        self.assertEqual(code, 0)
        self.assertEqual(self.skill.read_text(encoding="utf-8"), f"Exemples : `{NOUVEAU}`, `{NOUVEAU}` et `autre.md`.\n")
        self.assertIn("2 occurrence(s) remplacé", sortie)

    def test_check_n_ecrit_rien_et_sort_en_1(self):
        avant = self.skill.read_text(encoding="utf-8")
        code, sortie = self.lancer("--check")
        self.assertEqual(code, 1)
        self.assertEqual(self.skill.read_text(encoding="utf-8"), avant)
        self.assertIn("2 occurrence(s) à remplacer", sortie)

    def test_rejouer_ne_change_rien(self):
        self.lancer()
        code, sortie = self.lancer("--check")
        self.assertEqual(code, 0)
        self.assertIn("Aucun remplacement à faire", sortie)

    def test_la_sortie_ne_donne_pas_les_textes(self):
        _, sortie = self.lancer()
        self.assertNotIn(ANCIEN, sortie)
        self.assertNotIn(NOUVEAU, sortie)

    def test_fichier_absent_est_signale(self):
        self.skill.unlink()
        code, sortie = self.lancer("--check")
        self.assertEqual(code, 0)
        self.assertIn("Fichier absent : .claude/skills/bmad-x/SKILL.md", sortie)

    def test_regle_visant_un_skill_disparu_est_signalee_comme_perimee(self):
        """BMAD v7 retire des skills de la v6 : une règle qui vise un de leurs fichiers est périmée, signalée et comptée, sans rien casser."""
        self.regles.write_text(self.regles.read_text(encoding="utf-8")
                               + f".claude/skills/bmad-disparu/SKILL.md\t{ANCIEN}\t{NOUVEAU}\n"
                               + f".claude/skills/bmad-disparu/references/a.md\t{ANCIEN}\t{NOUVEAU}\n", encoding="utf-8")
        for options in (("--check",), ()):                          # --check d'abord : il n'écrit rien, l'appel suivant écrit
            with self.subTest(options=options):
                code, sortie = self.lancer(*options)
                self.assertEqual(code, 1 if options else 0)       # 1 : le remplacement de bmad-x reste à faire en --check
                self.assertIn("Fichier absent : .claude/skills/bmad-disparu/SKILL.md", sortie)
                self.assertIn("Règle(s) périmée(s) : 2 sur 2 fichier(s) absent(s)", sortie)
                self.assertNotIn(ANCIEN, sortie)

    def test_les_autres_regles_s_appliquent_malgre_une_regle_perimee(self):
        self.regles.write_text(f".claude/skills/bmad-disparu/SKILL.md\t{ANCIEN}\t{NOUVEAU}\n"
                               + self.regles.read_text(encoding="utf-8"), encoding="utf-8")
        code, sortie = self.lancer()
        self.assertEqual(code, 0)
        self.assertEqual(self.skill.read_text(encoding="utf-8"), f"Exemples : `{NOUVEAU}`, `{NOUVEAU}` et `autre.md`.\n")
        self.assertIn("Règle(s) périmée(s) : 1 sur 1 fichier(s) absent(s)", sortie)

    def test_aucune_regle_perimee_aucune_mention(self):
        _, sortie = self.lancer()
        self.assertNotIn("périmée", sortie)

    def test_sans_fichier_de_regles_rien_ne_casse(self):
        self.regles.unlink()
        code, sortie = self.lancer()
        self.assertEqual(code, 0)
        self.assertIn("Rien à rejouer", sortie)

    def test_ligne_mal_formee_arrete(self):
        self.regles.write_text("seulement\tdeux\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.lancer()


if __name__ == "__main__":
    unittest.main()
