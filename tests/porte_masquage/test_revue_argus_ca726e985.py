"""
masking-gate-simple-flow : les quatre bloquants F1 a F4 de la revue d'Argus du sommet ca726e985 (brouillons/revues/porte-masquage/argus-code-ca726e985.md). Tests ajoutes, aucun test existant touche.

    bash tests/run_all.sh porte_masquage

F1 : une copie de memes octets hors de archive/ n'est pas un deplacement (D3). F2 : prediction invalide a origin/main sur un change seulement touche : masquage-prediction-absente (H-10 refusee).
F3 : un nom de change non ASCII garde les refus modifiee et absente. F4 : la ligne du chemin sort une fois par change (D4).
"""
import unittest

from aide_plage import ABSENTE, FICHIER, MODIFIEE, PRED0, PRED1, ar, ch
from test_lignes_plage import Lignes
from test_prediction_plage import DEUX, EX, AvecExemple

ILLISIBLE = "{ pas du json\n"


class F1CopieHorsArchive(AvecExemple):
    def test_copie_de_memes_octets_hors_de_l_archive_n_est_pas_un_deplacement(self):
        """F1, D3 : seule une copie d'archive aux memes octets excuse le retrait du premier chemin ; ancien/ n'est pas l'archive : modifiee et absente."""
        fichiers = {ch(EX, FICHIER): None, ch(EX, "ancien/" + FICHIER): PRED0}
        self.assertEqual(self.raisons(self.branche(fichiers)), DEUX)


class F2ChangeSeulementTouche(AvecExemple):
    def test_prediction_invalide_a_main_d_un_change_touche_est_absente(self):
        """F2, H-10 refusee : le change n'est que touche (tasks.md), sa prediction est illisible a origin/main : masquage-prediction-absente seule, invariant par defaut."""
        self.poser({ch(EX, FICHIER): ILLISIBLE})
        sommet = self.branche({ch(EX, "tasks.md"): "- [ ] 1\n"})
        self.assertEqual(self.raisons(sommet), [ABSENTE])
        r = self.lire_avec_mesure(sommet)
        self.assertEqual((r.get("prediction_appliquee", "absent"), r["comparaison"]["mode"]), (None, "invariant"))


class F3NomNonAscii(AvecExemple):
    NOM = "masking-\xe9"

    def test_nom_non_ascii_garde_modifiee(self):
        """F3 : prediction de main modifiee par la branche pour un change au nom non ASCII : masquage-prediction-modifiee."""
        self.poser({ch(self.NOM): "spec\n", ch(self.NOM, FICHIER): PRED0})
        sommet = self.branche({ch(self.NOM, FICHIER): PRED1, ch("masking-ref"): "spec\n"})
        self.assertEqual(self.raisons(sommet), [MODIFIEE])

    def test_nom_non_ascii_garde_absente(self):
        """F3 : prediction creee par la branche pour un change au nom non ASCII : masquage-prediction-absente."""
        sommet = self.branche({ch(self.NOM): "spec\n", ch(self.NOM, FICHIER): PRED0})
        self.assertEqual(self.raisons(sommet), [ABSENTE])


class F4UneLigneParChange(Lignes):
    def test_ligne_du_chemin_une_seule_fois(self):
        """F4, D4 : prediction invalide a main et copie d'archive creee pour le meme change : la ligne du chemin sort une fois."""
        self.poser({ch(EX): "spec\n", ch(EX, FICHIER): ILLISIBLE})
        self.libre({ch(EX): None, ar(EX, "2026-12-20"): "spec\n", ar(EX, "2026-12-20", FICHIER): ILLISIBLE})
        code, sortie, erreur = self.lancer("--language", "fr", "verifier", "feat/correctif-nuit")
        self.assertEqual(code, 1, sortie + erreur)
        lignes = [l for l in sortie.splitlines() if "prédiction lue à origin/main seulement" in l]
        self.assertEqual(len(lignes), 1, sortie)


if __name__ == "__main__":
    unittest.main()
