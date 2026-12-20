"""routes-gardes-sensibles, tâche 5.1 (D6, R-20261201-11 (5), (6), (7)) : la section 17 de docs/pmzilla/orchestration.md porte les quatre points de la liste de contrôle de la revue Opus complète et les routes
des gardes (A), de la classe sensible et des tests modifiés ; la garde d'écriture Jira reste à l'auteur.

    bash tests/run_all.sh pilot

orchestration.md est exclu de l'édition publique (manifeste) : les cas sautent quand il est absent ; dans le dépôt privé ils tournent. Écrit avant le texte, vu rouge.
"""
import re
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs" / "pmzilla"
SANS_ORCHESTRATION = unittest.skipUnless((DOCS / "orchestration.md").is_file(), "docs/pmzilla/orchestration.md absent (exclu de l'édition publique)")


def section_17():
    texte = (DOCS / "orchestration.md").read_text(encoding="utf-8")
    debut = texte.index("## 17. ")
    fin = texte.index("## 18. ")
    return texte[debut:fin]


@SANS_ORCHESTRATION
class ListeDeControleDeLaRevueComplete(unittest.TestCase):
    POINTS = (
        "the mutants run against the tests of each (A) guard touched are listed in the report and each one is killed",
        "each removed or loosened assertion and each removed test is reviewed test by test",
        "whether the diff can reach Jira outside the client",
        "the reason of each element added to or removed from `MODULES_HTTP`",
    )

    def test_les_quatre_points_sont_dans_la_section_17(self):
        texte = " ".join(section_17().split())
        for point in self.POINTS:
            with self.subTest(point):
                self.assertIn(point, texte)

    def test_la_section_dit_les_routes_et_la_garde_jira_gardee_par_l_auteur(self):
        texte = " ".join(section_17().split())
        # R-20261213-07 : les noms de causes de l'ancien train ne sont plus dits ; la garde Jira reste, avec sa règle de non-abaissement
        for attendu in ("`GARDE_JIRA`", "`TESTS_GARDE_JIRA`", "`MODULES_HTTP`", "a lowering of the Jira read-only protection stays refused to every envelope and goes back to the author", "every real Jira command stays with the author"):
            with self.subTest(attendu):
                self.assertIn(attendu, texte)

    def test_la_section_17_reste_avant_la_section_18(self):
        self.assertTrue(re.match(r"## 17\. ", section_17()))


if __name__ == "__main__":
    unittest.main()
