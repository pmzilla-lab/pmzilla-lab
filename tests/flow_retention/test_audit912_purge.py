"""
Audit R-912, C-C1 et C-C2 : la purge exige un dump flux du jour non vide ; un état hors du Mac ancien n'est jamais conclu propre.

    bash tests/run_all.sh flow_retention </dev/null
"""
import unittest

from aide_flow_retention import AUJOURDHUI, Espace, FausseBase, jours_avant


class SauvegardeAvantPurge(Espace):
    def refus(self):
        base = FausseBase(3, jours_avant(400))
        reste = self.fichier(self.exports, "api-zzfichier.csv", 1)
        code, sortie, erreur, _ = self.lancer("purge", "--apply", "--language", "en", base=base)
        self.assertEqual(code, 3, sortie + erreur)
        self.assertIn("pre-purge backup missing", sortie)
        self.assertEqual(base.suppressions(), [])
        self.assertTrue(reste.exists())

    def test_dossier_du_jour_sans_dump_flux(self):
        self.sauvegarde(AUJOURDHUI, schemas=("knowledge", "cases"))
        self.refus()

    def test_dump_flux_du_jour_vide(self):
        (self.sauvegarde(AUJOURDHUI) / "flow.dump").write_bytes(b"")
        self.refus()


class EtatHorsDuMac(Espace):
    def test_un_etat_vieux_de_plus_d_un_an_n_est_pas_conclu_propre(self):
        self.statut.write_text(f"flux copies_flux_anciennes=0 age_jours=35 date={jours_avant(400).isoformat()}\n", encoding="utf-8")
        code, sortie, _, _ = self.lancer("check", "--language", "en")
        self.assertNotEqual(code, 0, sortie)
        self.assertNotIn("nothing out of rule", sortie)


if __name__ == "__main__":
    unittest.main()
