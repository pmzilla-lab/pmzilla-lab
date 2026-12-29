"""
masking-gate-simple-flow, tache 1.3 (spec tooling-masking-gate, exigence « The prediction is read at origin/main and must not change at the tip » ; design D3 ; H-2, H-3, H-5) : la prediction de chaque change
de la plage, lue a origin/main et au sommet, chemin d'archive compris. Chaque test affirme la liste exacte des raisons (triee : chaque code une fois, sans supposer l'ordre).

    bash tests/run_all.sh porte_masquage

Ecrit depuis la specification seule, avant le code. Depot jetable, jamais de base reelle ; la mesure n'est pas lancee (mesure=False) sauf pour lire le mode applique.
"""
import unittest

from aide_plage import ABSENTE, AvecPlage, FICHIER, MODIFIEE, PRED0, PRED1, ar, ch

EX = "masking-example"
OLD = "masking-old"
DEUX = sorted([MODIFIEE, ABSENTE])


class AvecExemple(AvecPlage):
    """main : le change masking-example avec sa prediction au premier chemin."""

    def setUp(self):
        super().setUp()
        self.poser({ch(EX): "spec\n", ch(EX, FICHIER): PRED0})

    def archive(self, date="2026-12-20", prediction=PRED0, premier=None):
        """Les fichiers d'une branche qui archive masking-example ; premier : le contenu laisse au premier chemin (None : retire)."""
        fichiers = {ch(EX): None, ar(EX, date): "spec\n"}
        fichiers[ch(EX, FICHIER)] = premier
        if prediction is not None:
            fichiers[ar(EX, date, FICHIER)] = prediction
        return fichiers


class DeplaceEtModifie(AvecExemple):
    def test_prediction_deplacee_par_l_archive_sans_refus(self):
        """Scenario « Prediction moved by the archive »."""
        self.assertEqual(self.raisons(self.branche(self.archive())), [])

    def test_modifiee_pendant_l_archive(self):
        """Scenario « Prediction changed while archived »."""
        self.assertEqual(self.raisons(self.branche(self.archive(prediction=PRED1))), DEUX)

    def test_deux_copies_au_sommet(self):
        """Scenario « Two copies at the tip » : copie d'archive aux memes octets et premier chemin modifie."""
        fichiers = self.archive(premier=PRED1)
        self.assertEqual(self.raisons(self.branche(fichiers)), DEUX)

    def test_copie_d_archive_modifiee_a_cote_du_premier_chemin_garde(self):
        """Scenario « Archive copy changed beside the first path »."""
        self.assertEqual(self.raisons(self.branche(self.archive(prediction=PRED1, premier=PRED0))), DEUX)

    def test_copie_d_archive_memes_octets_a_cote_du_premier_chemin_garde(self):
        """Scenario « Same-bytes archive copy beside the first path » (H-2) : masquage-prediction-absente seule."""
        self.assertEqual(self.raisons(self.branche(self.archive(prediction=PRED0, premier=PRED0))), [ABSENTE])

    def test_deux_copies_d_archive_qui_different(self):
        """Scenario « Two archive copies that differ »."""
        fichiers = self.archive(date="2026-12-20", prediction=PRED0)
        fichiers[ar(EX, "2026-12-21", FICHIER)] = PRED1
        self.assertEqual(self.raisons(self.branche(fichiers)), DEUX)

    def test_dossier_retire_sans_copie(self):
        """Scenario « Prediction folder removed » : masquage-prediction-modifiee seule."""
        self.assertEqual(self.raisons(self.branche({ch(EX): None, ch(EX, FICHIER): None})), [MODIFIEE])

    def test_renomme_vers_un_autre_change(self):
        """Scenario « Prediction renamed to another change » : modifiee pour l'ancien nom, absente pour le nouveau, chaque code une fois."""
        self.assertEqual(self.raisons(self.branche({ch(EX): None, ch(EX, FICHIER): None, ch("masking-renamed"): "spec\n", ch("masking-renamed", FICHIER): PRED0})), DEUX)

    def test_prediction_d_un_change_touche_modifiee(self):
        """Scenario « Prediction of a touched change changed » : la branche ne touche que masking-example (pas son change propre : un autre est ajoute), une bande change."""
        sommet = self.branche({ch(EX, FICHIER): PRED1, ch("masking-ref"): "spec\n"})
        self.assertEqual(self.raisons(sommet), [MODIFIEE])


class AbsenteOuInchangee(AvecPlage):
    """Les cas N7 gardes, avec une branche nommee librement."""

    def test_absente_aux_deux_bouts(self):
        """Scenario « Prediction absent at both »."""
        self.assertEqual(self.raisons(self.branche({ch("masking-new"): "spec\n"})), [])

    def test_au_sommet_seulement(self):
        """Scenario « Prediction at the tip only »."""
        self.assertEqual(self.raisons(self.branche({ch("masking-new"): "spec\n", ch("masking-new", FICHIER): PRED0})), [ABSENTE])

    def test_modifiee_par_la_branche(self):
        """Scenario « Prediction changed by the branch » (premier chemin, change seulement touche)."""
        self.poser({ch("masking-other"): "spec\n", ch("masking-other", FICHIER): PRED0})
        self.assertEqual(self.raisons(self.branche({ch("masking-other", FICHIER): PRED1})), [MODIFIEE])


class ChangeArchiveSurMain(AvecPlage):
    """F6, H-5 : un change deja archive sur main ne peut recevoir ni creation ni modification de sa prediction ; il n'est pas un change propre ; l'invariant s'applique."""

    def setUp(self):
        super().setUp()
        self.poser({ar(OLD, "2026-11-30"): "spec\n", ar(OLD, "2026-11-30", FICHIER): PRED0})

    def verifier(self, fichiers):
        sommet = self.branche(fichiers)
        self.assertEqual(self.raisons(sommet), DEUX)
        r = self.lire_avec_mesure(sommet)
        self.assertEqual((r.get("prediction_appliquee", "absent"), r["comparaison"]["mode"]), (None, "invariant"))

    def test_nouvelle_prediction_au_premier_chemin(self):
        """Scenario « Archived change reopened with a new prediction »."""
        self.verifier({ch(OLD, FICHIER): PRED0})

    def test_seconde_copie_d_archive_memes_octets(self):
        """Scenario « Second archive copy of an archived change, same bytes »."""
        self.verifier({ar(OLD, "2026-12-20", FICHIER): PRED0})

    def test_seconde_copie_d_archive_octets_differents(self):
        """Scenario « Second archive copy of an archived change, different bytes »."""
        self.verifier({ar(OLD, "2026-12-20", FICHIER): PRED1})

    def test_une_archive_ulterieure_du_change_applique_l_invariant(self):
        """F6 : main tient le change rouvert (premier chemin sans prediction) et son archive ancienne ; la branche l'archive de nouveau : pas de prediction au premier chemin a origin/main, donc l'invariant, aucun refus."""
        self.poser({ch(OLD): "spec rouverte\n"})
        r = self.lire_avec_mesure(self.branche({ch(OLD): None, ar(OLD, "2026-12-20"): "spec rouverte\n"}))
        self.assertEqual((r["raisons"], r.get("prediction_appliquee", "absent"), r["comparaison"]["mode"]), ([], None, "invariant"))


if __name__ == "__main__":
    unittest.main()
