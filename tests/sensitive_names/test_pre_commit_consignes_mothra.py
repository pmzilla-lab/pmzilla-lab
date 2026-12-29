"""Garde des noms sur les consignes de Mothra (change guard-claude-md-split, tâche 2.2, scénario Copied name de la spec mothra-tooling) : le crochet pre-commit refuse un mothra/CLAUDE.md
ou un mothra/docs/session.md indexé qui porte un nom d'une liste fictive ou de l'extrait fictif des équipes, et ne nomme ni le nom ni le texte de la ligne.

Dépôt Git temporaire, listes fictives (noms inventés) ; la vraie liste et le vrai extrait ne sont jamais lus ; aucun appel à Claude. Le crochet est lancé comme le fait tests/hooks/test_pre_commit.sh (python3 <crochet>).
Ce cas passe avant le code : le crochet examine déjà tous les fichiers indexés ; le test garde le scénario contre une exclusion future du dossier mothra/ (pas de rouge attendu).

    python3 -W ignore -m unittest discover -s tests/sensitive_names -p "test_pre_commit_consignes_mothra.py" -q
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "tools" / "hooks" / "pre-commit"
NOM_LISTE = "Zorglubia"
NOM_EXTRAIT = "Quarkonaute"
EXTRAIT = f"extracted_on: '2026-10-19'\nreferential_teams:\n- name: {NOM_EXTRAIT}\n  jira_team_ids: []\n  without_identifier: true\n  type: null\ncatalogue_teams: []\n"
FICHIERS = ("mothra/CLAUDE.md", "mothra/docs/session.md")


class NomsDansLesConsignesDeMothra(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = Path(tmp.name).resolve()
        self.repo = self.lab / "workspace"
        (self.repo / "Flux-Lab").mkdir(parents=True)
        (self.repo / "Flux-Lab" / "noms-sensibles.txt").write_text(NOM_LISTE + "\n", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("PMZILLA_", "FINISH_LOCK"))}
        self.env.update({"PMZILLA_LAB_WORKSPACE": str(self.repo), "HOME": str(self.lab), "GIT_CONFIG_NOSYSTEM": "1"})
        self.git("init", "-q", "-b", "main", ".")
        self.git("config", "user.email", "t@example.org")
        self.git("config", "user.name", "t")

    def git(self, *args):
        r = subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def indexer(self, relatif, texte):
        chemin = self.repo / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        self.git("add", relatif)

    def crochet(self):
        return subprocess.run([sys.executable, str(HOOK)], cwd=self.repo, capture_output=True, text=True, env=self.env)

    def refus(self, relatif, texte, nom):
        self.indexer(relatif, texte)
        r = self.crochet()
        sortie = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, sortie)
        self.assertIn(f"{relatif}, ligne 2", sortie)
        self.assertNotIn(nom, sortie)
        self.assertNotIn(nom.lower(), sortie.lower())
        self.assertNotIn("la phrase qui porte le nom", sortie)

    def test_un_nom_de_la_liste_dans_chaque_fichier_de_consignes_est_refuse(self):
        for relatif in FICHIERS:
            with self.subTest(fichier=relatif):
                self.git("reset", "-q")
                self.refus(relatif, f"ligne un\nla phrase qui porte le nom {NOM_LISTE} ici\n", NOM_LISTE)

    def test_un_nom_de_l_extrait_des_equipes_dans_chaque_fichier_de_consignes_est_refuse(self):
        (self.repo / "Flux-Lab" / "equipes-lisibles.yaml").write_text(EXTRAIT, encoding="utf-8")
        for relatif in FICHIERS:
            with self.subTest(fichier=relatif):
                self.git("reset", "-q")
                self.refus(relatif, f"ligne un\nla phrase qui porte le nom {NOM_EXTRAIT} ici\n", NOM_EXTRAIT)

    def test_des_consignes_propres_passent(self):
        for relatif in FICHIERS:
            with self.subTest(fichier=relatif):
                self.git("reset", "-q")
                self.indexer(relatif, "ligne un\nune phrase sans nom\n")
                r = self.crochet()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
