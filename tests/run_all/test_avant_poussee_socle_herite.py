"""
Change test-strategy-push-inherited-red, revue d'Argus au sommet 8870215f5 (B1, B2, DN1 (a) decide par Ulysse, R-20261206-144) : la composition du plancher des echappements (test-strategy-escapes, venu de main)
et de la relance des rouges sur la base (D1 a D4). Aucun test existant n'est modifie ; ce fichier s'ajoute.

    python3 -m unittest discover -s tests/run_all -p 'test_avant_poussee_socle_herite.py' -v

Scenarios :
- B1 : une suite exigee (choisie par le selecteur) rouge et nouvelle, puis une suite du plancher verte : le releve est rouge et la sortie n'est pas nulle (la suite verte lancee ensuite n'efface pas le code non nul) ;
- B2 : une suite du plancher verte n'est jamais comptee comme un rouge nouveau ; quand le plancher ajoute une ou plusieurs suites vertes, un rouge entierement herite donne le verdict herite (sortie 0,
  « 1 herites, 0 nouveaux », heritees = [la suite exigee]) ;
- DN1 (a) : une suite du plancher rouge n'est jamais heritee (jamais relancee sur la base, meme rouge a l'identique sur main) : le releve est rouge, la prise est ecrite ; elle ne rend pas heritee une exigee
  rouge herite par ailleurs.
Interfaces reprises de test_avant_poussee_socle.py (doublure de tools/echappements.py, liste du plancher) et de test_avant_poussee_herite.py (relance sur la base).
"""
import json
import re
import unittest

import test_avant_poussee_herite as herite
import test_avant_poussee_socle as socle


class AvecPlancherEtBase(herite.Herite):
    def monter_avec_plancher(self, noms_plancher, main, branche, liste=("beta", "gamma")):
        extra = {"tools/echappements.py": socle.DOUBLURE,
                 "tools/echappements_reponse.json": json.dumps({"code": 0, "socle": list(noms_plancher)}),
                 "tests/socle_poussee.txt": "# plancher de la fausse racine\n" + "".join(n + "\n" for n in liste)}
        self.monter(main=main, branche=branche, extra=extra)

    def prises(self):
        f = self.donnees / "echappements" / "socle.tsv"
        return [l.split("\t") for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


class ExigeeRougePlancherVert(AvecPlancherEtBase):
    def test_b1_exigee_rouge_nouvelle_puis_plancher_vert_le_releve_est_rouge(self):
        self.monter_avec_plancher(
            ["beta"],
            main={"alpha": self.suite("alpha", {"test_a": "ok"}), "beta": self.suite("beta", {"test_b": "ok"})},
            branche={"alpha": self.suite("alpha", {"test_a": "echec"}), "beta": self.suite("beta", {"test_b": "ok"})})
        resultat = self.lancer_herite()
        self.assertIn("beta", self.suites_lancees_journal(), "la suite du plancher a bien tourne apres l'exigee")
        self.assertRegex(resultat.stdout, r"une suite exigée n'a pas tourné en entier ou est rouge : porte rouge")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [])
        self.assertRegex(resultat.stdout, herite.LIGNE_ROUGE)

    def test_b1_exigee_rouge_nouvelle_puis_plusieurs_suites_du_plancher_vertes(self):
        self.monter_avec_plancher(
            ["beta", "gamma"],
            main={"alpha": self.suite("alpha", {"test_a": "ok"}), "beta": self.suite("beta", {"test_b": "ok"}), "gamma": self.suite("gamma", {"test_c": "ok"})},
            branche={"alpha": self.suite("alpha", {"test_a": "echec"}), "beta": self.suite("beta", {"test_b": "ok"}), "gamma": self.suite("gamma", {"test_c": "ok"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")

    def suites_lancees_journal(self):
        return set(self.lieux_noms())

    def lieux_noms(self):
        if not self.lancements.exists():
            return []
        return [ligne.split()[1] for ligne in self.lancements.read_text().splitlines() if ligne.split()[0] == "lancee"]


class PlancherVertNeCompteJamaisRouge(AvecPlancherEtBase):
    def test_b2_exigee_heritee_et_plancher_vert_le_verdict_est_herite(self):
        meme = self.suite("alpha", {"test_a": "echec"})
        self.monter_avec_plancher(
            ["beta"],
            main={"alpha": meme, "beta": self.suite("beta", {"test_b": "ok"})},
            branche={"alpha": meme, "beta": self.suite("beta", {"test_b": "ok"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.verdict(), "herite")
        m = re.search(herite.LIGNE_VERIFIES, resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        self.assertEqual((m.group(2), m.group(3)), ("1", "0"), "la suite verte du plancher n'est pas un faux rouge nouveau")
        self.assertEqual([h["suite"] for h in self.releve()["heritees"]], ["alpha"])
        self.assertRegex(resultat.stdout, herite.LIGNE_HERITE)
        self.assertEqual(self.prises(), [], "aucune prise : le plancher est vert")

    def test_b2_le_plancher_ajoute_deux_suites_vertes_le_verdict_reste_herite(self):
        meme = self.suite("alpha", {"test_a": "echec"})
        self.monter_avec_plancher(
            ["beta", "gamma"],
            main={"alpha": meme, "beta": self.suite("beta", {"test_b": "ok"}), "gamma": self.suite("gamma", {"test_c": "ok"})},
            branche={"alpha": meme, "beta": self.suite("beta", {"test_b": "ok"}), "gamma": self.suite("gamma", {"test_c": "ok"})})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.verdict(), "herite")
        m = re.search(herite.LIGNE_VERIFIES, resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        self.assertEqual((m.group(2), m.group(3)), ("1", "0"))

    def test_b2_une_suite_du_plancher_verte_n_est_jamais_relancee_sur_la_base(self):
        meme = self.suite("alpha", {"test_a": "echec"})
        self.monter_avec_plancher(["beta"], main={"alpha": meme, "beta": self.suite("beta", {"test_b": "ok"})},
                                  branche={"alpha": meme, "beta": self.suite("beta", {"test_b": "ok"})})
        self.lancer_herite()
        self.assertEqual(self.lieux("beta"), ["branche"])


class PlancherRougeJamaisHerite(AvecPlancherEtBase):
    def test_dn1_a_suite_du_plancher_rouge_identique_sur_main_n_est_jamais_heritee(self):
        rouge = self.suite("beta", {"test_b": "echec"})
        self.monter_avec_plancher(
            ["beta"],
            main={"alpha": self.suite("alpha", {"test_a": "ok"}), "beta": rouge},
            branche={"alpha": self.suite("alpha", {"test_a": "ok"}), "beta": rouge})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.releve()["heritees"], [])
        self.assertEqual(self.lieux("beta"), ["branche"], "la suite du plancher rouge n'est jamais relancee sur la base")
        self.assertRegex(resultat.stdout, r"une suite du plancher est rouge : beta \(prise\)")
        self.assertEqual([p[1] for p in self.prises()], ["beta"], "la prise est ecrite")
        self.assertNotRegex(resultat.stdout, herite.LIGNE_HERITE)

    def test_dn1_a_exigee_heritee_mais_plancher_rouge_le_releve_est_rouge(self):
        meme = self.suite("alpha", {"test_a": "echec"})
        rouge = self.suite("beta", {"test_b": "echec"})
        self.monter_avec_plancher(["beta"], main={"alpha": meme, "beta": rouge}, branche={"alpha": meme, "beta": rouge})
        resultat = self.lancer_herite()
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.verdict(), "rouge")
        self.assertEqual(self.lieux("beta"), ["branche"])
        self.assertEqual([p[1] for p in self.prises()], ["beta"])


if __name__ == "__main__":
    unittest.main()
