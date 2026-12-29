"""
test-strategy-push-inherited-red, tâche 1.3 (design D5, D6 ; R-20261216-52 (1)) : l'ENVELOPPE pousser_main.sh, sur son banc (le banc de test_enveloppe_pousser_main.py, copie jetable de tools/outils_figes/pousser_main.sh ;
l'enveloppe figée installée n'est jamais touchée, rien n'est poussé ailleurs que dans l'origine nue jetable), admet un relevé `herite` et liste les rouges hérités.

Relevé `herite` (interfaces du design D3, lues ici) : `{"format": 2, "arbre", "base", "debut", "duree_s", "gardes": [{"suite", "code"}], "produit", "masquage", "heritees": [{"suite", "tests": [{"test", "genre"}]}], "verdict": "herite"}`.
Admis seulement si : base = commit de main ; tous les codes de gardes 0 ; heritees non vide ; aucune suite de heritees dans tests/suites_protection.txt (union de main et du sommet, jamais le champ gardes) ;
masquage conforme ou absent tant que la plage ne touche pas la liste de masquage. Phrases : `pousser_main : rouges hérités de main : <suite>.<test>, ...` avant la poussée ;
refus 95 `pousser_main : rouges hérités non prouvés pour l'arbre <court>` ; causes du journal `poussee-rouges-herites` et `herite-non-prouve`.
H4 (design) : l'enveloppe en service ne lit que `vert` et `rouge` et refuse tout autre verdict ; ici, ce banc la voit rouge pour les mêmes raisons que celles du code à écrire (la poussée d'un relevé herite est refusée tant que D5 n'est pas posé).

    uv run --with pyyaml python tests/outils_figes_pousser/test_enveloppe_pousser_main_herite.py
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
PROTECTION = "secret_scan # garde\nidentifiants_personnels # garde\nmigrations_groupees # garde\n"
CHEMIN_PROTECTION = "tests/suites_protection.txt"
HERITEES = [{"suite": "flux_config", "tests": [{"test": "test_a", "genre": "echec"}]}]
P_NON_PROUVE = r"pousser_main : rouges hérités non prouvés pour l'arbre ([0-9a-f]{7,40})"


# Doublure FIGÉE de tools/select_suites.py dans la copie figée (copie/tools/select_suites.py), au contrat de test_gardes.py : `--gardes <révision>` imprime une suite par ligne, triée, de la liste lue À CETTE
# révision ; illisible : code 2, stdout vide. Un appel par ligne dans aux/appels.jsonl ; aux/echec-select_suites.txt = « tout » ou une révision : le lecteur échoue pour elle (code 2).
LECTEUR_GARDES = r'''import json, os, subprocess, sys
aux = __AUX__
argv = sys.argv[1:]
with open(os.path.join(aux, "appels.jsonl"), "a") as f:
    f.write(json.dumps({"outil": "select_suites", "argv": argv, "cwd": os.path.realpath(os.getcwd()), "isole": bool(sys.flags.isolated)}) + "\n")
if len(argv) != 2 or argv[0] != "--gardes" or argv[1].startswith("-"):
    sys.exit(2)
echec = os.path.join(aux, "echec-select_suites.txt")
if os.path.exists(echec) and open(echec).read().strip() in ("tout", argv[1]):
    sys.stderr.write("select_suites : liste des gardes illisible\n")
    sys.exit(2)
r = subprocess.run(["git", "show", argv[1] + ":tests/suites_protection.txt"], capture_output=True, text=True)
noms = sorted({l.split("#")[0].strip().split(":")[0].split()[0] for l in r.stdout.splitlines() if l.split("#")[0].strip()}) if r.returncode == 0 else []
if not noms:
    sys.exit(2)
print("\n".join(noms))
'''


class Herite(al.Allege):
    def installer(self, texte=None):
        super().installer(texte)
        self.ecrire(self.figes / "copie" / "tools" / "select_suites.py", LECTEUR_GARDES.replace("__AUX__", repr(str(self.aux))))
        self.releve()

    def setUp(self):
        super().setUp()
        self.refaire({CHEMIN_PROTECTION: PROTECTION}, {})

    def refaire(self, sur_main, sur_branche):
        """Repart de la base du banc : un commit de main (fichiers de sur_main ; None retire), poussé à l'origine, puis la branche BRANCHE d'un commit au-dessus (fichiers de sur_branche)."""
        self.git("checkout", "-q", "main")
        self._ecrire_fichiers(sur_main)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "main : liste des gardes")
        self.git("push", "-q", "origin", "main")
        self.c0 = self.main_avant = self.main()
        self.git("checkout", "-q", "-B", BRANCHE, "main")
        self._ecrire_fichiers({"tools/exemple.py": "x = 2\n", **sur_branche})
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "branche")
        self.sommet = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "main")
        self.mettre_a_jour_vert(self.c0)
        self.revue()

    def _ecrire_fichiers(self, fichiers):
        for chemin, texte in fichiers.items():
            cible = self.workspace / chemin
            if texte is None:
                cible.unlink()
            else:
                self.ecrire(cible, texte)

    def releve_herite(self, heritees=HERITEES, base=None, gardes=(("secret_scan", 0), ("identifiants_personnels", 0)), masquage=None, verdict="herite", format=2):
        d = self.donnees / "ci" / "avant-poussee"
        d.mkdir(parents=True, exist_ok=True)
        arbre = self.arbre()
        (d / f"{arbre}.json").write_text(json.dumps({"format": format, "arbre": arbre, "base": base or self.c0, "debut": "2026-12-16T08:00:00Z", "duree_s": 42.5,
                                                     "gardes": [{"suite": s, "code": c} for s, c in gardes], "produit": {"lancees": ["flux_config"], "coupees": []},
                                                     "masquage": masquage, "heritees": heritees, "verdict": verdict}), encoding="utf-8")

    def refus_non_prouve(self, r):
        self.non_pousse(r, 95, P_NON_PROUVE)
        self.assertTrue(self.arbre().startswith(re.search(P_NON_PROUVE, self.sortie(r)).group(1)))
        champs = self.journal()
        self.assertEqual(len(champs), 1, champs)
        self.assertIn("herite-non-prouve", champs[0])
        self.assertNotIn(BRANCHE, "\t".join(champs[0]))

    def causes(self):
        return [c for ligne in self.journal() for c in ligne]


class Admission(Herite):
    def test_rouges_herites_pousses_et_listes(self):
        self.releve_herite()
        r = self.va(BRANCHE)
        self.pousse(r)
        self.assertIn("pousser_main : rouges hérités de main : flux_config.test_a", self.sortie(r))
        self.assertIn("poussee-rouges-herites", self.causes())
        self.assertEqual(len(self.journal()), 1)

    def test_plusieurs_rouges_listes_separes_par_virgule(self):
        self.releve_herite(heritees=[{"suite": "flux_config", "tests": [{"test": "test_a", "genre": "echec"}, {"test": "test_b", "genre": "erreur"}]},
                                     {"suite": "db", "tests": [{"test": "test_c", "genre": "echec"}]}])
        r = self.va(BRANCHE)
        self.pousse(r)
        self.assertIn("pousser_main : rouges hérités de main : flux_config.test_a, flux_config.test_b, db.test_c", self.sortie(r))

    def test_la_ligne_ne_nomme_ni_branche_ni_chemin(self):
        self.releve_herite()
        r = self.va(BRANCHE)
        ligne = [l for l in self.sortie(r).splitlines() if "rouges hérités de main" in l]
        self.assertEqual(len(ligne), 1, self.sortie(r))
        self.assertNotIn(BRANCHE, ligne[0])
        self.assertNotIn("/", ligne[0])

    def test_un_releve_vert_de_format_2_avec_liste_vide_est_toujours_admis(self):
        self.releve_herite(heritees=[], verdict="vert")
        self.pousse(self.va(BRANCHE))
        self.assertIn("poussee", self.causes())


class LecteurDesGardes(Herite):
    """Décision d'Ulysse (17/12) : l'enveloppe lit la liste des gardes par le lecteur de tools/ (select_suites.py --gardes <révision>, lu dans la copie figée), jamais par un nom de fichier de test."""

    def appels_lecteur(self):
        return [a for a in self.appels() if a["outil"] == "select_suites"]

    def test_l_enveloppe_appelle_le_lecteur_pour_main_et_pour_le_sommet(self):
        self.releve_herite()
        self.pousse(self.va(BRANCHE))
        appels = self.appels_lecteur()
        self.assertCountEqual([a["argv"] for a in appels], [["--gardes", self.main_avant], ["--gardes", self.sommet]])
        for a in appels:
            self.assertTrue(a["isole"], "python3 -I")
            self.assertEqual(a["cwd"], str(self.workspace.resolve()))

    def test_le_texte_de_l_enveloppe_nomme_le_lecteur_et_aucun_chemin_de_test(self):
        texte = (pm.SOURCE / pm.ENVELOPPE).read_text(encoding="utf-8")
        self.assertIn("select_suites", texte)
        self.assertIn("--gardes", texte)
        self.assertIn("copie/tools/select_suites.py", [m for ligne in texte.splitlines() if ligne.startswith("fige_verifier") for m in ligne.split()], "le lecteur est dans les empreintes verifiées")
        self.assertNotIn("suites_protection", texte, "la liste n'est pas cherchée par son nom")
        self.assertNotRegex(texte, r"\b(tests|mothra)/")

    def test_lecteur_en_echec_pour_main_aucun_heritage(self):
        self.releve_herite()
        (self.aux / "echec-select_suites.txt").write_text(self.main_avant, encoding="utf-8")
        self.refus_non_prouve(self.va(BRANCHE))
        self.assertTrue(self.appels_lecteur(), "le lecteur a été appelé")

    def test_lecteur_en_echec_pour_le_sommet_aucun_heritage(self):
        self.releve_herite()
        (self.aux / "echec-select_suites.txt").write_text(self.sommet, encoding="utf-8")
        self.refus_non_prouve(self.va(BRANCHE))
        self.assertTrue(self.appels_lecteur(), "le lecteur a été appelé")

    def test_lecteur_en_echec_pour_les_deux_aucun_heritage(self):
        self.releve_herite()
        (self.aux / "echec-select_suites.txt").write_text("tout", encoding="utf-8")
        self.refus_non_prouve(self.va(BRANCHE))
        self.assertTrue(self.appels_lecteur(), "le lecteur a été appelé")

    def test_lecteur_absent_de_la_copie_figee_refus_97_aucun_heritage(self):
        self.releve_herite()
        (self.figes / "copie" / "tools" / "select_suites.py").unlink()
        self.releve()
        r = self.va(BRANCHE)
        self.non_pousse(r, 97)
        self.assertNotIn("poussee-rouges-herites", self.causes())
        self.assertNotIn("poussee", self.causes())

    def test_lecteur_en_echec_ne_gene_pas_un_releve_vert(self):
        self.releve_herite(heritees=[], verdict="vert")
        (self.aux / "echec-select_suites.txt").write_text("tout", encoding="utf-8")
        self.pousse(self.va(BRANCHE))


class Refus(Herite):
    def test_base_autre_que_main(self):
        self.releve_herite(base="f" * 40)
        self.refus_non_prouve(self.va(BRANCHE))

    def test_garde_dans_la_liste_heritee_et_dans_gardes(self):
        self.releve_herite(heritees=[{"suite": "secret_scan", "tests": [{"test": "test_a", "genre": "echec"}]}])
        self.refus_non_prouve(self.va(BRANCHE))

    def test_garde_choisie_comme_produit_cote_enveloppe(self):
        self.releve_herite(heritees=[{"suite": "identifiants_personnels", "tests": [{"test": "test_a", "genre": "echec"}]}], gardes=(("secret_scan", 0),))
        self.refus_non_prouve(self.va(BRANCHE))

    def test_un_code_de_garde_non_nul(self):
        self.releve_herite(gardes=(("secret_scan", 1), ("identifiants_personnels", 0)))
        self.refus_non_prouve(self.va(BRANCHE))

    def test_garde_retiree_de_la_liste_par_la_branche_reste_une_garde(self):
        self.refaire({CHEMIN_PROTECTION: PROTECTION}, {CHEMIN_PROTECTION: "secret_scan # garde\n"})
        self.releve_herite(heritees=[{"suite": "migrations_groupees", "tests": [{"test": "test_a", "genre": "echec"}]}])
        self.refus_non_prouve(self.va(BRANCHE))

    def test_garde_ajoutee_a_la_liste_par_la_branche_est_une_garde(self):
        self.refaire({CHEMIN_PROTECTION: PROTECTION}, {CHEMIN_PROTECTION: PROTECTION + "flux_config # garde\n"})
        self.releve_herite()
        self.refus_non_prouve(self.va(BRANCHE))

    def test_liste_des_gardes_illisible_au_sommet(self):
        self.refaire({CHEMIN_PROTECTION: PROTECTION}, {CHEMIN_PROTECTION: None})
        self.releve_herite()
        self.refus_non_prouve(self.va(BRANCHE))

    def test_liste_des_gardes_illisible_sur_main(self):
        self.refaire({CHEMIN_PROTECTION: None}, {CHEMIN_PROTECTION: PROTECTION})
        self.releve_herite()
        self.refus_non_prouve(self.va(BRANCHE))

    def test_masquage_non_conforme_dans_un_releve_herite(self):
        self.releve_herite(masquage={"etat": "refuse", "sommet": self.sommet, "raisons": ["masquage-mesure-ecart"]})
        self.refus_non_prouve(self.va(BRANCHE))

    def test_liste_heritee_vide(self):
        self.releve_herite(heritees=[])
        self.refus_non_prouve(self.va(BRANCHE))

    def test_releve_rouge_reste_refuse_meme_avec_une_liste_heritee(self):
        self.releve_herite(verdict="rouge")
        r = self.va(BRANCHE)
        self.non_pousse(r, 95, al.P_ROUGE)
        self.assertIn("releve-rouge", self.causes())

    def test_plage_sensible_sans_revue_d_argus(self):
        self.voie(["tools/finish_masking_paths.txt"])
        (self.donnees / "revue-poussee" / f"{self.arbre()}.json").unlink()
        self.releve_herite()
        self.non_pousse(self.va(BRANCHE), 95, al.P_REVUE)

    def test_plage_sensible_avec_revue_verte_est_admise(self):
        self.voie(["tools/finish_masking_paths.txt"])
        self.releve_herite()
        self.pousse(self.va(BRANCHE))


if __name__ == "__main__":
    unittest.main()
