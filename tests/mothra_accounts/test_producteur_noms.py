"""
Tests du producteur des noms jugés (tâche 10.4, décision L14) : `tools/judged_names_feed.py <chemin de la liste>` imprime, un par ligne, les noms
de la liste puis les noms distinctifs de l'extrait voisin (moins les noms génériques voisins), par `load_judged_names` seulement, pour le
serveur de Mothra qui ne peut pas appeler la source unique des noms.

    bash tests/run_all.sh mothra_accounts

Listes, noms et identifiants inventés (dossiers de mothra/server/test/listes/) ; aucune liste réelle n'est lue.
"""
from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import judged_names_feed as producteur  # noqa: E402
import sensitive_names  # noqa: E402

LISTES = RACINE / "mothra" / "server" / "test" / "listes"
AVEC_EXTRAIT = LISTES / "identifiants-avec-extrait" / "noms-sensibles.txt"
SANS_EXTRAIT = LISTES / "identifiants-sans-extrait" / "noms-sensibles.txt"
PRODUCTEUR = RACINE / "tools" / "judged_names_feed.py"

PHRASE_LISTE = "noms jugés : liste indisponible"
PHRASE_REELLE = "noms jugés : liste réelle refusée en session"


def lancer(*argv, env=None, dossier_autorise=None):
    """Un appel en processus de `main` : (code, sortie standard, sortie d'erreur)."""
    sortie, erreur = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        try:
            code = producteur.main([str(a) for a in argv], env={} if env is None else env, dossier_autorise=dossier_autorise)
        except SystemExit as arret:
            code = arret.code
    return code, sortie.getvalue(), erreur.getvalue()


class Sortie(unittest.TestCase):
    def test_les_noms_de_la_liste_puis_ceux_de_l_extrait_sans_les_generiques(self):
        code, sortie, erreur = lancer(AVEC_EXTRAIT)
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(sortie.splitlines(), ["Bluthfield", "XQ", "Quillonbrook"])
        self.assertNotIn("Tarnowsky", sortie)          # nom générique voisin
        self.assertNotIn("Platform", sortie)           # nom de l'extrait qui n'est pas distinctif
        self.assertTrue(sortie.endswith("\n"))

    def test_la_sortie_est_celle_de_load_judged_names_ligne_pour_ligne(self):
        for liste in (AVEC_EXTRAIT, SANS_EXTRAIT):
            with self.subTest(liste.parent.name):
                _code, sortie, _erreur = lancer(liste)
                self.assertEqual(sortie.splitlines(), sensitive_names.load_judged_names(liste))

    def test_sans_extrait_voisin_les_noms_de_la_liste_seuls_code_0(self):
        self.assertFalse((SANS_EXTRAIT.parent / sensitive_names.NOM_EXTRAIT).exists())
        code, sortie, erreur = lancer(SANS_EXTRAIT)
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(sortie.splitlines(), ["Bluthfield", "XQ"])

    def test_la_liste_existante_des_essais_du_serveur_se_lit_aussi(self):
        code, sortie, _erreur = lancer(LISTES / "noms-sensibles.txt")
        self.assertEqual(code, 0)
        self.assertEqual(sortie.splitlines(), ["Zorglub Martin", "abc", "Quentin Duval", "Nebula Crew"])

    def test_des_noms_non_ascii_sortent_tels_quels(self):
        with tempfile.TemporaryDirectory() as dossier:
            liste = Path(dossier) / "liste.txt"
            liste.write_text("Zoé Fictive\n", encoding="utf-8")
            code, sortie, _erreur = lancer(liste)
        self.assertEqual((code, sortie), (0, "Zoé Fictive\n"))


class ListeIndisponible(unittest.TestCase):
    def verifier(self, liste: Path, *interdits: str):
        code, sortie, erreur = lancer(liste)
        self.assertEqual(code, 3)
        self.assertEqual(sortie, "")
        self.assertEqual(erreur.strip(), PHRASE_LISTE)
        for interdit in interdits:
            self.assertNotIn(interdit, erreur)

    def test_liste_absente_code_3_sans_chemin_ni_nom(self):
        with tempfile.TemporaryDirectory() as dossier:
            self.verifier(Path(dossier) / "dossier-absent-qq" / "liste-absente.txt", "dossier-absent-qq", "liste-absente")

    def test_liste_illisible_code_3(self):
        with tempfile.TemporaryDirectory() as dossier:
            liste = Path(dossier) / "liste-invalide-qq.txt"
            liste.write_bytes(b"Bluthfield\n\xff\xfe\xfa\n")
            self.verifier(liste, "liste-invalide-qq", "Bluthfield")

    def test_liste_sans_aucun_nom_code_3(self):
        with tempfile.TemporaryDirectory() as dossier:
            liste = Path(dossier) / "liste-vide-qq.txt"
            liste.write_text("# commentaire seul\n\n", encoding="utf-8")
            self.verifier(liste, "liste-vide-qq")

    def test_un_dossier_a_la_place_de_la_liste_code_3(self):
        with tempfile.TemporaryDirectory() as dossier:
            self.verifier(Path(dossier), Path(dossier).name)


class SessionClaudeCode(unittest.TestCase):
    """En session, une liste hors du dossier des listes fictives est refusée avant toute lecture (code 4), liens compris (règle d'A-62)."""

    SESSION = {"CLAUDECODE": "1"}

    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.racine = Path(dossier.name).resolve()
        self.autorise = self.racine / "autorise"
        self.autorise.mkdir()
        self.ailleurs = self.racine / "ailleurs"
        self.ailleurs.mkdir()
        self.reelle = self.ailleurs / "liste-reelle-qq.txt"
        self.reelle.write_text("Bluthfield\n", encoding="utf-8")

    def refuse(self, chemin):
        code, sortie, erreur = lancer(chemin, env=self.SESSION, dossier_autorise=self.autorise)
        self.assertEqual(code, 4)
        self.assertEqual(sortie, "")
        self.assertEqual(erreur.strip(), PHRASE_REELLE)
        self.assertNotIn("liste-reelle-qq", erreur)
        self.assertNotIn("Bluthfield", erreur)

    def test_une_liste_hors_du_dossier_est_refusee(self):
        self.refuse(self.reelle)

    def test_refus_avant_toute_lecture_meme_pour_un_chemin_absent(self):
        self.refuse(self.ailleurs / "absente-qq.txt")        # un code 3 (liste absente) prouverait une lecture ou un test d'existence

    def test_un_lien_symbolique_vers_un_fichier_ailleurs_est_refuse(self):
        lien = self.autorise / "lien.txt"
        lien.symlink_to(self.reelle)
        self.refuse(lien)

    def test_un_lien_dur_vers_un_fichier_ailleurs_est_refuse(self):
        lien = self.autorise / "dur.txt"
        try:
            os.link(self.reelle, lien)
        except OSError as erreur:      # pragma: no cover : système de fichiers sans lien dur
            self.skipTest(f"lien dur impossible : {erreur.errno}")
        self.refuse(lien)

    def test_un_lien_hors_du_dossier_vers_une_liste_du_dossier_lit_l_extrait_du_chemin_reel(self):
        liste = self.autorise / "liste.txt"
        liste.write_text("Bluthfield\n", encoding="utf-8")
        (self.autorise / sensitive_names.NOM_EXTRAIT).write_text("referential_teams:\n  - name: Quillonbrook\n", encoding="utf-8")
        (self.ailleurs / sensitive_names.NOM_EXTRAIT).write_text("referential_teams:\n  - name: Zzyxfeld\n", encoding="utf-8")
        lien = self.ailleurs / "lien.txt"
        lien.symlink_to(liste)
        code, sortie, erreur = lancer(lien, env=self.SESSION, dossier_autorise=self.autorise)
        self.assertEqual((code, erreur), (0, ""))
        self.assertNotIn("Zzyxfeld", sortie)          # extrait du dossier du lien : jamais lu
        self.assertEqual(sortie.splitlines(), ["Bluthfield", "Quillonbrook"])

    def test_un_dossier_lie_vers_ailleurs_est_refuse(self):
        (self.autorise / "sous-dossier").symlink_to(self.ailleurs)
        self.refuse(self.autorise / "sous-dossier" / self.reelle.name)

    def test_une_remontee_hors_du_dossier_est_refusee(self):
        self.refuse(self.autorise / ".." / "ailleurs" / self.reelle.name)

    def test_une_liste_du_dossier_est_lue(self):
        liste = self.autorise / "liste.txt"
        liste.write_text("Bluthfield\nXQ\n", encoding="utf-8")
        code, sortie, erreur = lancer(liste, env=self.SESSION, dossier_autorise=self.autorise)
        self.assertEqual((code, sortie, erreur), (0, "Bluthfield\nXQ\n", ""))

    def test_une_liste_du_dossier_absente_est_une_liste_indisponible_pas_un_refus_de_session(self):
        code, sortie, erreur = lancer(self.autorise / "absente.txt", env=self.SESSION, dossier_autorise=self.autorise)
        self.assertEqual((code, sortie, erreur.strip()), (3, "", PHRASE_LISTE))

    def test_le_dossier_par_defaut_est_celui_des_listes_fictives_du_serveur(self):
        code, sortie, _erreur = lancer(AVEC_EXTRAIT, env=self.SESSION)
        self.assertEqual(code, 0)
        self.assertEqual(sortie.splitlines(), ["Bluthfield", "XQ", "Quillonbrook"])
        code, sortie, erreur = lancer(self.reelle, env=self.SESSION)
        self.assertEqual((code, sortie, erreur.strip()), (4, "", PHRASE_REELLE))

    def test_hors_session_aucun_refus_de_chemin(self):
        code, sortie, _erreur = lancer(self.reelle, env={}, dossier_autorise=self.autorise)
        self.assertEqual((code, sortie), (0, "Bluthfield\n"))
        code, _sortie, _erreur = lancer(self.reelle, env={"CLAUDECODE": ""}, dossier_autorise=self.autorise)
        self.assertEqual(code, 0)


class Usage(unittest.TestCase):
    def test_sans_argument_ou_avec_deux_code_2_et_mode_d_emploi_seul(self):
        for argv in ((), (AVEC_EXTRAIT, SANS_EXTRAIT), ("--bogus",)):
            with self.subTest(argv):
                code, sortie, erreur = lancer(*argv)
                self.assertEqual(code, 2)
                self.assertEqual(sortie, "")
                self.assertIn("usage", erreur.lower())


class LanceCommeLeServeur(unittest.TestCase):
    """Le lancement fixe de L14 : l'interpréteur de la suite (`sys.executable`, 3.10 ou plus, tenant lieu de MOTHRA_PYTHON), `-I -X utf8`, le
    script, la liste, un environnement vide."""

    def lancer(self, liste, env=None):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(PRODUCTEUR), str(liste)], capture_output=True, cwd=RACINE,
                              env={} if env is None else env, timeout=30)

    def test_la_sortie_est_celle_de_load_judged_names_environnement_vide(self):
        resultat = self.lancer(AVEC_EXTRAIT)
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        self.assertEqual(resultat.stdout.decode("utf-8").splitlines(), sensitive_names.load_judged_names(AVEC_EXTRAIT))
        self.assertEqual(resultat.stderr, b"")

    def test_un_pythonpath_hostile_ne_change_rien(self):
        with tempfile.TemporaryDirectory() as dossier:
            (Path(dossier) / "sensitive_names.py").write_text(
                "class SensitiveNamesUnavailable(Exception):\n    pass\n"
                "def load_judged_names(path=None):\n    return ['Faux-Nom-Invente-Zz']\n", encoding="utf-8")
            resultat = self.lancer(AVEC_EXTRAIT, env={"PYTHONPATH": dossier})
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
        sortie = resultat.stdout.decode("utf-8")
        self.assertEqual(sortie.splitlines(), sensitive_names.load_judged_names(AVEC_EXTRAIT))
        self.assertNotIn("Faux-Nom-Invente-Zz", sortie)

    def test_la_marque_de_session_de_l_environnement_reste_honoree(self):
        with tempfile.TemporaryDirectory() as dossier:
            liste = Path(dossier) / "liste.txt"
            liste.write_text("Bluthfield\n", encoding="utf-8")
            resultat = self.lancer(liste, env={"CLAUDECODE": "1"})
        self.assertEqual(resultat.returncode, 4)
        self.assertEqual(resultat.stdout, b"")
        self.assertEqual(resultat.stderr.decode("utf-8").strip(), PHRASE_REELLE)

    def test_liste_absente_code_3_sans_rien_sur_la_sortie_standard(self):
        resultat = self.lancer(RACINE / "absente-qq" / "liste.txt")
        self.assertEqual(resultat.returncode, 3)
        self.assertEqual(resultat.stdout, b"")
        self.assertEqual(resultat.stderr.decode("utf-8").strip(), PHRASE_LISTE)


class SourceUnique(unittest.TestCase):
    def test_le_producteur_n_importe_que_la_bibliotheque_standard_et_la_source_unique(self):
        import ast
        arbre = ast.parse(PRODUCTEUR.read_text(encoding="utf-8"))
        modules = set()
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Import):
                modules |= {a.name.split(".")[0] for a in noeud.names}
            elif isinstance(noeud, ast.ImportFrom) and noeud.module:
                modules.add(noeud.module.split(".")[0])
        self.assertLessEqual(modules - {"sensitive_names"}, set(sys.stdlib_module_names))
        self.assertIn("sensitive_names", modules)

    def test_le_producteur_n_a_pas_d_en_tete_de_dependances(self):
        self.assertNotIn("# /// script", PRODUCTEUR.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
