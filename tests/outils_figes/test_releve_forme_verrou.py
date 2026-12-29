"""
Verrou du module de lecture, côté enveloppe (change guard-delegation-colima-pinned-shape, tâche 1.10 ; N12 de la revue f6c470f4f ; design D6 (c)). Écrits AVANT le code, depuis la spec seule.
L'arbre extrait du commit vérifié doit porter tools/releve_forme.py ET tools/releve_forme.py.lock comme fichiers ordinaires (absent ou lien : 95 « extraction du commit vérifié impossible »),
faux uv non appelé, dossier temporaire retiré. Faux uv, doublures du module et de db : aucune connexion, jamais le vrai Trousseau.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh outils_figes

Hypothèses (H-n) :
 - H-13 : le contrôle du verrou suit l'extraction et précède tout appel de uv ; le verrou d'essai est un fichier texte quelconque (son contenu n'est pas lu par l'enveloppe) ;
 - H-14 : un verrou « lien » est un lien symbolique commité dans la copie épinglée (git archive le restitue en lien).
Remplace : rien. Les tests existants de test_releve_forme.py et test_releve_forme_extraction.py commitent un module sans verrou : leur setUp devra ajouter le verrou quand le code N12 arrive (signalé à Ulysse et Argus, non modifiés ici).
"""
import os
import stat
import unittest

import test_gestes_delegues as d
import test_releve_forme as rf
from test_releve_forme_extraction import FAUX_UV, MODULE

base = d.base
L95 = d.L95
EXTRACTION = "extraction du commit vérifié impossible"


class VerrouDuCommitVerifie(d.Delegue):
    def setUp(self):
        super().setUp()
        git = base.git
        git("checkout", "-q", "--detach", self.c3, cwd=self.pinned)
        self.ecrire(self.pinned / ".gitignore", "__pycache__/\n*.pyc\n")
        self.ecrire(self.pinned / "tools" / "releves_forme.txt", rf.LISTE)
        self.ecrire(self.pinned / "tools" / "releve_forme.py", MODULE.format(aux=self.aux))
        self.ecrire(self.pinned / "tools" / "releve_forme.py.lock", "version = 1\n")
        self.ecrire(self.pinned / "tools" / "db.py", rf.FAUX_DB)
        git("add", "-A", cwd=self.pinned)
        git("commit", "-q", "-m", "releve", cwd=self.pinned)
        git("merge", "-q", "--ff-only", git("rev-parse", "HEAD", cwd=self.pinned), cwd=self.workspace)
        uv = self.maison / ".local" / "bin" / "uv"
        self.ecrire(uv, FAUX_UV.format(aux=self.aux, pinned=self.pinned, python=base.sys.executable))
        uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
        self.releve()

    def avance_main(self, message):
        base.git("commit", "-q", "-m", message, cwd=self.pinned)
        base.git("merge", "-q", "--ff-only", base.git("rev-parse", "HEAD", cwd=self.pinned), cwd=self.workspace)

    def refuse_en_95_sans_uv(self):
        r = self.lance_gestes("releve-forme", "forme-essai")
        self.verifie(r, 95, L95.format(EXTRACTION), "releve-forme", cause=EXTRACTION, notifications=1)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr.count("\n"), 1, r.stderr)
        self.assertFalse((self.aux / "trace-uv-args.txt").exists(), "uv a été appelé")
        self.assertFalse((self.aux / "trace-releve.json").exists(), "le module a été lancé")
        self.assertFalse(list(self.maison.glob("**/releve-forme.*")), "un dossier temporaire reste")

    def test_temoin_le_verrou_present_comme_fichier_ordinaire_le_module_est_lance(self):
        r = self.lance_gestes("releve-forme", "forme-essai")
        self.verifie(r, 0, d.L0.format("releve-forme"), "releve-forme", notifications=1)
        self.assertIn("table essai.table_a", r.stdout)

    def test_n12_verrou_absent_du_commit_verifie_95_uv_non_appele(self):
        base.git("rm", "-q", "tools/releve_forme.py.lock", cwd=self.pinned)
        self.avance_main("verrou retire")
        self.refuse_en_95_sans_uv()

    def test_n12_verrou_lien_symbolique_95_uv_non_appele(self):
        base.git("rm", "-q", "tools/releve_forme.py.lock", cwd=self.pinned)
        os.symlink("db.py", self.pinned / "tools" / "releve_forme.py.lock")
        base.git("add", "tools/releve_forme.py.lock", cwd=self.pinned)
        self.avance_main("verrou en lien")
        self.refuse_en_95_sans_uv()

    def test_n12_verrou_absent_du_disque_mais_present_dans_le_commit_le_module_est_lance(self):
        # le disque de la copie n'est jamais lu après les contrôles : seul le commit vérifié décide
        base.git("update-index", "--assume-unchanged", "tools/releve_forme.py.lock", cwd=self.pinned)
        (self.pinned / "tools" / "releve_forme.py.lock").unlink()
        r = self.lance_gestes("releve-forme", "forme-essai")
        self.verifie(r, 0, d.L0.format("releve-forme"), "releve-forme", notifications=1)


if __name__ == "__main__":
    unittest.main()
