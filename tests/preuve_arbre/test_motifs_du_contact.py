"""
Précisions du code de tools/preuve_arbre.py au-delà des scénarios de la spec (tests de la développeuse, change train-proof-time-tooling-family, design D3) : les motifs de la liste de l'outillage protégé (celle du runner est retirée avec l'ancien : test-strategy-old-removal)
se lisent comme tools/finish_checks.py les lit (un joker `*` traverse les dossiers, un motif qui finit par `/` est un préfixe, un commentaire de fin de ligne est ignoré) ; une suite que le sélecteur ne nomme par aucun
chemin de la plage (une suite déclarée par la liste des lecteurs d'openspec/) n'est jamais reportée ; la raison du sélecteur dans sa forme réelle (`« nom » nommé par ses tests`) nomme le chemin retenu. Vrais enfants : Git
sur un dépôt jetable et le vrai module des lectures ; faux sélecteur (dossier d'outils jetable).

    bash tests/run_all.sh preuve_arbre
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_famille_courte import AvecFamille, sortie_raisons  # noqa: E402

import preuve_arbre  # noqa: E402

MOTIF_REEL = "tools/produit.py (« produit » nommé par ses tests)"


class Motifs(AvecFamille):
    def poser_les_listes(self, protegee):
        self.git("checkout", "-q", "main")
        self.ecrire("tools/finish_protected.txt", protegee)
        self.valider("listes")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "br")

    def court(self, sommet, raisons):
        return preuve_arbre.ensemble_court(self.depot, self.base, sommet, outils=self.outils_doubles(plage=(sortie_raisons(raisons), 0)))

    def test_un_joker_de_la_liste_protegee_traverse_les_dossiers_et_un_commentaire_de_fin_de_ligne_est_ignore(self):
        self.poser_les_listes("# outillage\ntools/sous/*.py  #[juge] un joker\n")
        sommet = self.branche({"tools/sous/profond/produit.py": "z\n"})
        court, raison = self.court(sommet, {"famille_a": "tools/sous/profond/produit.py (nommé)"})
        self.assertIsNone(raison)
        self.assertIn("famille_a", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_un_chemin_hors_des_motifs_laisse_la_suite_reportee(self):
        self.poser_les_listes("# outillage\ntools/sous/*.py  #[juge]\n")
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": MOTIF_REEL})
        self.assertNotIn("famille_a", court.conteneur)
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})

    def test_une_suite_que_le_selecteur_ne_nomme_par_aucun_chemin_de_la_plage_reste(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": "déclarée par la liste des lecteurs d'openspec/"})
        self.assertIn("famille_a", court.conteneur)
        self.assertEqual(court.reportees, {})

    def test_la_raison_du_selecteur_dans_sa_forme_reelle_nomme_le_chemin_retenu(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"famille_a": MOTIF_REEL})
        self.assertEqual(court.reportees, {"famille_a": "tools/produit.py"})

    def test_une_suite_hors_de_la_liste_de_famille_n_est_jamais_reportee(self):
        sommet = self.branche({"tools/produit.py": "z\n"})
        court, _ = self.court(sommet, {"zeta": MOTIF_REEL})
        self.assertIn("zeta", court.conteneur)
        self.assertEqual(court.reportees, {})


if __name__ == "__main__":
    unittest.main()
