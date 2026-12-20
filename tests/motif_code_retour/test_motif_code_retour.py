"""
Tests de tools/motif_code_retour.py : garde-fou contre le motif `$?` des tests shell (#282).

    bash tests/run_all.sh motif_code_retour

Motif fautif (corps de #282) : `[ condition ]; SORTIE="..."; verifie "description" $?`.
Le `$?` transmis à `verifie` est celui de l'affectation, pas celui du test.
Les textes fautifs sont fabriqués dans les tests ; aucun fichier réel n'est modifié.
"""
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import motif_code_retour as mcr  # noqa: E402


class TestOccurrencesFautives(unittest.TestCase):
    """Cas fautifs du corps de l'issue : chacun doit être signalé avec son numéro de ligne."""

    def test_test_crochets_puis_affectation_puis_verifie(self):
        """Corps : `[ condition ]; SORTIE="..."; verifie "description" $?`."""
        ligne = '[ -f "$FICHIER" ]; SORTIE="$(cat "$FICHIER")"; verifie "le fichier existe" $?'
        self.assertEqual(mcr.occurrences(ligne + "\n"), [(1, ligne)])

    def test_commande_niee_puis_affectation_puis_verifie(self):
        """Corps : `! commande; SORTIE=...; verifie ... $?`."""
        ligne = '! grep -q interdit "$FICHIER"; SORTIE="$(cat "$FICHIER")"; verifie "rien d interdit" $?'
        self.assertEqual(mcr.occurrences(ligne + "\n"), [(1, ligne)])

    def test_numero_de_ligne_compte_depuis_un(self):
        """Interface : numéro de ligne à partir de 1, parmi des lignes sans motif."""
        fautive = '[ -d "$DOSSIER" ]; SORTIE="ok"; verifie "le dossier existe" $?'
        texte = "#!/bin/bash\nset -u\n\n" + fautive + "\necho fin\n"
        self.assertEqual(mcr.occurrences(texte), [(4, fautive)])

    def test_plusieurs_occurrences_dans_l_ordre(self):
        """Corps : « 15 lignes » dans un même fichier ; toutes doivent sortir, dans l'ordre des lignes."""
        a = '[ -f a ]; SORTIE="x"; verifie "a" $?'
        b = '! test -f b; SORTIE="y"; verifie "b" $?'
        texte = a + "\nsafe=1\n" + b + "\n"
        self.assertEqual(mcr.occurrences(texte), [(1, a), (3, b)])

    def test_ligne_rendue_telle_quelle_avec_indentation(self):
        """Interface : la ligne est rendue « telle quelle », indentation comprise."""
        ligne = '    [ -x "$OUTIL" ]; SORTIE="1"; verifie "outil executable" $?'
        self.assertEqual(mcr.occurrences("f() {\n" + ligne + "\n}\n"), [(2, ligne)])

    def test_texte_sans_retour_final(self):
        """Interface : un texte sans saut de ligne final est lu de la même façon."""
        ligne = '[ -f a ]; SORTIE="x"; verifie "a" $?'
        self.assertEqual(mcr.occurrences(ligne), [(1, ligne)])


class TestFormesSures(unittest.TestCase):
    """Formes sûres du corps : aucune occurrence attendue."""

    def test_code_garde_juste_apres_le_test(self):
        """Corps : `[ condition ]; rc=$?; SORTIE="..."; verifie "..." $rc`."""
        texte = '[ -f "$F" ]; rc=$?; SORTIE="$(cat "$F")"; verifie "le fichier existe" $rc\n'
        self.assertEqual(mcr.occurrences(texte), [])

    def test_code_garde_apres_commande_niee(self):
        """Corps : la forme sûre vaut aussi pour `! commande`."""
        texte = '! grep -q interdit "$F"; rc=$?; SORTIE="x"; verifie "rien d interdit" $rc\n'
        self.assertEqual(mcr.occurrences(texte), [])

    def test_affectation_faite_avant_le_test(self):
        """Corps : « affecter SORTIE avant le test » (comme run_worktree)."""
        texte = 'SORTIE="$(cat "$F")"; [ -f "$F" ]; verifie "le fichier existe" $?\n'
        self.assertEqual(mcr.occurrences(texte), [])

    def test_affectation_avant_le_test_sur_deux_lignes(self):
        """Corps : même forme sûre, l'affectation étant sur sa propre ligne."""
        texte = 'SORTIE="$(cat "$F")"\n[ -f "$F" ]; verifie "le fichier existe" $?\n'
        self.assertEqual(mcr.occurrences(texte), [])

    def test_verifie_directement_apres_le_test(self):
        """Corps : le `$?` fautif est « celui de l'affectation » ; sans affectation, c'est celui du test."""
        texte = '[ -f "$F" ]; verifie "le fichier existe" $?\n'
        self.assertEqual(mcr.occurrences(texte), [])

    def test_texte_vide_et_sans_motif(self):
        """Corps : un script sans le motif n'a aucune occurrence."""
        self.assertEqual(mcr.occurrences(""), [])
        self.assertEqual(mcr.occurrences("#!/bin/bash\necho bonjour\n"), [])

    def test_forme_sure_ne_masque_pas_la_fautive_voisine(self):
        """Corps : chaque occurrence compte ; une forme sûre voisine ne doit pas absorber la fautive."""
        sure = '[ -f a ]; rc=$?; SORTIE="x"; verifie "a" $rc'
        fautive = '[ -f b ]; SORTIE="y"; verifie "b" $?'
        self.assertEqual(mcr.occurrences(sure + "\n" + fautive + "\n"), [(2, fautive)])


class TestArbreReel(unittest.TestCase):
    def test_aucun_fichier_fautif_dans_l_arbre(self):
        """Garde-fou : aucun `*.sh` de tests/ ne porte le motif (corps : « corriger chaque occurrence »)."""
        fautifs = mcr.fichiers_fautifs(RACINE)
        details = []
        for reference in fautifs:
            chemin, _, numero = reference.rpartition(":")
            lignes = (RACINE / chemin).read_text(encoding="utf-8", errors="replace").splitlines()
            texte = lignes[int(numero) - 1].strip() if numero.isdigit() and int(numero) <= len(lignes) else ""
            details.append("%s : %s" % (reference, texte))
        self.assertEqual(
            fautifs, [],
            "Motif `$?` pris sur l'affectation au lieu du test (garder le code : rc=$?) :\n" + "\n".join(details),
        )


class TestFichiersFautifsRacineFactice(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.racine = Path(self._tmp.name)

    def _ecrire(self, relatif, contenu):
        chemin = self.racine / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(contenu, encoding="utf-8")

    def test_chemin_relatif_et_numero_de_ligne(self):
        """Interface : `<chemin relatif>:<ligne>` pour chaque occurrence."""
        self._ecrire("tests/alpha/test_alpha.sh", '#!/bin/bash\n[ -f a ]; SORTIE="x"; verifie "a" $?\n')
        self.assertEqual(mcr.fichiers_fautifs(self.racine), ["tests/alpha/test_alpha.sh:2"])

    def test_fichier_sain_non_signale(self):
        """Corps : les fichiers qui gardent le code ne sont pas fautifs."""
        self._ecrire("tests/beta/test_beta.sh", '[ -f a ]; rc=$?; SORTIE="x"; verifie "a" $rc\n')
        self.assertEqual(mcr.fichiers_fautifs(self.racine), [])

    def test_resultat_trie_et_une_entree_par_occurrence(self):
        """Interface : liste triée ; une entrée par occurrence, plusieurs par fichier possibles."""
        fautive = '[ -f a ]; SORTIE="x"; verifie "a" $?\n'
        self._ecrire("tests/zeta/test_zeta.sh", fautive)
        self._ecrire("tests/alpha/test_alpha.sh", "echo debut\n" + fautive + fautive)
        self.assertEqual(
            mcr.fichiers_fautifs(self.racine),
            ["tests/alpha/test_alpha.sh:2", "tests/alpha/test_alpha.sh:3", "tests/zeta/test_zeta.sh:1"],
        )

    def test_seuls_les_sh_sous_tests_sont_lus(self):
        """Interface : « les `*.sh` sous `racine/tests/` » ; ni les autres extensions ni les autres dossiers."""
        fautive = '[ -f a ]; SORTIE="x"; verifie "a" $?\n'
        self._ecrire("tests/gamma/notes.txt", fautive)
        self._ecrire("tests/gamma/test_gamma.py", fautive)
        self._ecrire("tools/outil.sh", fautive)
        self._ecrire("tests/gamma/test_gamma.sh", "echo propre\n")
        self.assertEqual(mcr.fichiers_fautifs(self.racine), [])

    def test_sous_dossiers_profonds_parcourus(self):
        """Interface : `*.sh` « sous » tests/, à toute profondeur."""
        self._ecrire("tests/a/b/c/test_profond.sh", '[ -f a ]; SORTIE="x"; verifie "a" $?\n')
        self.assertEqual(mcr.fichiers_fautifs(self.racine), ["tests/a/b/c/test_profond.sh:1"])


if __name__ == "__main__":
    unittest.main()
