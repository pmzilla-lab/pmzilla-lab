"""Contrôle sanctum-backup (change guard-sanctum-backup) : âge de la dernière sauvegarde du sanctum, par les noms de dossiers seulement."""
import os
import shutil
import unittest

from aide_doctor import SENTINELLE, Labo


class SauvegardeDuSanctum(Labo):
    def refaire(self, *noms):
        for dossier in (self.donnees / "sauvegardes").glob("*bmad-memory-*"):
            shutil.rmtree(dossier)
        for nom in noms:
            self.ecrire_sanctum(nom)

    def etat(self, env=None):
        niveau, entree, p = self.niveau("sanctum-backup", env=env)
        return niveau, entree["reason"]["key"], entree["reason"]["counts"], p

    def test_sauvegarde_d_hier(self):
        self.refaire("2026-10-13")
        self.assertEqual(self.etat()[:2], ("ok", "ok"))

    def test_sauvegarde_de_deux_jours(self):
        self.refaire("2026-10-12")
        niveau, cle, comptes, p = self.etat()
        self.assertEqual((niveau, cle, comptes), ("warning", "warn_old", {"days": 2}))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("dernière sauvegarde du sanctum il y a 2 jour(s)", self.lancer().stdout)
        self.assertIn("last sanctum backup 2 day(s) ago", self.lancer("--lang", "en").stdout)

    def test_seuil_reglable(self):
        self.refaire("2026-10-12")
        self.assertEqual(self.etat(env={"DOCTOR_SANCTUM_WARN_DAYS": "2"})[:2], ("ok", "ok"))

    def test_aucune_sauvegarde(self):
        self.refaire()
        self.assertEqual(self.etat()[:2], ("warning", "never"))
        self.assertIn("aucune sauvegarde du sanctum", self.lancer().stdout)
        self.assertIn("no sanctum backup", self.lancer("--lang", "en").stdout)

    def test_dossier_des_sauvegardes_absent(self):
        shutil.rmtree(self.donnees / "sauvegardes")
        self.assertEqual(self.etat()[:2], ("warning", "never"))

    def test_etiquetee_et_inachevee_ignorees(self):
        self.refaire("2026-10-11", "2026-10-14-lot6")
        (self.donnees / "sauvegardes" / ".partiel-bmad-memory-2026-10-14.123").mkdir()
        niveau, cle, comptes, _ = self.etat()
        self.assertEqual((niveau, cle, comptes), ("warning", "warn_old", {"days": 3}))

    @unittest.skipIf(os.geteuid() == 0, "root passe outre les droits")
    def test_contenu_jamais_lu(self):
        dossier = self.donnees / "sauvegardes" / "bmad-memory-2026-10-14"
        dossier.chmod(0o000)
        self.addCleanup(dossier.chmod, 0o700)
        self.assertEqual(self.etat()[:2], ("ok", "ok"))
        p = self.lancer("--record")
        etat = (self.donnees / "doctor-etat.json").read_text(encoding="utf-8")
        self.assertNotIn(SENTINELLE, p.stdout + p.stderr + etat)


if __name__ == "__main__":
    unittest.main()
