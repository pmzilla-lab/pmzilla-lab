"""
Change test-strategy-code3-touched-first (revue d'Argus argus-complete-1a3609c5e, F1 ; design, Risks / Trade-offs puce 1, entree 314).
Niveau suite (echappements). Sous le code 3 une suite non touchee n'est pas lancee : rouge la nuit, elle doit etre apprise comme sous le code 0.
Doublure : un faux selecteur qui, au code 3, nomme aussi les suites touchees (comme le vrai selecteur apres le change) ; releve avant poussee jetable.

    bash tests/run_all.sh echappements
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_echappements import DANS_LA_FENETRE, Banc  # noqa: E402

SELECTEUR_CODE_3 = '''#!/usr/bin/env python3
import json
import sys
from pathlib import Path

dossier = Path(__file__).resolve().parents[1] / ".git"
args = sys.argv[1:]
with open(dossier / "appels_selecteur", "a") as f:
    f.write(" ".join(args) + "\\n")
r = json.loads((dossier / "reponses.json").read_text()).get(args[args.index("--range") + 1], {"code": 3, "suites": []})
for s in r["suites"]:
    print("select_suites : " + s + " : fichier touche")
if r["code"] == 3:
    print("select_suites : execution complete requise : tools/x.py")
sys.exit(r["code"])
'''


class PousseeAuCode3(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)
        self.b.ecrire(self.b.depot / "tools" / "select_suites.py", SELECTEUR_CODE_3)
        self.avant = self.b.valider("tools/base2.txt")
        self.apres = self.b.valider("tools/a.py")
        self.b.preuve_lourde()
        self.b.poussees([(DANS_LA_FENETRE, self.avant, self.apres, "poussee")])

    def releve(self, lancees):
        arbre = self.apres[:12] + "0" * 28
        self.b.ecrire(self.b.donnees / "ci" / "avant-poussee" / (arbre + ".json"), json.dumps({
            "format": 1, "arbre": arbre, "base": self.avant, "debut": "2026-12-19T14:00:00", "duree_s": 40, "gardes": "0",
            "produit": {"lancees": list(lancees), "coupees": []}, "masquage": None, "verdict": "vert"}))

    def test_scenario_une_suite_coupee_rouge_ensuite_donne_une_lecon_au_code_3(self):
        self.b.repondre(self.avant, self.apres, 3, ["alpha"])
        self.releve(["alpha"])
        r = self.b.apprendre("alpha,beta")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual([(p, s) for p, s, _ in self.b.liens()], [("tools/a.py", "beta")], "beta, ni choisie ni lancee, rouge la nuit : lien appris sous le code 3")

    def test_au_code_3_une_suite_choisie_ou_lancee_n_est_pas_apprise(self):
        self.b.repondre(self.avant, self.apres, 3, ["alpha"])
        self.releve(["beta"])
        r = self.b.apprendre("alpha,beta")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [], "alpha choisie, beta lancee : aucun echappement")

    def test_au_code_3_le_selecteur_est_lance_sur_la_plage_de_la_poussee(self):
        self.b.repondre(self.avant, self.apres, 3, ["alpha"])
        self.b.apprendre("beta")
        self.assertEqual(len(self.b.appels_selecteur()), 1)

    def test_un_code_autre_que_0_ou_3_reste_selection_illisible(self):
        self.b.repondre(self.avant, self.apres, 2, ["alpha"])
        r = self.b.apprendre("beta")
        self.assertEqual(r.code, 0, r.texte)
        self.assertEqual(self.b.liens(), [])
        self.assertIn("échappements : sélection illisible, rien appris", self.b.ligne_matin().sortie.splitlines())


if __name__ == "__main__":
    unittest.main()
