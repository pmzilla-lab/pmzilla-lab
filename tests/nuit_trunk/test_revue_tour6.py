"""
Change test-strategy-night-pass, revue du tour 6 (niveau U), arbitrages d'Ulysse du 10/12 : F1 (suite instable puis manquee), F2 (plus d'un lancement precedent), Q1 (D5 : defauts manques par Argus).
Interfaces imposees a tools/nuit_trunk.py :
  Q1  (D5, decision du 10/12) mesure.tsv a dix colonnes : date, fautif ou vide, manquees, rouges malgre la selection, non attribue, instables, restes un jour, commits pousses,
      manques par Argus, poussees de code revues vertes par Argus.
      Le compte vient de <donnees>/revue-poussee/<arbre>.json (merge-judge D7, {"format": 1, "arbre": <arbre>, "verdict": "vert"|"rouge"|"absent"|"sans-objet", ...}), arbre = celui du "main apres" de la poussee.
      colonne 9 : 1 par nuit rouge dont le fautif est nomme et dont la poussee a une revue "vert" ; jamais pour "sans-objet", "rouge", "absent", un enregistrement absent ou illisible.
      colonne 10 : les poussees de la fenetre du jour (comme la colonne 8) dont la revue est "vert" ; une poussee sans code ("sans-objet") n'y entre pas ; comptee une fois par nuit, meme avec deux lancements.
      taux_argus(lignes, fenetre) -> (valeur, None) | (None, raison) ; lignes : dictionnaires {"date", "manquees", "poussees", "manquees_argus", "revues_vertes"} (les cles de taux plus deux) ;
      meme fenetre que taux (lignes les plus recentes dont les commits pousses atteignent la fenetre) ; valeur = somme des manquees_argus / somme des revues_vertes ;
      fenetre non atteinte, ou aucune poussee revue verte : (None, raison), jamais une division par zero.
      Le lecteur de mesure.tsv (et donc taux en ligne de commande) lit les lignes a dix colonnes.

    python3 -m unittest test_revue_tour6   (dans tests/nuit_trunk)
"""
import json
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_nuit import Banc  # noqa: E402
import nuit_trunk  # noqa: E402

JOUR = "2026-12-06"
DEPUIS_EPOQUE = 1796551200        # 2026-12-06T10:00:00Z
DETECTION_EPOQUE = 1796553000     # 2026-12-06T10:30:00Z










def ligne_argus(date, manquees, poussees, manquees_argus, revues):
    return {"date": date, "manquees": manquees, "poussees": poussees, "manquees_argus": manquees_argus, "revues_vertes": revues}




class LectureDixColonnes(unittest.TestCase):
    def setUp(self):
        self.b = Banc(self)

    def test_une_colonne_d_argus_qui_n_est_pas_un_entier_rend_la_source_illisible(self):
        self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", "2026-12-10\t\t1\t0\t0\t0\t1\t5\tx\t3\n")
        r = self.b.nuit("ligne-matin", "--donnees", self.b.donnees, "--jour", "2026-12-10")
        self.assertEqual(r.code, 4, r.texte)

    def test_une_ligne_a_huit_colonnes_rend_mesure_tsv_illisible(self):
        # lecteur strict a dix colonnes, sans migration (arbitrage d'Ulysse du 10/12) : aucune ligne reelle n'existe, une ligne a huit colonnes est une source illisible
        contenus = {"toutes_a_huit": "2026-12-09\t\t1\t0\t0\t0\t1\t5\n2026-12-10\t\t1\t0\t0\t0\t1\t5\n",
                    "une_seule_a_huit": "2026-12-09\t\t1\t0\t0\t0\t1\t5\t0\t3\n2026-12-10\t\t1\t0\t0\t0\t1\t5\n"}
        for nom, contenu in contenus.items():
            self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", contenu)
            for commande in (("ligne-matin", "--donnees", self.b.donnees, "--jour", "2026-12-10"),):
                with self.subTest(contenu=nom, commande=commande[0]):
                    r = self.b.nuit(*commande)
                    self.assertEqual(r.code, 4, r.texte)
                    self.assertIn("source illisible (mesure)", r.erreur)
                    self.assertNotIn("Traceback", r.erreur)

    def test_un_fichier_entierement_a_huit_colonnes_est_illisible_pour_la_fonction(self):
        chemin = self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", "2026-12-10\t\t1\t0\t0\t0\t1\t5\n")
        with self.assertRaises(nuit_trunk.Illisible):
            nuit_trunk.lire_mesures(chemin)

    def test_neuf_colonnes_sont_aussi_illisibles(self):
        chemin = self.b.ecrire(self.b.donnees / "nuit" / "mesure.tsv", "2026-12-10\t\t1\t0\t0\t0\t1\t5\t0\n")
        with self.assertRaises(nuit_trunk.Illisible):
            nuit_trunk.lire_mesures(chemin)

if __name__ == "__main__":
    unittest.main()
