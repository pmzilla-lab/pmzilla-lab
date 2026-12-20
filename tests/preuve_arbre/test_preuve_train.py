"""
Change train-proof-time-type-matrix (C6), design D5, D6, I6, tâches 3.2 : la note des preuves du train (ci/preuves-train du dossier de données) : le chemin partagé par
l'écrivain et le lecteur, preuve_du_train, la ligne de commande --ecrire-train. Le dossier de données est jetable (PMZILLA_LAB_DATA), jamais le vrai.

    bash tests/run_all.sh preuve_arbre

Format posé ici (à lire dans le design D5, qui ne fixe pas les séparateurs) : première ligne « # pmzilla-preuves-train format 1 », puis une ligne par arbre :
arbre (40 hex), porte (legere, courte, suite, complete), horodatage UTC commençant par l'année, séparés par des tabulations ; fichier du seul propriétaire (0600) ;
les lignes de plus d'un an sont retirées à chaque écriture. Rouge avant le code : preuves_train_path, preuve_du_train et --ecrire-train n'existent pas.
"""
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "preuve_arbre.py"
sys.path.insert(0, str(RACINE / "tools"))
import preuve_arbre  # noqa: E402

ENTETE = "# pmzilla-preuves-train format 1"
ARBRE = "ab" * 20
AUTRE = "cd" * 20


class AvecDonnees(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.dossier)]))
        (self.dossier / "ci").mkdir()
        self.fichier = self.dossier / "ci" / "preuves-train"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("PMZILLA_LAB_") and k != "CI_LOCAL_PREUVES_INDEX"}
        self.env["PMZILLA_LAB_DATA"] = str(self.dossier)

    def ecrire_cli(self, arbre, porte):
        return subprocess.run([sys.executable, "-I", str(OUTIL), "--ecrire-train", arbre, porte], env=self.env, capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL)

    def lignes(self):
        return self.fichier.read_text(encoding="utf-8").splitlines()


class Lecteur(AvecDonnees):
    def test_le_chemin_est_ci_preuves_train_du_dossier_de_donnees(self):
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.dossier)}):
            self.assertEqual(preuve_arbre.preuves_train_path(), self.fichier)

    def test_ligne_presente(self):
        self.fichier.write_text(f"{ENTETE}\n{ARBRE}\tcourte\t2026-12-07T10:00:00Z\n", encoding="utf-8")
        self.assertTrue(preuve_arbre.preuve_du_train(ARBRE, self.fichier))

    def test_autre_arbre_absent(self):
        self.fichier.write_text(f"{ENTETE}\n{ARBRE}\tcourte\t2026-12-07T10:00:00Z\n", encoding="utf-8")
        self.assertFalse(preuve_arbre.preuve_du_train(AUTRE, self.fichier))

    def test_fichier_absent_est_faux(self):
        self.assertFalse(preuve_arbre.preuve_du_train(ARBRE, self.fichier))

    def test_fichier_illisible_est_faux_ferme(self):
        self.fichier.mkdir()
        self.assertFalse(preuve_arbre.preuve_du_train(ARBRE, self.fichier))
        self.fichier.rmdir()
        self.fichier.write_bytes(b"\xff\xfe\x00" + ARBRE.encode())
        self.assertFalse(preuve_arbre.preuve_du_train(ARBRE, self.fichier))

    def test_une_ligne_mal_formee_ou_un_prefixe_ne_comptent_pas(self):
        self.fichier.write_text(f"{ENTETE}\n{ARBRE[:39]}\tcourte\t2026-12-07T10:00:00Z\n{ARBRE}\n# {ARBRE}\tcourte\tx\n", encoding="utf-8")
        self.assertFalse(preuve_arbre.preuve_du_train(ARBRE, self.fichier))

    def test_sans_fichier_passe_le_chemin_du_dossier_de_donnees(self):
        self.fichier.write_text(f"{ENTETE}\n{ARBRE}\tlegere\t2026-12-07T10:00:00Z\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.dossier)}):
            self.assertTrue(preuve_arbre.preuve_du_train(ARBRE))

    def test_une_ligne_d_index_ne_compte_jamais_pour_la_note_du_train(self):
        (self.dossier / "ci" / "preuves-index").write_text(f"{ARBRE}\tcle\tcomplet\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.dossier)}):
            self.assertFalse(preuve_arbre.preuve_du_train(ARBRE))


class Ecrivain(AvecDonnees):
    def test_ecriture_puis_lecture_par_le_meme_fichier(self):
        r = self.ecrire_cli(ARBRE, "courte")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.lignes()[0], ENTETE)
        champs = self.lignes()[1].split("\t")
        self.assertEqual(champs[:2], [ARBRE, "courte"])
        self.assertRegex(champs[2], r"^\d{4}-\d{2}-\d{2}")
        with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.dossier)}):
            self.assertTrue(preuve_arbre.preuve_du_train(ARBRE))
            self.assertEqual(preuve_arbre.preuves_train_path(), self.fichier)

    def test_fichier_du_seul_proprietaire(self):
        self.ecrire_cli(ARBRE, "legere")
        self.assertEqual(stat.S_IMODE(self.fichier.stat().st_mode), 0o600)

    def test_deux_ecritures_s_ajoutent_sans_second_entete(self):
        self.ecrire_cli(ARBRE, "courte")
        self.ecrire_cli(AUTRE, "complete")
        lignes = self.lignes()
        self.assertEqual(len(lignes), 3, lignes)
        self.assertEqual(lignes.count(ENTETE), 1)
        self.assertEqual([l.split("\t")[:2] for l in lignes[1:]], [[ARBRE, "courte"], [AUTRE, "complete"]])

    def test_les_quatre_portes_sont_admises(self):
        for porte in ("legere", "courte", "suite", "complete"):
            with self.subTest(porte):
                self.assertEqual(self.ecrire_cli(ARBRE, porte).returncode, 0)

    def test_une_porte_ou_un_arbre_invalides_n_ecrivent_rien(self):
        for arbre, porte in ((ARBRE, "rapide"), ("pas-un-arbre", "courte"), (ARBRE[:39], "courte"), (ARBRE, "")):
            with self.subTest(arbre=arbre, porte=porte):
                r = self.ecrire_cli(arbre, porte)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse(self.fichier.exists())

    def test_les_lignes_de_plus_d_un_an_tombent_a_chaque_ecriture(self):
        self.fichier.write_text(f"{ENTETE}\n{AUTRE}\tcomplete\t2024-01-01T00:00:00Z\n", encoding="utf-8")
        self.ecrire_cli(ARBRE, "courte")
        lignes = self.lignes()
        self.assertEqual(lignes[0], ENTETE)
        self.assertNotIn(AUTRE, "\n".join(lignes))
        self.assertEqual(lignes[1].split("\t")[:2], [ARBRE, "courte"])

    def test_une_ligne_recente_reste(self):
        self.ecrire_cli(AUTRE, "complete")
        self.ecrire_cli(ARBRE, "courte")
        self.assertIn(AUTRE, "\n".join(self.lignes()))

    def test_ecriture_impossible_code_non_nul_et_aucun_fichier_cree(self):
        (self.dossier / "ci").rmdir()
        (self.dossier / "ci").write_text("un fichier, pas un dossier\n")
        r = self.ecrire_cli(ARBRE, "courte")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual((self.dossier / "ci").read_text(), "un fichier, pas un dossier\n")

    def test_le_fichier_est_un_dossier_ecriture_impossible(self):
        self.fichier.mkdir()
        self.assertNotEqual(self.ecrire_cli(ARBRE, "courte").returncode, 0)


class EnteteDuModule(unittest.TestCase):
    def test_l_entete_ne_dit_plus_qu_il_n_ecrit_rien_sans_nommer_l_unique_ecrivain(self):
        entete = OUTIL.read_text(encoding="utf-8").split('"""', 2)[1]
        self.assertIn("preuves-train", entete)
        if "Il n'écrit rien" in entete:
            self.assertIn("--ecrire-train", entete)


if __name__ == "__main__":
    unittest.main()
