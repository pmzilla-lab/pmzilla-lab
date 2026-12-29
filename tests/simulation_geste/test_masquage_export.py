"""
a value holding a separator then « @ », written after a NOM= in the address part of a connection string, is masked to its end. Fake values only.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_masquage_arret as arret  # noqa: E402
import test_simulation_geste as tsg  # noqa: E402


class AfterNameInAddress(arret.Commun):
    def test_value_with_separator_then_at_sign_is_fully_masked(self):
        for separator in (" ", ";", '"', "'"):
            value = arret.TETE + separator + "b@" + arret.QUEUE
            string = arret.q(f"https://hote:80/x; {arret.P}={value}")
            for exported, setup in (("exported", f"export {arret.P}={arret.q(value)}\n"), ("not_exported", "")):
                for dry_run in (True, False):
                    with self.subTest(separator=separator, value=exported, dry_run=dry_run):
                        code, output, journals = self.jouer(f"{setup}faire true {string}\nsortir 0", dry_run)
                        self.assert_cachee(output, journals, exported)
                        self.assertIn("***", journals)
                        self.assertEqual(code, 0, output)


class TemplateTest(AfterNameInAddress, tsg.AvecDossier):
    gabarit = tsg.GABARIT


if __name__ == "__main__":
    unittest.main()
