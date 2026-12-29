"""
Change test-strategy-night-pass, décision de l'orchestrateur (F2) : la colonne `suites_vertes` (la onzième) de preuve-lourde.tsv.
Sémantique : la colonne liste TOUTES les suites passées vertes dans la passe de la preuve lourde (la phase portable du conteneur et la passe Mac, complètes) ; jamais une suite rouge ni
instable (même si la sortie la nomme) ; si la liste des suites passées n'est pas disponible pour une phase lancée, la colonne est vide (fermé par défaut du côté de retrait_ancien) ;
une ligne `inchangé` ou `impossible` : colonne vide. Noms séparés par des virgules, dans l'ordre de la sortie (conteneur puis Mac), sans doublon, noms sobres seulement ([A-Za-z0-9_.-]).
Interface imposée (la source de la liste n'est écrite nulle part ailleurs) : une ligne `suites vertes : a b c` (noms séparés par des espaces ou des virgules) dans la sortie de la phase ;
la sortie d'un rejeu n'ajoute jamais de suite : une suite verte au rejeu est instable, donc exclue.

    python3 -m unittest test_suites_vertes   (dans tests/portables_mac)
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_lourde import MAC_VERT, VERT, AvecLourde, vieille_ligne  # noqa: E402

MAC_ROUGE = "TOTAL : 6 tests dans 2 suites · 2 suite(s) en échec : hooks, forme_p_mac · durée totale 3,0 s"
MAC_ROUGE_REJEU = "TOTAL : 3 tests dans 1 suites · 1 suite(s) en échec : hooks · durée totale 1,0 s"


class SuitesVertes(AvecLourde):
    def colonne(self):
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual(len(ligne), 12, ligne)
        return ligne[10]

    def nuit(self, **supplement):
        self.lab.ecrire_lourde([vieille_ligne(self.ancien)])
        self.commit("tools/j1.txt")
        code, sortie, _ = self.lancer(**supplement)
        self.assertEqual(code, 0, sortie)


class NuitVerte(SuitesVertes):
    def test_scenario_toutes_les_suites_passees_vertes_du_conteneur_puis_du_mac(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": VERT + ["suites vertes : s1 s2 s3"]}])
        self.lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT + ["suites vertes : m1 m2"]}])
        self.nuit()
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert")
        self.assertEqual(self.colonne(), "s1,s2,s3,m1,m2")

    def test_les_virgules_sont_admises_les_doublons_et_les_noms_non_sobres_sont_ecartes(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": VERT + ["suites vertes : s1,s2 s1 ../x s3;rm"]}])
        self.lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT + ["suites vertes : s2 m1"]}])
        self.nuit()
        self.assertEqual(self.colonne(), "s1,s2,m1")

    def test_sans_la_liste_la_colonne_est_vide(self):
        self.nuit()
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert")
        self.assertEqual(self.colonne(), "")

    def test_une_phase_sans_liste_rend_toute_la_colonne_vide_jamais_une_liste_partielle(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": VERT + ["suites vertes : s1 s2"]}])   # le Mac ne donne aucune liste
        self.nuit()
        self.assertEqual(self.colonne(), "")

    def test_la_ligne_ne_porte_aucun_chemin(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": VERT + ["suites vertes : s1"]}])
        self.lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT + ["suites vertes : m1"]}])
        self.nuit()
        self.assertNotIn("/", self.colonne())


class NuitRouge(SuitesVertes):
    def setUp(self):
        super().setUp()
        # R-901: the Mac step runs after a red container, so its list counts too (red and unstable names stay excluded)
        self.lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT + ["suites vertes : m1 alpha beta"]}])

    def rouge_conteneur(self, premiere, rejeu):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": premiere}, {"code": 1, "lignes": rejeu}])

    def test_scenario_conteneur_rouge_les_vertes_de_la_passe_jamais_les_rouges_ni_les_instables(self):
        self.rouge_conteneur(["ci_passage : phase portable : rouge · 12 s : alpha beta", "suites vertes : s1 s2"],
                             ["ci_passage : phase portable : rouge · 12 s : alpha", "suites vertes : beta"])
        self.nuit()
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[7], ligne[8]), ("rouge", "alpha", "beta"))
        self.assertEqual(self.colonne(), "s1,s2,m1", "beta est verte au rejeu : instable, donc exclue")

    def test_une_suite_rouge_ou_instable_nommee_dans_la_liste_est_exclue(self):
        self.rouge_conteneur(["ci_passage : phase portable : rouge · 12 s : alpha beta", "suites vertes : s1 alpha beta"],
                             ["ci_passage : phase portable : rouge · 12 s : alpha"])
        self.nuit()
        self.assertEqual(self.colonne(), "s1,m1")

    def test_un_rejeu_entierement_vert_toutes_les_rouges_sont_instables_aucune_n_est_verte(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : alpha", "suites vertes : s1"]}, {"code": 0, "lignes": VERT + ["suites vertes : alpha"]}])
        self.nuit()
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual((ligne[7], ligne[8]), ("", "alpha"))
        self.assertEqual(self.colonne(), "s1,m1,beta", "beta is neither red nor unstable here: green from the Mac list")

    def test_mac_list_missing_after_a_red_container_leaves_the_column_empty(self):
        self.lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT}])
        self.rouge_conteneur(["ci_passage : phase portable : rouge · 12 s : alpha", "suites vertes : s1"], ["ci_passage : phase portable : rouge · 12 s : alpha"])
        self.nuit()
        self.assertEqual(self.lab.appels("mac"), 1)
        self.assertEqual(self.colonne(), "")

    def test_sans_la_liste_de_la_passe_la_colonne_est_vide_meme_si_le_rejeu_en_donne_une(self):
        self.rouge_conteneur(["ci_passage : phase portable : rouge · 12 s : alpha beta"], ["ci_passage : phase portable : rouge · 12 s : alpha", "suites vertes : beta"])
        self.nuit()
        self.assertEqual(self.colonne(), "")

    def test_mac_rouge_les_suites_du_conteneur_puis_celles_du_mac_hors_rouges(self):
        self.lab.doublure("conteneur", [{"code": 0, "lignes": VERT + ["suites vertes : c1"]}])
        self.lab.doublure("mac", [{"code": 1, "lignes": [MAC_ROUGE, "suites vertes : m1 hooks"]}, {"code": 1, "lignes": [MAC_ROUGE_REJEU]}])
        self.nuit()
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7], ligne[8]), ("rouge", "mac", "hooks", "forme_p_mac"))
        self.assertEqual(self.colonne(), "c1,m1")

    def test_phase_base_rouge_aucune_suite_verte_connue(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase base : rouge · 3 s", "suites vertes : s1"]}])
        self.nuit()
        self.assertEqual(self.lab.lignes_lourde()[-1][6], "conteneur")
        self.assertEqual(self.colonne(), "")


    def test_phases_base_et_bout_en_bout_rouges_colonne_vide(self):
        self.lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase base : rouge · 3 s", "ci_passage : phase e2e : rouge · 4 s : passe Playwright", "suites vertes : s1"]}])
        self.nuit()
        ligne = self.lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[7]), ("rouge", "base,e2e"))
        self.assertEqual(self.colonne(), "")

    def alpha_et_base(self, code_rejeu, rejeu):
        premiere = ["ci_passage : phase portable : rouge · 12 s : alpha", "ci_passage : phase base : rouge · 3 s", "suites vertes : s1"]
        self.lab.doublure("conteneur", [{"code": 1, "lignes": premiere}, {"code": code_rejeu, "lignes": rejeu}])
        self.nuit()
        return self.lab.lignes_lourde()[-1]

    def test_alpha_et_base_rouges_rejeu_vert_colonne_vide(self):
        ligne = self.alpha_et_base(0, VERT + ["suites vertes : alpha"])
        self.assertEqual((ligne[5], ligne[7], ligne[8]), ("rouge", "base", "alpha"))
        self.assertEqual(self.colonne(), "")

    def test_alpha_et_base_rouges_rejeu_rouge_colonne_vide(self):
        ligne = self.alpha_et_base(1, ["ci_passage : phase portable : rouge · 12 s : alpha"])
        self.assertEqual((ligne[5], ligne[7], ligne[8]), ("rouge", "base,alpha", ""))
        self.assertEqual(self.colonne(), "")


class AutresVerdicts(SuitesVertes):
    def test_une_ligne_inchange_porte_la_colonne_vide(self):
        self.lab.ecrire_lourde([vieille_ligne(self.lab.sommet())])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "inchangé")
        self.assertEqual(self.colonne(), "")

    def test_une_ligne_impossible_porte_la_colonne_vide(self):
        self.lab.doublure("conteneur", [{"code": 2, "lignes": ["suites vertes : s1"]}])
        self.nuit()
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "impossible")
        self.assertEqual(self.colonne(), "")

    def test_l_en_tete_porte_la_onzieme_colonne_une_seule_fois(self):
        self.nuit()
        entete = (self.lab.job / "preuve-lourde.tsv").read_text(encoding="utf-8").splitlines()[0].split("\t")
        self.assertEqual((len(entete), entete[10], entete[-1]), (12, "suites_vertes", "phases"))


if __name__ == "__main__":
    unittest.main()
