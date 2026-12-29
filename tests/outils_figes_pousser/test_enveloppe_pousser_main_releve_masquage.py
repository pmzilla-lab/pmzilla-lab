"""
Relevé de l'arbre exact et masquage (change test-strategy-simple-push, spec « tooling-simple-push » ; spec 8022593b9, D3 ; R-20261216-16 Q3 : relevé des gardes ET du masquage pour l'arbre exact). Pénélope, 16/12.

Format du champ (tranché par Ada) : `"masquage": {"etat": "conforme"|"refuse"|"impossible", "sommet": "<commit 40 car.>", "raisons": [...]}`, recopié de `python3 -I tools/porte_masquage.py verifier <branche> --json` ;
sortie illisible ou code ni 0, 1, 4 : {"etat": "impossible", "sommet": null, "raisons": []} ; null hors plage de masquage ; plus de clés mesure / prediction.

Exigence : pousser_main.sh refuse en 95, rien ne bouge, une ligne de journal dont la cause nomme le masquage, quand la plage touche la liste de masquage et que le relevé de l'arbre exact porte `masquage` null, absent,
incomplet, avec un état autre que « conforme », un sommet différent du commit poussé ou un sommet d'un autre arbre que celui du relevé, MÊME avec un relevé vert et la revue d'Argus verte ;
il pousse seulement avec etat « conforme », sommet = commit poussé (donc arbre = arbre du relevé).

INTERFACES IMPOSÉES PAR CE TEST (à lire par Amelia) :
  - la plage touche la liste de masquage : l'enveloppe lance, depuis la copie figée, `clearance_masquage.py masking-range main...<sommet> --repo <dépôt> --json` (le lecteur unique, comme fusionner_protegee.sh) :
    code 0 aucun chemin, code 1 des chemins, tout autre code (calcul impossible) = refus 95 ; doublure ici : copie/tools/clearance_masquage.py (aux/rep-clearance_masquage.json) ; elle doit entrer dans le relevé des empreintes ;
  - la cause du journal contient « masquage » (par exemple « releve-masquage ») ; le message du refus nomme le masquage.

    uv run --with pyyaml python tests/outils_figes_pousser/test_enveloppe_pousser_main_releve_masquage.py
"""
import json
import re
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import test_enveloppe_pousser_main as pm  # noqa: E402
import test_enveloppe_pousser_main_allegee as al  # noqa: E402
import aide_porte_nouvelle as aide  # noqa: E402

BRANCHE = pm.BRANCHE
P_MASQUAGE = re.compile(r"masquage", re.IGNORECASE)


class Banc(al.Allege):
    def setUp(self):
        super().setUp()   # la doublure unique, configurable, est posée par aide.poser_pousser_main (D1)

    def plage_masquage(self, touche=True, code=None):
        if code is not None:
            aide.repondre_plage_masquage(self, code=code, stdout="")
        elif touche:
            aide.repondre_plage_masquage(self, code=1, chemins=["tools/finish_masking_paths.txt"])
        else:
            aide.repondre_plage_masquage(self)

    def releve_avec(self, masquage, verdict="vert", sans_cle=False):
        self.releve_poussee(verdict=verdict)
        f = self.donnees / "ci" / "avant-poussee" / f"{self.arbre()}.json"
        o = json.loads(f.read_text(encoding="utf-8"))
        if sans_cle:
            o.pop("masquage", None)
        else:
            o["masquage"] = masquage
        f.write_text(json.dumps(o), encoding="utf-8")

    def conforme(self, **ecarts):
        m = {"etat": "conforme", "sommet": self.sommet, "raisons": []}
        m.update(ecarts)
        return m

    def refuse_masquage(self):
        r = self.va(BRANCHE)
        self.non_pousse(r, 95, P_MASQUAGE)
        lignes = self.journal()
        self.assertEqual(len(lignes), 1, lignes)
        self.assertTrue(any("masquage" in c for c in lignes[0]), f"la cause du journal nomme le masquage : {lignes[0]}")
        self.assertNotIn(BRANCHE, "\t".join(lignes[0]))
        return r


class PlageQuiToucheLeMasquage(Banc):
    def setUp(self):
        super().setUp()
        self.plage_masquage(True)
        self.voie(["tools/finish_masking_paths.txt"])   # la liste de masquage est aussi sensible : la revue d'Argus est lue
        self.revue()                                    # revue d'Argus verte : elle ne suffit pas

    def test_releve_vert_masquage_null_refuse_95(self):
        self.releve_avec(None)
        self.refuse_masquage()

    def test_releve_vert_sans_cle_masquage_refuse_95(self):
        self.releve_avec(None, sans_cle=True)
        self.refuse_masquage()

    def test_masquage_incomplet_ou_mal_forme_refuse_95(self):
        for nom, valeur in (("vide", {}), ("etat seul", {"etat": "conforme"}), ("sans sommet", {"etat": "conforme", "raisons": []}),
                            ("sans etat", {"sommet": self.sommet, "raisons": []}), ("sans raisons", {"etat": "conforme", "sommet": self.sommet}),
                            ("sommet nul", {"etat": "conforme", "sommet": None, "raisons": []}), ("etat nul", {"etat": None, "sommet": self.sommet, "raisons": []}),
                            ("sommet trop court", {"etat": "conforme", "sommet": self.sommet[:12], "raisons": []}),
                            ("anciennes cles", {"mesure": 3, "prediction": 3}), ("pas un objet", [3, 3]), ("chaine", "conforme")):
            with self.subTest(cas=nom):
                self.releve_avec(valeur)
                self.refuse_masquage()
                (self.donnees / "trunk" / "poussees.tsv").unlink()

    def test_etat_refuse_refuse_95_meme_vert(self):
        self.releve_avec(self.conforme(etat="refuse", raisons=["masquage-mesure-ecart"]))
        self.refuse_masquage()

    def test_etat_impossible_refuse_95_meme_vert(self):
        self.releve_avec({"etat": "impossible", "sommet": None, "raisons": []})
        self.refuse_masquage()

    def test_etat_inconnu_refuse_95(self):
        self.releve_avec(self.conforme(etat="ok"))
        self.refuse_masquage()

    def test_sommet_different_du_commit_pousse_refuse_95(self):
        for nom, sommet in (("commit de la base", self.c0), ("commit inexistant", "f" * 40)):
            with self.subTest(cas=nom):
                self.releve_avec(self.conforme(sommet=sommet))
                self.refuse_masquage()
                (self.donnees / "trunk" / "poussees.tsv").unlink()

    def test_sommet_d_un_autre_arbre_que_celui_du_releve_refuse_95(self):
        self.assertNotEqual(self.arbre(self.c0), self.arbre(), "le commit de la base a un autre arbre")
        self.releve_avec(self.conforme(sommet=self.c0))
        self.refuse_masquage()

    def test_sommet_d_un_autre_commit_du_meme_arbre_refuse_95(self):
        autre = self.git("commit-tree", self.arbre(), "-m", "meme arbre, autre commit")
        self.assertNotEqual(autre, self.sommet)
        self.assertEqual(self.arbre(autre), self.arbre())
        self.releve_avec(self.conforme(sommet=autre))
        self.refuse_masquage()

    def test_etat_conforme_sommet_et_arbre_exacts_pousse(self):
        self.releve_avec(self.conforme())
        self.pousse(self.va(BRANCHE))
        self.une_ligne("poussee")

    def test_conforme_avec_des_raisons_d_information_pousse_si_sommet_exact(self):
        self.releve_avec(self.conforme(raisons=[]))
        self.pousse(self.va(BRANCHE))

    def test_masquage_valide_mais_sans_revue_d_argus_refuse_95_comme_avant(self):
        self.releve_avec(self.conforme())
        (self.donnees / "revue-poussee" / f"{self.arbre()}.json").unlink()
        self.non_pousse(self.va(BRANCHE), 95, al.P_REVUE)

    def test_releve_rouge_reste_refuse_en_releve_rouge(self):
        self.releve_avec(self.conforme(), verdict="rouge")
        self.non_pousse(self.va(BRANCHE), 95, al.P_ROUGE)

    def test_calcul_de_la_plage_impossible_refuse_95(self):
        self.plage_masquage(code=4)
        self.releve_avec(self.conforme())
        self.non_pousse(self.va(BRANCHE), 95)

    def test_la_plage_est_lue_par_le_lecteur_unique_de_la_copie_figee(self):
        self.releve_avec(self.conforme())
        self.pousse(self.va(BRANCHE))
        a = [x for x in self.appels() if x["outil"] == "clearance_masquage"]
        self.assertEqual(len(a), 1, a)
        self.assertEqual(a[0]["argv"][0], "masking-range")
        self.assertRegex(a[0]["argv"][1], r"^[0-9a-f]{40}\.\.\.[0-9a-f]{40}$")
        self.assertEqual(a[0]["argv"][1], f"{self.main_avant}...{self.sommet}")
        self.assertTrue(a[0]["isole"], "lancé sous python -I")
        self.assertNotEqual(Path(a[0]["cwd"]), None)


class PlageQuiNeToucheAucuneListeDeMasquage(Banc):
    def test_masquage_null_pousse(self):
        self.plage_masquage(False)
        self.releve_avec(None)
        self.pousse(self.va(BRANCHE))
        self.une_ligne("poussee")

    def test_masquage_absent_pousse_aussi(self):
        self.plage_masquage(False)
        self.releve_avec(None, sans_cle=True)
        self.pousse(self.va(BRANCHE))


if __name__ == "__main__":
    unittest.main()
