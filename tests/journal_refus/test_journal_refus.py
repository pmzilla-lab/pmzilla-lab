"""Journal des refus des gardes (change delivery-refusal-logs, design D1 à D4) : l'écrivain tools/journal_refus.py ajoute une ligne de format 1
(heure UTC, garde, décision, cause) au fichier du mois, dans journaux-gardes/ du dossier de données ; aucun échec d'écriture ne sort de la fonction.

    bash tests/run_all.sh journal_refus

Tout se passe dans un dossier jetable passé à `consigner` : aucun test n'écrit dans le vrai dossier de données.
"""
import contextlib
import io
import os
import shutil
import stat
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import journal_refus  # noqa: E402

T0 = datetime(2026, 11, 27, 10, 5, 3, tzinfo=timezone.utc)


class Base(unittest.TestCase):
    def setUp(self):
        self.donnees = Path(os.path.realpath(tempfile.mkdtemp(prefix="journal-refus-")))
        self.addCleanup(self.nettoyer)

    def nettoyer(self):
        for chemin in (self.donnees / "journaux-gardes", self.donnees):
            if chemin.is_dir():
                os.chmod(chemin, 0o700)
        shutil.rmtree(self.donnees, ignore_errors=True)

    def fichier(self, mois="2026-11"):
        return self.donnees / "journaux-gardes" / f"refus-gardes-{mois}.tsv"

    def consigner(self, *args, **options):
        """Appelle l'écrivain en capturant toute sortie : il ne doit rien imprimer."""
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            resultat = journal_refus.consigner(*args, dossier=self.donnees, **options)
        self.assertEqual((sortie.getvalue(), erreur.getvalue(), resultat), ("", "", None))


class FormatDeLaLigne(Base):
    def test_quatre_champs_dans_l_ordre_heure_utc_a_la_seconde(self):
        self.consigner("session", "refus", "A6-saute", maintenant=T0)
        self.assertEqual(self.fichier().read_text(encoding="utf-8"), "2026-11-27T10:05:03Z\tsession\trefus\tA6-saute\n")

    def test_une_heure_avec_fuseau_est_ramenee_a_utc(self):
        paris = datetime(2026, 11, 27, 11, 5, 3, tzinfo=timezone(timedelta(hours=1)))
        self.consigner("npm", "refus", "npx", maintenant=paris)
        self.assertEqual(self.fichier().read_text(encoding="utf-8"), "2026-11-27T10:05:03Z\tnpm\trefus\tnpx\n")

    def test_la_garde_tubes_retiree_n_ecrit_plus(self):
        # R-20261204-31 : la garde des tubes est retirée ; son nom n'est plus une garde active, rien n'est écrit
        self.consigner("tubes", "signalement", "python", maintenant=T0)
        self.assertFalse((self.donnees / "journaux-gardes").exists())

    def test_chaque_appel_ajoute_une_ligne(self):
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.consigner("session", "refus", "A1", maintenant=T0 + timedelta(seconds=1))
        lignes = self.fichier().read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lignes), 2)
        for ligne in lignes:
            self.assertEqual(ligne.count("\t"), 3)

    def test_sans_heure_donnee_l_heure_est_celle_de_l_horloge(self):
        avant = datetime.now(timezone.utc).replace(microsecond=0)
        self.consigner("session", "refus", "A1")
        heure = self.fichier(avant.strftime("%Y-%m")).read_text(encoding="utf-8").split("\t")[0]
        lue = datetime.strptime(heure, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        self.assertTrue(avant <= lue <= avant + timedelta(seconds=5), heure)


class ListesFermees(Base):
    def test_une_garde_ou_une_decision_hors_liste_n_ecrit_rien(self):
        self.consigner("autre-garde", "refus", "A1", maintenant=T0)
        self.consigner("session", "blocage", "A1", maintenant=T0)
        self.consigner("npm", "", "A1", maintenant=T0)
        self.assertFalse((self.donnees / "journaux-gardes").exists())

    def test_une_cause_hors_motif_ou_trop_longue_s_ecrit_autre(self):
        for cause in ("", "A 6", "A6_saute", "-A6", "A6-", "A6--saute", "écran", "x" * 41, "git push origin main", "a\tb", "a\nb", None, 3):
            with self.subTest(cause=cause):
                if self.fichier().exists():
                    self.fichier().unlink()
                self.consigner("session", "refus", cause, maintenant=T0)
                self.assertEqual(self.fichier().read_text(encoding="utf-8"), "2026-11-27T10:05:03Z\tsession\trefus\tautre\n")

    def test_une_cause_de_quarante_caracteres_est_gardee(self):
        cause = "a" * 40
        self.consigner("session", "refus", cause, maintenant=T0)
        self.assertEqual(self.fichier().read_text(encoding="utf-8").split("\t")[3], cause + "\n")

    def test_aucun_champ_ne_porte_autre_chose_que_les_quatre_valeurs(self):
        self.consigner("session", "refus", "entree-illisible", maintenant=T0)
        champs = self.fichier().read_text(encoding="utf-8").rstrip("\n").split("\t")
        self.assertEqual(champs, ["2026-11-27T10:05:03Z", "session", "refus", "entree-illisible"])


class FichiersDuMois(Base):
    def test_nom_du_fichier_selon_le_mois_utc(self):
        self.consigner("session", "refus", "A1", maintenant=datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc))
        self.assertTrue(self.fichier("2026-12").is_file())
        self.consigner("session", "refus", "A1", maintenant=datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc))
        self.assertTrue(self.fichier("2027-01").is_file())

    def test_le_mois_est_celui_d_utc_meme_pour_une_heure_de_paris(self):
        paris = datetime(2027, 1, 1, 0, 30, 0, tzinfo=timezone(timedelta(hours=1)))
        self.consigner("session", "refus", "A1", maintenant=paris)
        self.assertTrue(self.fichier("2026-12").is_file())
        self.assertFalse(self.fichier("2027-01").exists())

    def test_modes_du_dossier_et_du_fichier(self):
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual(stat.S_IMODE((self.donnees / "journaux-gardes").stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.fichier().stat().st_mode), 0o600)

    def test_les_mois_anciens_sont_gardes_inchanges(self):
        dossier = self.donnees / "journaux-gardes"
        dossier.mkdir(mode=0o700)
        ancien = dossier / "refus-gardes-2026-10.tsv"
        ancien.write_text("2026-10-01T00:00:00Z\tsession\trefus\tA1\n", encoding="utf-8")
        autre = dossier / "autre.txt"
        autre.write_text("x", encoding="utf-8")
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual(ancien.read_text(encoding="utf-8"), "2026-10-01T00:00:00Z\tsession\trefus\tA1\n")
        self.assertEqual(autre.read_text(encoding="utf-8"), "x")
        self.assertTrue(self.fichier().is_file())

    def test_un_fichier_du_mois_deja_la_est_complete_sans_etre_remplace(self):
        dossier = self.donnees / "journaux-gardes"
        dossier.mkdir(mode=0o700)
        self.fichier().write_text("2026-11-01T00:00:00Z\tnpm\trefus\tnpx\n", encoding="utf-8")
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual(self.fichier().read_text(encoding="utf-8"),
                         "2026-11-01T00:00:00Z\tnpm\trefus\tnpx\n2026-11-27T10:05:03Z\tsession\trefus\tA1\n")

    def test_l_ecrivain_ne_supprime_aucun_fichier(self):
        source = (RACINE / "tools" / "journal_refus.py").read_text(encoding="utf-8")
        for interdit in ("unlink", "os.remove", "rmtree", "os.rename", "os.replace", "subprocess", "fsync", "socket", "urllib", "flock"):
            with self.subTest(interdit=interdit):
                self.assertNotIn(interdit, source)


class EchecsSilencieux(Base):
    def test_dossier_de_donnees_absent_rien_n_est_cree(self):
        absent = self.donnees / "absent"
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
            self.assertIsNone(journal_refus.consigner("session", "refus", "A1", maintenant=T0, dossier=absent))
        self.assertEqual(sortie.getvalue(), "")
        self.assertFalse(absent.exists())

    def test_le_dossier_du_journal_est_un_fichier(self):
        (self.donnees / "journaux-gardes").write_text("pas un dossier", encoding="utf-8")
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual((self.donnees / "journaux-gardes").read_text(encoding="utf-8"), "pas un dossier")

    def test_le_dossier_du_journal_est_en_lecture_seule(self):
        dossier = self.donnees / "journaux-gardes"
        dossier.mkdir(mode=0o700)
        os.chmod(dossier, 0o500)
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual(os.listdir(dossier), [])

    def test_le_dossier_de_donnees_est_en_lecture_seule(self):
        os.chmod(self.donnees, 0o500)
        self.consigner("session", "refus", "A1", maintenant=T0)
        self.assertEqual(os.listdir(self.donnees), [])

    def test_le_fichier_du_mois_est_un_dossier(self):
        self.fichier().parent.mkdir(mode=0o700)
        self.fichier().mkdir()
        self.consigner("session", "refus", "A1", maintenant=T0)

    def test_dossier_de_donnees_illisible_ou_de_mauvais_type(self):
        for faux in (None, 3, "\x00"):
            with self.subTest(faux=faux):
                sortie = io.StringIO()
                with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
                    self.assertIsNone(journal_refus.consigner("session", "refus", "A1", maintenant=T0, dossier=faux if faux is not None else self.donnees / "n"))
                self.assertEqual(sortie.getvalue(), "")

    def test_une_heure_invalide_ne_leve_rien(self):
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
            self.assertIsNone(journal_refus.consigner("session", "refus", "A1", maintenant="hier", dossier=self.donnees))
        self.assertEqual(sortie.getvalue(), "")


class DossierParDefaut(unittest.TestCase):
    def test_le_dossier_vient_de_lab_paths_et_de_lui_seul(self):
        source = (RACINE / "tools" / "journal_refus.py").read_text(encoding="utf-8")
        self.assertIn("lab_paths.data_folder", source)
        self.assertNotIn("expanduser", source)
        self.assertNotIn("/Users/", source)
        self.assertNotIn(".pmzilla-lab", source)

    def test_la_variable_de_donnees_redirige_l_ecriture(self):
        donnees = Path(os.path.realpath(tempfile.mkdtemp(prefix="journal-refus-env-")))
        self.addCleanup(shutil.rmtree, donnees, ignore_errors=True)
        ancien = os.environ.get("PMZILLA_LAB_DATA")
        os.environ["PMZILLA_LAB_DATA"] = str(donnees)
        try:
            journal_refus.consigner("session", "refus", "A1", maintenant=T0)
        finally:
            if ancien is None:
                del os.environ["PMZILLA_LAB_DATA"]
            else:
                os.environ["PMZILLA_LAB_DATA"] = ancien
        self.assertTrue((donnees / "journaux-gardes" / "refus-gardes-2026-11.tsv").is_file())


if __name__ == "__main__":
    unittest.main()
