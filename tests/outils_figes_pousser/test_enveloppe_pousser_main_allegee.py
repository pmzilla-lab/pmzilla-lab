"""
Bascule vers l'atelier simple (change test-strategy-simple-push, tâche 1.5, design D4 ; R-20261216-14, -16) : l'enveloppe pousser_main.sh ALLÉGÉE.

Un seul appel : `pousser_main.sh <branche>`. Dans cet ordre, au premier refus l'arrêt : verrou de fin, dépôt sur main, avance rapide (95) ; route R2 (92) ; code 91 réduit (refus_tronc, la doublure
de la copie figée) ; relevé avant poussée de l'arbre exact (95) ; revue d'Argus de l'arbre exact quand la plage touche la liste sensible (95) ; poussée sans force.

INTERFACES IMPOSÉES PAR CE TEST (le banc est celui de test_enveloppe_pousser_main.py, inchangé ; mêmes doublures de la copie figée) :
  - relevé : <données>/ci/avant-poussee/<arbre>.json, `{"format": 1, "arbre", "base", "debut", "duree_s", "gardes", "produit", "masquage", "verdict": "vert"|"rouge"}` ; l'arbre est celui du sommet ;
  - revue : <données>/revue-poussee/<arbre>.json (`{"format": 1, "arbre", "verdict", "constats"}`) ; « plage sensible » = la doublure copie/tools/voie_protegee.py rend des chemins (code 1) ;
  - 91 : la doublure refus_tronc.py rend un élément (code 1) ; 92 : la doublure route_r2.py rend une cause ;
  - journal : <données>/trunk/poussees.tsv, une ligne par appel qui passe le verrou de fin, champs séparés par une tabulation, la cause est l'un d'eux, les DEUX DERNIERS champs sont la durée de la poussée
    avant-poussée lue du relevé (vide sans relevé) puis la durée de l'enveloppe ; ni nom de branche ni chemin.
  - « court » : au moins 7 hexadécimaux, préfixe de l'arbre.

    uv run --with pyyaml python tests/outils_figes_pousser/test_enveloppe_pousser_main_allegee.py
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import aide_porte_nouvelle as aide  # noqa: E402
import test_enveloppe_pousser_main as pm  # noqa: E402

BRANCHE = pm.BRANCHE
CAUSES = ("poussee", "pas-d-avance-rapide", "route-r2", "protection-donnees-reelles", "releve-manquant", "releve-rouge", "revue-argus-absente")
P_MANQUANT = r"pousser_main : relevé manquant pour l'arbre ([0-9a-f]{7,40})"
P_ROUGE = r"pousser_main : relevé rouge pour l'arbre ([0-9a-f]{7,40})"
P_REVUE = r"pousser_main : chemin sensible sans revue d'Argus verte pour l'arbre ([0-9a-f]{7,40})"
P_91 = "pousser_main : baisse d'une protection des données réelles : geste de l'auteur ("


class Allege(pm.Banc):
    def releve_poussee(self, arbre=None, verdict="vert", nom=None, champ=None, duree=42.5):
        arbre = arbre or self.arbre()
        d = self.donnees / "ci" / "avant-poussee"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{nom or arbre}.json").write_text(json.dumps({"format": 1, "arbre": champ or arbre, "base": self.c0, "debut": "2026-12-16T08:00:00Z", "duree_s": duree, "gardes": [{"suite": "secret_scan", "code": 0}],
                                                            "produit": {"lancees": ["outils_figes"], "coupees": []}, "masquage": None, "verdict": verdict}), encoding="utf-8")

    def non_pousse(self, r, code, motif=None):
        self.assertEqual(r.returncode, code, self.sortie(r))
        if motif:
            self.assertRegex(self.sortie(r), motif)
        self.assertEqual(self.main(), self.main_avant, "main local a bougé")
        self.assertEqual(self.origine(), self.main_avant, "l'origine a bougé")
        self.assertNotIn(pm.SECRET, self.sortie(r))

    def journal(self):
        return [l.split("\t") for l in self.ligne_poussees()]

    def une_ligne(self, cause):
        lignes = self.journal()
        self.assertEqual(len(lignes), 1, lignes)
        champs = lignes[0]
        self.assertIn(cause, champs)
        self.assertEqual([c for c in champs if c in CAUSES], [cause])
        texte = "\t".join(champs)
        self.assertNotIn(BRANCHE, texte)
        self.assertNotIn("tools/", texte)
        self.assertRegex(champs[-1], r"^\d+(\.\d+)?$", "la dernière colonne est la durée de l'enveloppe")
        return champs


class UneForme(Allege):
    def test_les_autres_formes_donnent_96_et_rien_n_est_poussee(self):
        self.releve_poussee()
        for args in (("atelier", BRANCHE), ("revert", "a" * 40), ("revert-au-vert",), (BRANCHE, "extra"), ()):
            with self.subTest(args=args):
                self.non_pousse(self.va(*args), 96)

    def test_pas_d_avance_rapide_95_et_une_ligne(self):
        self.releve_poussee()
        self.git("checkout", "-q", "main")
        self.commit("autre.md", "main a avance\n")
        self.git("push", "-q", "origin", "main")
        self.main_avant = self.main()
        self.non_pousse(self.va(BRANCHE), 95, r"pas d'avance rapide")
        self.une_ligne("pas-d-avance-rapide")

    def test_le_verrou_de_fin_vivant_refuse_sans_ligne_de_journal(self):
        self.releve_poussee()
        verrou = self.workspace / ".git" / "pmzilla-fin-en-cours"
        verrou.mkdir()
        (verrou / "pid").write_text(str(__import__("os").getpid()) + "\n", encoding="utf-8")
        self.non_pousse(self.va(BRANCHE), 95)
        self.assertEqual(self.journal(), [])


class Releve(Allege):
    def test_releve_manquant_95_phrase_et_ligne_sans_duree_de_poussee(self):
        r = self.va(BRANCHE)
        self.non_pousse(r, 95, P_MANQUANT)
        self.assertTrue(self.arbre().startswith(re.search(P_MANQUANT, self.sortie(r)).group(1)))
        champs = self.une_ligne("releve-manquant")
        self.assertEqual(champs[-2], "", "durée de la poussée avant-poussée vide sans relevé")

    def test_releve_rouge_95_phrase_et_ligne(self):
        self.releve_poussee(verdict="rouge")
        r = self.va(BRANCHE)
        self.non_pousse(r, 95, P_ROUGE)
        self.une_ligne("releve-rouge")

    def test_releve_d_un_autre_arbre_95_phrase_du_releve_manquant(self):
        self.releve_poussee(champ="0" * 40)
        self.non_pousse(self.va(BRANCHE), 95, P_MANQUANT)
        self.une_ligne("releve-manquant")

    def test_releve_nomme_pour_un_autre_arbre_95(self):
        self.releve_poussee(arbre="1" * 40)   # le relevé existe, mais pour un autre arbre
        self.non_pousse(self.va(BRANCHE), 95, P_MANQUANT)

    def test_releve_illisible_95(self):
        d = self.donnees / "ci" / "avant-poussee"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{self.arbre()}.json").write_text("{pas du json", encoding="utf-8")
        self.non_pousse(self.va(BRANCHE), 95, P_MANQUANT)

    def test_releve_vert_pousse_sans_aucune_selection_ni_marque_de_juge(self):
        self.releve_poussee(duree=42.5)
        self.selection(verdict="rouge")   # une sélection rouge n'est plus lue
        r = self.va(BRANCHE)
        self.pousse(r)
        champs = self.une_ligne("poussee")
        self.assertEqual(float(champs[-2]), 42.5, "durée de la poussée avant-poussée lue du relevé")
        self.assertIn(self.arbre()[:7], "\t".join(champs))
        self.assertEqual([a["outil"] for a in self.appels() if a["outil"] in ("sans_code", "copie_epinglee")], [], "ni « sans code » ni dernier vert de la nuit")


class Sensible(Allege):
    def test_sensible_sans_revue_95_phrase_et_ligne(self):
        self.releve_poussee()
        self.voie(["tools/voie_protegee.py"])
        r = self.va(BRANCHE)
        self.non_pousse(r, 95, P_REVUE)
        self.une_ligne("revue-argus-absente")

    def test_revue_d_un_autre_arbre_ou_rouge_95_meme_phrase(self):
        self.releve_poussee()
        self.voie(["tools/voie_protegee.py"])
        for nom, ecrire in (("autre arbre", lambda: self.revue(champ_arbre="2" * 40)), ("rouge", lambda: self.revue(verdict="rouge"))):
            with self.subTest(cas=nom):
                ecrire()
                self.non_pousse(self.va(BRANCHE), 95, P_REVUE)

    def test_sensible_avec_revue_verte_et_releve_vert_pousse(self):
        self.releve_poussee()
        self.voie(["tools/voie_protegee.py"])
        self.revue()
        self.pousse(self.va(BRANCHE))
        self.une_ligne("poussee")

    def test_non_sensible_ne_lit_aucune_revue(self):
        self.releve_poussee()
        self.revue(verdict="rouge")   # présente et rouge : ignorée, la plage n'est pas sensible
        self.pousse(self.va(BRANCHE))

    def test_le_releve_est_lu_avant_la_revue(self):
        self.voie(["tools/voie_protegee.py"])
        self.non_pousse(self.va(BRANCHE), 95, P_MANQUANT)


class Refus91Et92(Allege):
    def test_91_protection_des_donnees_reelles_avant_le_releve(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["tools/finish_masking_paths.txt"]))
        r = self.va(BRANCHE)   # pas de relevé : le 91 passe avant
        self.non_pousse(r, 91, re.escape(P_91))
        self.une_ligne("protection-donnees-reelles")

    def test_92_route_r2_avant_le_91_et_le_releve(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["tools/finish_masking_paths.txt"]))
        self.reponse("route_r2", code=1, format=1, causes=[".claude/settings.json"], raison=None)
        self.non_pousse(self.va(BRANCHE), 92)
        self.une_ligne("route-r2")

    def test_le_91_n_est_pas_renvoye_a_une_fusion_protegee(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["tools/finish_masking_paths.txt"]))
        self.assertNotIn("fusionner_protegee", self.sortie(self.va(BRANCHE)))


class SansLecturesRetirees(Allege):
    def test_le_source_de_l_enveloppe_ne_lit_plus_le_juge_ni_la_selection_ni_la_fusion_protegee(self):
        texte = (pm.SOURCE / pm.ENVELOPPE).read_text(encoding="utf-8")
        for motif in ("selection/", "fusionner_protegee", "sans_code", "copie_epinglee", "enregistrement", "preuves-train", "preuves-index", "passe-mac"):
            with self.subTest(motif=motif):
                code = "\n".join(l for l in texte.splitlines() if not l.lstrip().startswith("#"))
                self.assertFalse(motif in code, f"le code de pousser_main.sh nomme encore « {motif} »")


if __name__ == "__main__":
    unittest.main()
