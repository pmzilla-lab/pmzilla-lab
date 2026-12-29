"""
Change train-run-tree-follows-main (tâches 4.3, rangées 7 à 10 du tableau « Tests » du design, D5) : une preuve lourde `rouge` ou `impossible` garde ses fichiers de sortie dans
<dossier du job>/sorties-lourdes/<début>-<sommet12>/ (dossier 700, fichiers 600), hors du dossier que chaque lancement retire ; dix dossiers gardés au plus (PM_SORTIES_GARDEES) ; une copie ou un
élagage en échec ne change ni la ligne, ni le verdict, ni la marque de nuit, ni le code de sortie ; `vert` et `inchangé` ne copient rien. Tests écrits avant le code (rouges : le script
retire les sorties avec le dossier du lab). Le vrai script, des doublures dans un dossier temporaire (aide_portables), un dépôt jetable ; aucun Colima, aucun conteneur.

    bash tests/run_all.sh portables_mac
"""
import os
import re
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, SCRIPT, Laboratoire, appeler, sans_doublures  # noqa: E402

VERT = ["ci_passage : phase portable : verte · 5 s", "ci_passage : phase base : verte · 5 s", "ci_passage : phase e2e : verte · 5 s · 3 tests"]
MAC_VERT = ["TOTAL : 3 tests dans 1 suites · tous réussis · durée totale 1,0 s"]
MAC_ROUGE = ["suite hooks : 1 test en échec (sortie du Mac, ligne 1)", "TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : hooks · durée totale 3,0 s"]
CONTENEUR_ROUGE = ["ci_passage : phase portable : rouge · 12 s : alpha"]
FORME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-[0-9a-f]{12}$")
FICHIERS_ADMIS = {"sortie-mac.txt", "sortie-conteneur.txt", "sortie-preparation.txt", "sortie-colima.txt", "sortie-mecanique-1.txt", "sortie-mecanique-2.txt"}


def texte(lignes):
    return "".join(ligne + "\n" for ligne in lignes)


def ligne_vert(sommet):
    return ["2026-01-01T03:00:00", "2026-01-01T03:40:00", "2400", sommet, sommet, "vert", "", "", "", ""]


class AvecSorties(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)
        self.poser(self.lab, conteneur=[{"code": 0, "lignes": VERT}], mac=[{"code": 0, "lignes": MAC_VERT}])
        self.gardees = self.lab.job / "sorties-lourdes"

    def poser(self, lab, conteneur, mac):
        lab.doublure("conteneur", conteneur)
        lab.doublure("mac", mac)
        lab.doublure("mecanique", [{"code": 0}, {"code": 0}])
        lab.doublure("colima", [{"code": 0}])

    def lancer(self, lab=None, **supplement):
        lab = lab or self.lab
        env = {"PORTABLES_MAC_CONTENEUR": str(lab.faux / "conteneur"), "PORTABLES_MAC_MAC": str(lab.faux / "mac"),
               "PORTABLES_MAC_MECANIQUE": str(lab.faux / "mecanique"), "PORTABLES_MAC_COLIMA": str(lab.faux / "colima")}
        env.update(supplement)
        return lab.lancer(**env)

    def dossiers_gardes(self):
        return sorted(p.name for p in self.gardees.iterdir()) if self.gardees.exists() else []

    def nom_attendu(self, ligne):
        """Le nom du dossier gardé d'après la ligne de preuve-lourde.tsv : début avec - pour :, tiret, douze premiers caractères du sommet."""
        return ligne[0].replace(":", "-") + "-" + ligne[3][:12]

    def deja_la(self, noms, avec_fichier=True):
        self.gardees.mkdir(parents=True, exist_ok=True)
        for nom in noms:
            d = self.gardees / nom
            d.mkdir()
            d.chmod(0o700)
            if avec_fichier:
                f = d / "sortie-mac.txt"
                f.write_text("ancienne sortie " + nom + "\n", encoding="utf-8")
                f.chmod(0o600)


class SortiesGardees(AvecSorties):
    def test_rouge_a_l_etape_mac_un_dossier_garde_la_sortie_du_mac_octet_pour_octet(self):
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": MAC_ROUGE}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6], ligne[7]), ("rouge", "mac", "hooks"))
        nom = self.nom_attendu(ligne)
        self.assertRegex(nom, FORME)
        self.assertEqual(self.dossiers_gardes(), [nom], "un seul dossier gardé, nommé d'après la ligne")
        dossier = self.gardees / nom
        self.assertEqual((dossier / "sortie-mac.txt").read_bytes(), texte(MAC_ROUGE).encode("utf-8"))
        self.assertTrue((dossier / "sortie-conteneur.txt").exists(), "la sortie du conteneur, étape qui a tourné avant le Mac, est gardée aussi")
        self.assertLessEqual({p.name for p in dossier.iterdir()}, FICHIERS_ADMIS)
        self.assertIn(PREFIXE + "sortie de la preuve lourde gardée : " + nom, sortie)
        self.assertEqual(lab.appels("lanceur"), 0, "aucun rejeu ne suit la preuve lourde")
        self.assertEqual(lab.lignes_resultats(), [], "aucune ligne de rejeu")

    def test_modes_700_et_600_et_aucun_chemin_dans_la_ligne(self):
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": MAC_ROUGE}])
        self.lancer()
        (nom,) = self.dossiers_gardes()
        dossier = self.gardees / nom
        self.assertEqual(stat.S_IMODE(os.stat(dossier).st_mode), 0o700)
        fichiers = list(dossier.iterdir())
        self.assertTrue(fichiers)
        for f in fichiers:
            self.assertEqual(stat.S_IMODE(os.stat(f).st_mode), 0o600, f.name)
        brut = (lab.job / "preuve-lourde.tsv").read_text(encoding="utf-8")
        for morceau in ("sorties-lourdes", str(lab.job), nom, "/", "sortie-"):
            self.assertNotIn(morceau, brut)
        self.assertEqual(len(lab.lignes_lourde()[-1]), 12)

    def test_impossible_a_l_etape_conteneur_garde_la_sortie_du_conteneur_et_aucune_du_mac(self):
        lab = self.lab
        sortie_conteneur = ["ci_passage : conteneur indisponible (faux)"]
        lab.doublure("conteneur", [{"code": 2, "lignes": sortie_conteneur}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "conteneur"))
        (nom,) = self.dossiers_gardes()
        self.assertEqual(nom, self.nom_attendu(ligne))
        self.assertEqual((self.gardees / nom / "sortie-conteneur.txt").read_bytes(), texte(sortie_conteneur).encode("utf-8"))
        self.assertFalse((self.gardees / nom / "sortie-mac.txt").exists())
        self.assertEqual(lab.appels("mac"), 0)
        self.assertIn(PREFIXE + "sortie de la preuve lourde gardée : " + nom, sortie)

    def test_rouge_a_l_etape_conteneur_garde_la_sortie_du_conteneur(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": CONTENEUR_ROUGE}])
        self.lancer()
        (nom,) = self.dossiers_gardes()
        self.assertEqual((self.gardees / nom / "sortie-conteneur.txt").read_bytes(), texte(CONTENEUR_ROUGE).encode("utf-8"))

    def test_impossible_a_l_etape_attente_aucun_fichier_aucun_dossier_aucune_phrase(self):
        lab = self.lab
        lab.lecteur([2])   # un train tient la place dès la première lecture : la preuve lourde n'atteint aucune étape
        code, sortie, _ = self.lancer(PORTABLES_MAC_PLAFOND="3")
        self.assertEqual(code, 0, sortie)
        ligne = lab.lignes_lourde()[-1]
        self.assertEqual((ligne[5], ligne[6]), ("impossible", "attente"))
        self.assertEqual(self.dossiers_gardes(), [])
        self.assertNotIn("sortie de la preuve lourde gardée", sortie)

    def test_vert_aucun_dossier_et_les_dossiers_gardes_sont_intacts(self):
        lab = self.lab
        self.deja_la(["2025-01-01T03-00-00-aaaaaaaaaaaa", "2025-01-02T03-00-00-bbbbbbbbbbbb"])
        avant = lab.instantane(self.gardees)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.lignes_lourde()[-1][5], "vert")
        self.assertEqual(lab.instantane(self.gardees), avant)
        self.assertNotIn("sortie de la preuve lourde gardée", sortie)

    def test_vert_sans_dossier_gardes_ne_cree_pas_le_dossier(self):
        self.lancer()
        self.assertFalse(self.gardees.exists())

    def test_inchange_aucune_copie_et_les_dossiers_gardes_sont_intacts(self):
        lab = self.lab
        lab.ecrire_lourde([ligne_vert(lab.sommet())])
        self.deja_la(["2025-01-01T03-00-00-aaaaaaaaaaaa"])
        avant = lab.instantane(self.gardees)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.lignes_lourde()[-1][5], "inchangé")
        self.assertEqual(lab.instantane(self.gardees), avant)
        self.assertNotIn("sortie de la preuve lourde gardée", sortie)


class Borne(AvecSorties):
    ANCIENS = [f"2025-01-{jour:02d}T03-00-00-" + f"{jour:02x}" * 6 for jour in range(1, 11)]

    def test_dix_dossiers_presents_un_onzieme_garde_le_plus_ancien_est_retire_dix_restent(self):
        lab = self.lab
        self.deja_la(self.ANCIENS)
        etranger = self.gardees / "dossier-etranger"
        etranger.mkdir()
        (etranger / "a.txt").write_text("à moi\n", encoding="utf-8")
        (self.gardees / "0000-note.txt").write_text("fichier étranger\n", encoding="utf-8")
        (self.gardees / "0000-ancien-d-une-autre-forme").mkdir()
        lab.doublure("mac", [{"code": 1, "lignes": MAC_ROUGE}])
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        nouveau = self.nom_attendu(lab.lignes_lourde()[-1])
        gardes = [n for n in self.dossiers_gardes() if FORME.match(n)]
        self.assertEqual(len(gardes), 10)
        self.assertEqual(gardes, sorted(self.ANCIENS[1:] + [nouveau]), "le plus ancien est retiré, le nouveau est gardé")
        self.assertFalse((self.gardees / self.ANCIENS[0]).exists())
        self.assertEqual((etranger / "a.txt").read_text(encoding="utf-8"), "à moi\n")
        self.assertTrue((self.gardees / "0000-note.txt").exists())
        self.assertTrue((self.gardees / "0000-ancien-d-une-autre-forme").is_dir(), "seule la forme des dossiers gardés est retirée, jamais un nom étranger")

    def test_neuf_dossiers_presents_aucun_retrait(self):
        self.deja_la(self.ANCIENS[:9])
        self.lab.doublure("mac", [{"code": 1, "lignes": MAC_ROUGE}])
        self.lancer()
        self.assertEqual(len(self.dossiers_gardes()), 10)
        self.assertTrue(set(self.ANCIENS[:9]) <= set(self.dossiers_gardes()))

    def test_la_borne_est_une_constante_du_script_egale_a_10(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIsNotNone(re.search(r"(?m)^PM_SORTIES_GARDEES=10\b", source), "constante PM_SORTIES_GARDEES=10 absente de tools/portables_mac.sh")

    def test_la_variable_de_test_change_la_borne(self):
        lab = self.lab
        self.deja_la(self.ANCIENS[:4])
        lab.doublure("mac", [{"code": 1, "lignes": MAC_ROUGE}])
        self.lancer(PORTABLES_MAC_SORTIES_GARDEES="2")
        nouveau = self.nom_attendu(lab.lignes_lourde()[-1])
        self.assertEqual(self.dossiers_gardes(), sorted([self.ANCIENS[3], nouveau]))

    def test_la_variable_de_test_compte_parmi_les_variables_de_test_refusees_sous_launchd(self):
        # le script sourcé, sans rien lancer : la fonction que le refus du code 6 consulte reconnaît la variable, seule dans l'environnement
        self.assertEqual(appeler("pm_variable_de_test", env={"PORTABLES_MAC_SORTIES_GARDEES": "2"}).returncode, 0)
        self.assertNotEqual(appeler("pm_variable_de_test").returncode, 0, "sans variable de test, rien n'est refusé")

    def test_la_variable_de_test_est_refusee_sous_launchd(self):
        lab = Laboratoire(self)
        code, sortie, _ = lab.lancer(PORTABLES_MAC_SORTIES_GARDEES="2", XPC_SERVICE_NAME="com.pmzilla.portables-mac", **sans_doublures())
        self.assertEqual(code, 6, sortie)
        self.assertEqual(lab.lignes_resultats() if lab.resultats.exists() else [], [])
        self.assertFalse((lab.job / "sorties-lourdes").exists())


class CopieImpossible(AvecSorties):
    def test_une_copie_qui_echoue_ne_change_ni_la_ligne_ni_le_code(self):
        # témoin : même scénario dans un second laboratoire où la copie réussit ; le premier a un FICHIER à la place du dossier des sorties gardées
        temoin = Laboratoire(self)
        self.poser(temoin, [{"code": 0, "lignes": VERT}], [{"code": 1, "lignes": MAC_ROUGE}])
        code_t, sortie_t, _ = self.lancer(temoin)
        lab = self.lab
        lab.doublure("mac", [{"code": 1, "lignes": MAC_ROUGE}])
        lab.job.mkdir(parents=True, exist_ok=True)
        self.gardees.write_text("un fichier là où le dossier des sorties gardées devrait être\n", encoding="utf-8")
        code, sortie, _ = self.lancer()
        self.assertEqual(code, code_t, sortie)
        self.assertEqual(code, 0)
        self.assertIn(PREFIXE + "sortie de la preuve lourde non gardée", sortie)
        self.assertNotIn("sortie de la preuve lourde gardée :", sortie)
        self.assertNotIn("non gardée", sortie_t)
        ligne, ligne_t = lab.lignes_lourde()[-1], temoin.lignes_lourde()[-1]
        self.assertEqual(len(ligne), 12, ligne)
        self.assertEqual(ligne[5:11], ligne_t[5:11], "verdict, étape, suites, instables, lentes et suites vertes : ceux d'un lancement avec copie")
        # colonne 12 (phases) : durées mesurées, donc jamais identiques d'un lancement à l'autre ; mêmes clés dans le même ordre, valeurs entières >= 0
        def cles(colonne):
            return [morceau.split("=")[0] for morceau in colonne.split(",")]
        def valeurs(colonne):
            return [morceau.split("=")[1] for morceau in colonne.split(",")]
        self.assertEqual(cles(ligne[11]), cles(ligne_t[11]), "mêmes phases, dans le même ordre, qu'un lancement avec copie")
        for valeur in valeurs(ligne[11]):
            self.assertRegex(valeur, r"^[0-9]+$", "durée entière et non négative : " + ligne[11])
        self.assertEqual((ligne[5], ligne[6], ligne[7]), ("rouge", "mac", "hooks"))
        self.assertFalse((lab.donnees / "ci" / "preuve-nuit-rouge").exists(), "la nuit n'écrit plus aucune marque (voie 1)")
        self.assertEqual(lab.appels("lanceur"), 0, "aucun rejeu ne suit la preuve lourde")
        self.assertEqual(lab.lignes_resultats(), [], "aucune ligne de rejeu")
        self.assertTrue(self.gardees.is_file(), "le fichier étranger n'est pas touché")


if __name__ == "__main__":
    unittest.main()
