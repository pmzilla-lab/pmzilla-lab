"""
Branche fix/porte-nouvelle (décision de l'auteur du 12/12 12:33, R-20261212-31 et -33, question 2) : L'ENVELOPPE pousser_main.sh PREND LE VERROU DE FIN.

  - pousser_main.sh prend le verrou de fin (le dossier pmzilla-fin-en-cours du dossier Git commun, avec son fichier pid : le format de tools/finish_lock.sh) AVANT la fusion et le
    garde jusqu'à la fin de la poussée et du dossier d'exécution ;
  - le contrôle du masquage (porte_masquage.py, lancé par pousser_main.sh) le voit pris pendant la poussée : le pid du verrou est celui d'un processus vivant ;
  - le verrou est libéré sur toute sortie, réussie ou en erreur (refus 95 après sa prise, poussée refusée 94) ; jamais de verrou laissé après la sortie de l'enveloppe.

La porte du masquage : porte_masquage.py verifier <branche> --json (contrat du vrai outil : code 0 conforme, 1 refusée, 4 impossible ; doublure dans aide_porte_nouvelle.py). Aucun test existant n'est modifié : le banc est celui de test_enveloppe_pousser_main.py.

    uv run python tests/outils_figes_worktree/test_enveloppe_verrou_de_fin.py
"""
import os
import stat
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import test_enveloppe_pousser_main as tp  # noqa: E402
import aide_porte_nouvelle as aide  # noqa: E402

VERROU = "pmzilla-fin-en-cours"
SONDE_VERROU = '''d="{ws}/.git/pmzilla-fin-en-cours"
etat=absent
if [ -d "$d" ]; then etat=mort; kill -0 "$(cat "$d/pid" 2>/dev/null)" 2>/dev/null && etat=vivant; fi
echo "$1 $etat" >> "{aux}/verrou-run.txt"
'''
def refuser_la_poussee(origine: Path):
    crochet = origine / "hooks" / "pre-receive"
    crochet.parent.mkdir(parents=True, exist_ok=True)
    crochet.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    crochet.chmod(crochet.stat().st_mode | stat.S_IXUSR)


class VerrouTronc(tp.Banc):
    def setUp(self):
        super().setUp()
        aide.poser_pousser_main(self)
        copie = self.figes / "copie" / "tools" / "run_worktree.sh"
        texte = copie.read_text(encoding="utf-8").split("\n", 1)
        copie.write_text(texte[0] + "\n" + SONDE_VERROU.format(ws=str(self.workspace), aux=str(self.aux)) + texte[1], encoding="utf-8")
        self.releve()
        self.prets()

    def verrou(self):
        return (self.workspace / ".git" / VERROU).exists()

    def etats_run(self):
        p = self.aux / "verrou-run.txt"
        return p.read_text(encoding="utf-8").splitlines() if p.exists() else []

    def test_le_verrou_est_tenu_par_un_processus_vivant_pendant_le_dossier_d_execution_puis_libere(self):
        r = self.va(tp.BRANCHE)
        self.assertEqual(r.returncode, 0, self.sortie(r))
        self.assertIn("update vivant", self.etats_run(), self.etats_run())
        self.assertFalse(self.verrou(), "le verrou est libéré à la sortie réussie")

    def test_le_verrou_est_libere_quand_la_poussee_est_refusee_94(self):
        refuser_la_poussee(self.base / "origine.git")
        r = self.va(tp.BRANCHE)
        self.assertEqual(r.returncode, 94, self.sortie(r))
        self.assertFalse(self.verrou(), "le verrou est libéré sur la poussée refusée")

    def test_le_verrou_est_libere_apres_un_refus_95(self):
        import shutil
        shutil.rmtree(self.donnees / "ci" / "avant-poussee")     # [16/12, D4] le relevé manque : refus 95 (après la prise du verrou)
        r = self.va(tp.BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertFalse(self.verrou(), "aucun verrou après un refus")

    def test_un_verrou_vivant_d_autrui_n_est_ni_pris_ni_retire(self):
        d = self.workspace / ".git" / VERROU
        d.mkdir()
        (d / "pid").write_text(str(os.getpid()) + "\n", encoding="utf-8")
        r = self.va(tp.BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertTrue(d.is_dir() and (d / "pid").read_text(encoding="utf-8").strip() == str(os.getpid()), "le verrou de l'autre est intact")



if __name__ == "__main__":
    unittest.main()
