"""Tâche 1.1 : les règles du script en fonctions (le verdict, les suites lentes, la ligne de résultat, la règle de saut), sans lancer de pass.

Le script est sourcé : il ne s'exécute que lancé directement. Les fonctions lisent le fichier des durées du lanceur (colonne du verdict) et
jamais son affichage.
"""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import (ENTETE_RESULTATS, sans_horodatage, appeler, ecrire_durees, ecrire_resultats, ligne_durees, ligne_resultat,  # noqa: E402
                            lire_resultats)
from test_rejeu_par_test import Laboratoire2  # noqa: E402

SOMMET = "a" * 40
AUTRE = "b" * 40


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dossier = Path(self.tmp.name)

    def durees(self, lignes):
        return ecrire_durees(self.dossier / "durees.tsv", lignes)

    def sortie(self, code, *args):
        fait = appeler(code, *args)
        self.assertEqual(fait.returncode, 0, fait.stderr)
        return fait.stdout.strip()


class Verdict(AvecDossier):
    def replay(self, premiere, *seules):
        """The verdict the pass writes, from the real script: `premiere` is the first run, `seules` the lines of each red suite relaunched alone, in order.
        Returns (verdict, confirmed reds, non reproduced reds) of the result line."""
        lab = Laboratoire2(self)
        code_de = lambda lignes: 0 if all("\tok\t" in ligne for ligne in lignes) else 1
        lab.lanceur([{"code": code_de(lignes), "lignes": lignes} for lignes in (premiere, *seules)])
        code, sortie, _ = lab.rejouer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(lab.appels("lanceur"), 1 + len(seules), sortie)
        (ligne,) = lab.lignes_resultats()
        return (ligne[4], ligne[7], ligne[8])

    def test_premier_lancement_vert(self):
        f = self.durees([ligne_durees("A", "alpha", "python", "2.0", "ok"), ligne_durees("A", "beta", "shell", "3.0", "ok")])
        self.assertEqual(self.sortie('pm_rouges "$1" A', f), "")
        self.assertEqual(self.replay([ligne_durees("A", "alpha", "python", "2.0", "ok"), ligne_durees("A", "beta", "shell", "3.0", "ok")]),
                         ("vert", "", ""))

    def test_rouge_non_reproduit(self):
        self.assertEqual(self.replay([ligne_durees("A", "alpha", "python", "2.0", "échec"), ligne_durees("A", "beta", "shell", "3.0", "ok")],
                                     [ligne_durees("B", "alpha", "python", "2.0", "ok")]),
                         ("rouge non reproduit", "", "alpha"))

    def test_rouge_confirme(self):
        self.assertEqual(self.replay([ligne_durees("A", "alpha", "python", "2.0", "échec")], [ligne_durees("B", "alpha", "python", "2.0", "échec")]),
                         ("rouge confirmé", "alpha", ""))

    def test_delai_depasse_est_un_rouge(self):
        f = self.durees([ligne_durees("A", "alpha", "python", "1800.0", "délai"), ligne_durees("B", "alpha", "python", "2.0", "ok")])
        self.assertEqual(self.sortie('pm_rouges "$1" A', f), "alpha")
        self.assertEqual(self.replay([ligne_durees("A", "alpha", "python", "1800.0", "délai")], [ligne_durees("B", "alpha", "python", "2.0", "ok")]),
                         ("rouge non reproduit", "", "alpha"))

    def test_un_nom_a_deux_genres(self):
        # « alpha » existe en Python et en shell : le nom couvre les deux ; il est rouge si l'une des deux lignes l'est, et compté une fois.
        f = self.durees([ligne_durees("A", "alpha", "python", "2.0", "échec"), ligne_durees("A", "alpha", "shell", "3.0", "ok"),
                         ligne_durees("B", "alpha", "python", "2.0", "ok"), ligne_durees("B", "alpha", "shell", "3.0", "échec")])
        self.assertEqual(self.sortie('pm_rouges "$1" A', f), "alpha")
        self.assertEqual(self.sortie('pm_confirmees "$1" A B', f), "alpha")
        self.assertEqual(self.replay([ligne_durees("A", "alpha", "python", "2.0", "échec"), ligne_durees("A", "alpha", "shell", "3.0", "ok")],
                                     [ligne_durees("B", "alpha", "python", "2.0", "ok"), ligne_durees("B", "alpha", "shell", "3.0", "échec")]),
                         ("rouge confirmé", "alpha", ""))

    def test_listes_de_noms_separees_par_une_virgule(self):
        f = self.durees([ligne_durees("A", "alpha", "python", "2", "échec"), ligne_durees("A", "beta", "python", "2", "échec"),
                         ligne_durees("A", "gamma", "shell", "2", "échec"), ligne_durees("A", "delta", "python", "2", "ok"),
                         ligne_durees("B", "beta", "python", "2", "échec"), ligne_durees("B", "alpha", "python", "2", "ok"),
                         ligne_durees("B", "gamma", "shell", "2", "ok")])
        self.assertEqual(self.sortie('pm_rouges "$1" A', f), "alpha\nbeta\ngamma")
        self.assertEqual(self.sortie('pm_confirmees "$1" A B', f), "beta")
        premiere = [ligne_durees("A", "alpha", "python", "2", "échec"), ligne_durees("A", "beta", "python", "2", "échec"),
                    ligne_durees("A", "gamma", "shell", "2", "échec"), ligne_durees("A", "delta", "python", "2", "ok")]
        self.assertEqual(self.replay(premiere, [ligne_durees("B", "alpha", "python", "2", "ok")], [ligne_durees("C", "beta", "python", "2", "échec")],
                                     [ligne_durees("D", "gamma", "shell", "2", "ok")]),
                         ("rouge confirmé", "beta", "alpha,gamma"))

    def test_identifiants_dans_l_ordre_du_fichier(self):
        f = self.durees([ligne_durees("A", "alpha", "python", "2", "ok"), ligne_durees("A", "beta", "python", "2", "ok"),
                         ligne_durees("B", "alpha", "python", "2", "ok")])
        self.assertEqual(self.sortie('pm_identifiants "$1"', f), "A\nB")

    def test_nombre_de_suites_du_premier_lancement(self):
        f = self.durees([ligne_durees("A", "preparation", "uv", "1", "ok"), ligne_durees("A", "alpha", "python", "2", "ok"),
                         ligne_durees("A", "alpha", "shell", "2", "ok"), ligne_durees("A", "beta", "python", "2", "ok"),
                         ligne_durees("B", "alpha", "python", "2", "ok")])
        self.assertEqual(self.sortie('pm_nombre_suites "$1" A', f), "3")


class Impossible(AvecDossier):
    ETAPES = ("archive", "dépôt", "npm", "lanceur", "attente", "train")

    def test_chaque_etape_est_ecrite_et_seulement_pour_impossible(self):
        for etape in self.ETAPES:
            with self.subTest(etape=etape):
                f = self.dossier / f"resultats-{etape}.tsv"
                self.sortie('pm_ecrire_resultat "$1" 2026-01-01T04:30:00 2026-01-01T04:31:00 60 "$2" impossible "$3" 7 x y z', f, SOMMET, etape)
                (ligne,) = lire_resultats(f)
                self.assertEqual((ligne[4], ligne[5]), ("impossible", etape))
                # aucune suite comptée, aucun nom
                self.assertEqual((ligne[6], ligne[7], ligne[8], ligne[9]), ("0", "", "", ""))

    def test_une_etape_hors_liste_est_refusee_sans_rien_ecrire(self):
        f = self.dossier / "resultats.tsv"
        fait = appeler('pm_ecrire_resultat "$1" d f 1 "$2" impossible ailleurs 0 "" "" ""', f, SOMMET)
        self.assertNotEqual(fait.returncode, 0)
        self.assertFalse(f.exists())

    def test_l_etape_reste_vide_hors_impossible(self):
        for verdict in ("vert", "rouge non reproduit", "rouge confirmé", "inchangé"):
            with self.subTest(verdict=verdict):
                f = self.dossier / "r.tsv"
                if f.exists():
                    f.unlink()
                self.sortie('pm_ecrire_resultat "$1" d f 1 "$2" "$3" npm 5 "" "" ""', f, SOMMET, verdict)
                (ligne,) = lire_resultats(f)
                self.assertEqual(ligne[5], "")

    def test_phrase_de_l_etape_lanceur_dit_le_code(self):
        self.assertEqual(sans_horodatage(self.sortie('pm_phrase_impossible lanceur 3')), "portables_mac : passe impossible : lanceur (code 3)")
        for etape in ("archive", "dépôt", "npm", "attente", "train"):
            self.assertEqual(sans_horodatage(self.sortie('pm_phrase_impossible "$1"', etape)), f"portables_mac : passe impossible : {etape}")


class Lentes(AvecDossier):
    def test_plus_de_900_secondes_au_premier_lancement_est_nomme(self):
        f = self.durees([ligne_durees("A", "lente", "python", "901.0", "ok"), ligne_durees("A", "limite", "python", "900.0", "ok"),
                         ligne_durees("A", "vive", "shell", "12.3", "ok")])
        self.assertEqual(self.sortie('pm_lentes "$1" A', f), "lente")
        self.assertEqual(self.sortie('pm_rouges "$1" A', f), "")   # une suite lente qui passe n'est pas un rouge

    def test_une_ligne_lente_du_relancement_est_ignoree(self):
        f = self.durees([ligne_durees("A", "alpha", "python", "2.0", "échec"), ligne_durees("B", "alpha", "python", "1500.0", "ok")])
        self.assertEqual(self.sortie('pm_lentes "$1" A', f), "")

    def test_la_ligne_de_preparation_n_est_jamais_nommee_lente(self):
        f = self.durees([ligne_durees("A", "preparation", "uv", "1200.0", "ok"), ligne_durees("A", "alpha", "python", "950.0", "ok")])
        self.assertEqual(self.sortie('pm_lentes "$1" A', f), "alpha")

    def test_deux_genres_lents_un_seul_nom_et_ordre_du_fichier(self):
        f = self.durees([ligne_durees("A", "zeta", "python", "1000.0", "ok"), ligne_durees("A", "zeta", "shell", "1200.0", "ok"),
                         ligne_durees("A", "alpha", "python", "950.5", "ok")])
        self.assertEqual(self.sortie('pm_lentes "$1" A', f), "zeta,alpha")


class LigneDeResultat(AvecDossier):
    def ecrire(self, fichier, verdict="rouge confirmé", etape="", suites="12", confirmees="a,b", non_repro="c", lentes="d,e", sommet=SOMMET):
        self.sortie('pm_ecrire_resultat "$1" 2026-01-02T04:30:01 2026-01-02T04:52:10 1329 "$2" "$3" "$4" "$5" "$6" "$7" "$8"',
                    fichier, sommet, verdict, etape, suites, confirmees, non_repro, lentes)

    def test_dix_colonnes_et_en_tete_ecrit_une_fois(self):
        f = self.dossier / "resultats.tsv"
        self.ecrire(f)
        self.ecrire(f, verdict="vert", confirmees="", non_repro="", lentes="", suites="5")
        lignes = f.read_text(encoding="utf-8").split("\n")
        self.assertEqual(lignes[0], ENTETE_RESULTATS)
        self.assertEqual(lignes.count(ENTETE_RESULTATS), 1)
        donnees = [ligne.split("\t") for ligne in lignes[1:] if ligne]
        self.assertEqual([len(ligne) for ligne in donnees], [10, 10])
        self.assertEqual(donnees[0], ["2026-01-02T04:30:01", "2026-01-02T04:52:10", "1329", SOMMET, "rouge confirmé", "", "12", "a,b", "c", "d,e"])

    def test_fichier_en_mode_600_meme_avec_un_masque_ouvert(self):
        f = self.dossier / "resultats.tsv"
        ancien = os.umask(0o022)
        try:
            self.ecrire(f)
        finally:
            os.umask(ancien)
        self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600)

    def test_ni_chemin_ni_sortie_dans_la_ligne(self):
        f = self.dossier / "resultats.tsv"
        self.ecrire(f)
        texte = f.read_text(encoding="utf-8")
        self.assertNotIn("/", texte)
        self.assertNotIn(self.tmp.name, texte)

    def test_inchange_et_impossible_comptent_zero_suite(self):
        for verdict, etape in (("inchangé", ""), ("impossible", "train")):
            with self.subTest(verdict=verdict):
                f = self.dossier / f"{verdict}.tsv"
                self.ecrire(f, verdict=verdict, etape=etape)
                (ligne,) = lire_resultats(f)
                self.assertEqual((ligne[6], ligne[7], ligne[8], ligne[9]), ("0", "", "", ""))

    def test_ligne_non_ecrivable_rend_un_code_d_echec(self):
        fait = appeler('pm_ecrire_resultat "$1" d f 1 "$2" vert "" 1 "" "" ""', self.dossier, SOMMET)   # un dossier à la place du fichier
        self.assertNotEqual(fait.returncode, 0)


class RegleDeSaut(AvecDossier):
    def saute(self, lignes, sommet=SOMMET):
        f = ecrire_resultats(self.dossier / "resultats.tsv", lignes)
        return appeler('pm_a_sauter "$1" "$2"', f, sommet).returncode == 0

    def test_main_egal_au_sommet_de_la_derniere_ligne_verte_saute(self):
        self.assertTrue(self.saute([ligne_resultat(AUTRE, "vert"), ligne_resultat(SOMMET, "vert")]))

    def test_main_different_ne_saute_pas(self):
        self.assertFalse(self.saute([ligne_resultat(SOMMET, "vert"), ligne_resultat(AUTRE, "vert")]))

    def test_seul_vert_compte_comme_vert(self):
        for verdict, etape in (("rouge confirmé", ""), ("rouge non reproduit", ""), ("impossible", "npm"), ("inchangé", "")):
            with self.subTest(verdict=verdict):
                self.assertFalse(self.saute([ligne_resultat(SOMMET, verdict, etape)]))

    def test_une_ligne_posterieure_ne_rend_pas_vert_un_autre_sommet(self):
        # dernière ligne verte : AUTRE ; les lignes suivantes (rouge, inchangé, impossible) sur SOMMET ne comptent pas comme vertes
        lignes = [ligne_resultat(AUTRE, "vert"), ligne_resultat(SOMMET, "rouge confirmé"), ligne_resultat(SOMMET, "inchangé"),
                  ligne_resultat(SOMMET, "impossible", "train")]
        self.assertFalse(self.saute(lignes))
        self.assertTrue(self.saute(lignes, AUTRE))   # la dernière ligne verte reste celle qui décide, les lignes qui suivent n'y changent rien

    def test_aucune_ligne_ne_saute_pas(self):
        self.assertFalse(self.saute([]))
        self.assertEqual(appeler('pm_a_sauter "$1" "$2"', self.dossier / "absent.tsv", SOMMET).returncode, 1)


class Phrases(AvecDossier):
    TEXTES = {
        "session": ("session Claude Code, lancement refusé",),
        "autre-passe": ("une autre passe est en cours",),
        "verrou-perime": ("verrou de la passe périmé, retiré",),
        "dossiers": ("dossiers du lab inutilisables ou ligne de résultat non inscriptible",),
        "usage": ("usage : bash tools/portables_mac.sh [--release-replay]",),
        "test-launchd": ("variable de test posée sous launchd, lancement refusé",),
        "inchange": ("main inchangé depuis la dernière passe verte : rien à faire",),
        "attente-train": ("attente : train en cours",),
        "attente-matin": ("attente : veille ou sauvegarde du matin en cours",),
        "train-pendant": ("train pendant la passe : lanceur arrêté, reprise après le train",),
    }

    def test_chaque_phrase_est_celle_du_design(self):
        for cle, (texte,) in self.TEXTES.items():
            with self.subTest(phrase=cle):
                self.assertEqual(sans_horodatage(self.sortie('pm_phrase "$1"', cle)), f"portables_mac : {texte}")

    def test_phrase_de_fin_de_passe(self):
        self.assertEqual(sans_horodatage(self.sortie('pm_phrase_passe "rouge confirmé" 40 2 1 3 25')),
                         "portables_mac : passe rouge confirmé : 40 suite(s), 2 rouge(s) confirmée(s), 1 rouge(s) non reproduite(s), "
                         "3 lente(s) sur le Mac, 25 min")


if __name__ == "__main__":
    unittest.main()
