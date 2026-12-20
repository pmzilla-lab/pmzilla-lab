"""Route de fin de /start, /close, /batch et /pilot (R-20261118-03, R-20261118-05 (2), puis le retrait de l'ancien : change test-strategy-old-removal, R-20261210-76, R-20261211-13).
Avant le retrait, la route se séparait selon le genre de fichier juge : inscription par la session, ou commande de fin de l'auteur. Le train et son script sont retirés : la branche est remise à Janus
(passe locale avant la poussée, revue d'Argus d'abord pour un chemin sensible, puis `pousser_main.sh`) ; une branche qui touche `.claude/` ou un `CLAUDE.md` attend le geste de l'auteur (route R2, code 92).
Les commandes sont du texte lu par le modèle : le test lit leurs fichiers. Ce fichier est aligné sur les textes du geste sur `.claude/` : rouge tant que ce geste n'est pas fait, vert après lui.
Assertion modifiée sous feat/ts-retrait-ancien (change test-strategy-old-removal, geste .claude/ du retrait) : chaque assertion retirée ou remplacée est listée pour Argus (fichier de Pénélope, brouillons/).

    python3 -m unittest discover -s tests/workflow_commands -v
"""
import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
COMMANDES = RACINE / ".claude" / "commands"
REMISE = "branch is handed to Janus (local run before the push, the review of Argus first for a sensitive path, then `pousser_main.sh`)"
ATTENTE_DE_L_AUTEUR = "a branch that touches `.claude/` or a `CLAUDE.md` waits for the author's gesture (route R2, code 92)"
TOUTES = ("implement", "close", "add-books", "next", "start", "batch", "doctor", "pilot", "context")


def entete_et_corps(nom: str) -> tuple[str, str]:
    morceaux = (COMMANDES / f"{nom}.md").read_text(encoding="utf-8").split("---", 2)
    return morceaux[1], morceaux[2]


def etape_de_passation(nom: str) -> str:
    """Le paragraphe de la route de fin : l'étape « Hand over » (début de paragraphe), pas les mentions d'ailleurs dans la commande."""
    corps = entete_et_corps(nom)[1]
    if nom == "start":
        return corps.split("## 5. Hand over", 1)[1].split("\n## ", 1)[0]
    return next(l for l in corps.splitlines() if l.startswith("8. **Hand over.**"))


def route_de(nom: str) -> str:
    """Le texte qui donne la route de fin : la passation de /start et /close, tout le corps de /batch, /pilot et /implement."""
    return etape_de_passation(nom) if nom in ("start", "close") else entete_et_corps(nom)[1]


class RouteDeFin(unittest.TestCase):
    def test_la_branche_est_remise_a_janus(self):
        for nom in ("start", "close", "batch", "pilot", "implement"):
            texte = route_de(nom)
            with self.subTest(commande=nom):
                self.assertIn(REMISE, texte)
                self.assertIn("docs/pmzilla/regles-processus.md", texte)
                if nom != "implement":
                    self.assertIn("R1 to R3", texte)   # Assertion modifiée sous feat/ts-retrait-ancien (change test-strategy-old-removal, geste .claude/ du retrait) : la phrase de /implement cite la règle R2 seule (« by rule R2 ») ; les quatre autres citent R1 à R3, comme avant.
        self.assertIn("section 17", etape_de_passation("start"))   # le renvoi nomme le document de la route ; son nom n'est pas écrit ici (fichier exclu de l'édition, test publié)

    def test_la_branche_qui_touche_claude_ou_claude_md_attend_le_geste_de_l_auteur(self):
        for nom in ("start", "close", "batch", "pilot", "implement"):
            with self.subTest(commande=nom):
                self.assertIn(ATTENTE_DE_L_AUTEUR, route_de(nom))

    def test_la_session_ne_lance_rien_de_la_fin(self):
        for nom in ("start", "close"):
            with self.subTest(commande=nom):
                self.assertRegex(etape_de_passation(nom), r"(?i)run none of it")
        with self.subTest(commande="implement"):
            self.assertRegex(entete_et_corps("implement")[1], r"(?i)not run")   # « the finishing route, not run »


    def test_aucune_commande_ne_donne_une_inscription_sans_revue(self):
        for nom in ("start", "close"):
            with self.subTest(commande=nom):
                self.assertNotIn("--revue non-requise", entete_et_corps(nom)[1])

    def test_la_commande_n_inscrit_rien_elle_meme(self):
        """Assertion modifiée sous feat/ts-retrait-ancien (change test-strategy-old-removal, geste .claude/ du retrait) : avant, l'inscription était celle de la session qui orchestre et aucune commande ne pré-approuvait le train. Il n'y a plus d'inscription : ni en-tête ni corps n'en parlent."""
        for nom in ("start", "close"):
            entete, corps = entete_et_corps(nom)
            with self.subTest(commande=nom):
                self.assertNotRegex(corps, r"(?i)registered by the orchestrating session")
                self.assertNotRegex(corps, r"(?m)^[0-9]+\. .*\brun `python3 -I tools/")

    def test_les_interdits_de_fin_restent(self):
        """Plus strict, pas plus lâche : la session ne pousse ni ne fusionne (règle B1), et la liste des Never le dit dans chacune des cinq commandes."""
        for nom in ("start", "close", "implement", "batch", "pilot"):
            apres = entete_et_corps(nom)[1].split("## Never", 1)[1]
            with self.subTest(commande=nom):
                self.assertIn("Push or merge (rule B1 of `docs/pmzilla/regles-processus.md`): the push of `main` is Janus's, through the frozen envelopes.", apres)


if __name__ == "__main__":
    unittest.main()
