"""
Branche fix/porte-nouvelle (décision de l'auteur du 12/12 13:29, retrait du worktree après la poussée) : APRÈS UNE POUSSÉE VERTE, pousser_main.sh RETIRE LE WORKTREE DE LA BRANCHE.

Contrat posé par ce test :
  - après une poussée (ou une fusion) réussie : `git worktree remove` SANS --force du worktree qui porte la branche, puis `git branch -d` (jamais -D) ; le code de sortie reste 0 ;
  - un worktree modifié (fichier suivi) ou avec un fichier non suivi est GARDÉ, intact : une ligne tabulée (date, branche, chemin, cause) est ajoutée à <donnees>/trunk/worktrees-gardes.tsv, la branche locale reste, le code reste 0,
    jamais de --force ni de reset ; la poussée, elle, a eu lieu ;
  - aucun worktree ne porte la branche : rien n'est retiré, aucune ligne ; jamais le worktree principal, jamais main ;
  - rien en mode revert ni revert-au-vert, rien après un refus ; aucune ligne imprimée ne nomme la branche.

    uv run python tests/outils_figes_worktree/test_enveloppe_retrait_worktree.py
"""
import os
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import test_enveloppe_pousser_main as tp  # noqa: E402


class Commun:
    """Aides communes aux deux bancs (le banc est l'autre parent)."""

    def poser_worktree(self, branche, nom="wt-branche"):
        chemin = self.base / nom
        self.git("worktree", "add", "-q", str(chemin), branche)
        return chemin.resolve()

    def liste_worktrees(self):
        return [l[len("worktree "):] for l in self.git("worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]

    def branche_existe(self, branche):
        return self.git("for-each-ref", f"refs/heads/{branche}") != ""

    def lignes_gardees(self):
        p = self.donnees / "trunk" / "worktrees-gardes.tsv"
        return [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []

    def assert_retire(self, chemin, branche, r):
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(chemin.exists(), "le worktree doit être retiré")
        self.assertNotIn(str(chemin), [str(Path(w).resolve()) for w in self.liste_worktrees()])
        self.assertFalse(self.branche_existe(branche), "la branche fusionnée doit être supprimée (git branch -d)")
        self.assertEqual(self.lignes_gardees(), [])
        self.assertTrue(self.workspace.is_dir(), "le worktree principal reste")
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD"), "main")
        self.assertNotIn(branche, r.stdout + r.stderr, "le nom de la branche est imprimé")

    def assert_garde(self, chemin, branche, r, fichier, contenu):
        self.assertEqual(r.returncode, 0, "un worktree gardé ne change jamais le code de sortie : " + r.stdout + r.stderr)
        self.assertTrue(chemin.is_dir(), "le worktree modifié est gardé")
        self.assertEqual((chemin / fichier).read_text(encoding="utf-8"), contenu, "le contenu local est intact (ni --force ni reset)")
        self.assertTrue(self.branche_existe(branche), "la branche d'un worktree gardé reste")
        lignes = self.lignes_gardees()
        self.assertEqual(len(lignes), 1, lignes)
        champs = lignes[0].split("\t")
        self.assertEqual(len(champs), 4, lignes)
        self.assertRegex(champs[0], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(champs[1], branche)
        self.assertEqual(Path(champs[2]).resolve(), chemin)
        self.assertTrue(champs[3].strip(), "la cause est écrite")
        self.assertNotIn(branche, r.stdout + r.stderr, "le nom de la branche est imprimé")


class PousserMain(Commun, tp.Banc):
    def setUp(self):
        super().setUp()
        self.prets()
        self.chemin = self.poser_worktree(tp.BRANCHE)

    def test_apres_une_poussee_verte_le_worktree_est_retire_puis_la_branche_supprimee(self):
        r = self.va(tp.BRANCHE)
        self.pousse(r)
        self.assert_retire(self.chemin, tp.BRANCHE, r)

    def test_un_fichier_suivi_modifie_garde_le_worktree_avec_sa_ligne_et_le_code_0(self):
        (self.chemin / "tools" / "exemple.py").write_text("x = 'modifié à la main'\n", encoding="utf-8")
        r = self.va(tp.BRANCHE)
        self.pousse(r)
        self.assert_garde(self.chemin, tp.BRANCHE, r, "tools/exemple.py", "x = 'modifié à la main'\n")

    def test_un_fichier_non_suivi_garde_le_worktree_avec_sa_ligne_et_le_code_0(self):
        (self.chemin / "brouillon.txt").write_text("à garder\n", encoding="utf-8")
        r = self.va(tp.BRANCHE)
        self.pousse(r)
        self.assert_garde(self.chemin, tp.BRANCHE, r, "brouillon.txt", "à garder\n")

    def test_aucun_worktree_pour_la_branche_rien_n_est_retire_et_aucune_ligne(self):
        self.git("worktree", "remove", str(self.chemin))
        r = self.va(tp.BRANCHE)
        self.pousse(r)
        self.assertEqual(self.lignes_gardees(), [])
        self.assertTrue(self.workspace.is_dir())

    def test_le_worktree_principal_n_est_jamais_retire_meme_porteur_de_la_branche(self):
        self.git("worktree", "remove", str(self.chemin))
        self.git("checkout", "-q", tp.BRANCHE)         # le dépôt principal porte la branche : l'enveloppe refuse (hors de main), rien ne bouge
        r = self.va(tp.BRANCHE)
        self.refus(r, 95)
        self.assertTrue(self.workspace.is_dir())
        self.assertTrue(self.branche_existe(tp.BRANCHE))

    def test_un_refus_ne_retire_rien(self):
        for dossier in ("ci/avant-poussee", "revue-poussee"):      # [16/12, D4] le relevé avant poussée remplace la sélection
            for f in (self.donnees / dossier).glob("*.json"):
                f.unlink()
        r = self.va(tp.BRANCHE)
        self.refus(r, 95)
        self.assertTrue(self.chemin.is_dir())
        self.assertTrue(self.branche_existe(tp.BRANCHE))
        self.assertEqual(self.lignes_gardees(), [])

    def test_la_poussee_refusee_par_l_origine_94_ne_retire_rien(self):
        self.base_origine_refuse()
        r = self.va(tp.BRANCHE)
        self.assertEqual(r.returncode, 94, r.stdout + r.stderr)
        self.assertTrue(self.chemin.is_dir())
        self.assertTrue(self.branche_existe(tp.BRANCHE))

    def base_origine_refuse(self):
        hook = self.base / "origine.git" / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)





if __name__ == "__main__":
    unittest.main()
