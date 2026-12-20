"""reduire-gestes-auteur-session, D9 : les règles C16 (le relais) et A4 complétée (gabarit, journal, simulation) de docs/pmzilla/regles-processus.md et la ligne de l'enveloppe avec
`--delai-suite` de la section 13 de docs/pmzilla/orchestration.md portent leurs phrases clés.

    bash tests/run_all.sh pilot

Les deux fichiers sont exclus de l'édition publique (manifeste) : les cas sautent quand ils sont absents.
"""
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs" / "pmzilla"
REGLES, ORCHESTRATION = DOCS / "regles-processus.md", DOCS / "orchestration.md"


def ligne(fichier: Path, debut: str) -> str:
    for texte in fichier.read_text(encoding="utf-8").splitlines():
        if texte.startswith(debut):
            return " ".join(texte.split())
    raise AssertionError(f"ligne absente : {debut}")


@unittest.skipUnless(REGLES.is_file(), "docs/pmzilla/regles-processus.md absent (exclu de l'édition publique)")
class Regles(unittest.TestCase):
    def test_c16_le_relais(self):
        texte = ligne(REGLES, "| C16 |")
        # R-20261213-42 : la relance de session est supprimée ; la règle ne parle plus de redémarrage, de « reprends le relais » ni de reprendre.
        for phrase in ("safety net", "threshold 80 % of context, R-20261207-48", "R-20261209-08", "tools/relais_session.py ecrire --notes", "the automatic compaction of the current session takes over",
                       "The session is never restarted and no new session is opened", "R-20261213-42", "R-20261205-36 (7)", "R-20261205-45 G7", "R-20261206-118"):
            with self.subTest(phrase):
                self.assertIn(phrase, texte)
        for retiree in ("restart its own session", "`reprends le relais`", "tools/relais_session.py reprendre"):
            with self.subTest(absente=retiree):
                self.assertNotIn(retiree, texte)

    def test_a4_gabarit_journal_et_simulation(self):
        texte = ligne(REGLES, "| A4 |")
        for phrase in ("tools/etapes/modele-geste.zsh", "<nom>.log", "`faire`", "tools/simulation_geste.py", "simulation : verte", "the author writes at most \"fait\"",
                       "reviewed on Opus", "R-20261205-45 G3, G6"):
            with self.subTest(phrase):
                self.assertIn(phrase, texte)


@unittest.skipUnless(ORCHESTRATION.is_file(), "docs/pmzilla/orchestration.md absent (exclu de l'édition publique)")
class Orchestration(unittest.TestCase):
    def test_la_ligne_de_l_enveloppe_porte_le_delai_par_suite(self):
        texte = " ".join(ORCHESTRATION.read_text(encoding="utf-8").split())
        for phrase in ("run --delai-suite <n> --travail --worktree", "run_all : délai par suite transmis au conteneur : <n> s", "RUN_ALL_SUITE_TIMEOUT", "R-20261205-35 (4)"):
            with self.subTest(phrase):
                self.assertIn(phrase, texte)


if __name__ == "__main__":
    unittest.main()
