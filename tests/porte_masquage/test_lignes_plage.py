"""
masking-gate-simple-flow, tache 1.5 (spec tooling-masking-gate, exigences « The gate prints the change whose prediction it read » et « A refused prediction names the path read and the rule » ; design D4) :
les lignes de verifier, en francais et en anglais, et la sortie JSON ; codes de raison et codes de sortie inchanges.

    bash tests/run_all.sh porte_masquage

Ecrit depuis la specification seule, avant le code. Depot jetable (aide_porte.py), la mesure est celle du faux tools/ci_local.sh de l'arbre, jamais de base reelle.
"""
import json
import subprocess
import sys
import unittest

from aide_plage import ABSENTE, FICHIER, LIBRE, PRED0, AvecPlage, ar, ch
from aide_porte import RACINE, lignes_de_mesure

OUTIL = RACINE / "tools" / "porte_masquage.py"
CHEMIN_NEW = "openspec/changes/masking-example/prediction-masquage.json"
CHEMIN_OLD = "openspec/changes/archive/2026-11-30-masking-old/prediction-masquage.json"
LIGNE_CHEMIN_FR = ("porte_masquage : prédiction lue à origin/main seulement : {chemin} ; créée par la branche, elle n'est jamais lue "
                   "(sans elle, l'invariant par défaut s'applique ; une baisse du masquage reste le geste de l'auteur)")
LIGNE_CHEMIN_EN = ("masking_gate: prediction read at origin/main only: {chemin}; created by the branch, it is never read "
                   "(without it the default invariant applies; a lowering of the masking stays the author's gesture)")


class Lignes(AvecPlage):
    def setUp(self):
        super().setUp()
        import os
        self.env = dict(self.depot.env, PMZILLA_LAB_WORKSPACE=str(self.depot.contenu))

    def lancer(self, *args):
        fait = subprocess.run([sys.executable, "-I", str(OUTIL), *args], cwd=self.depot.contenu, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertNotIn("No such file or directory", fait.stderr)
        return fait.returncode, fait.stdout, fait.stderr

    def libre(self, fichiers, nom=LIBRE):
        """Une branche nommee librement, avec la revue du sommet dans le dossier par defaut."""
        sommet = self.depot.branche(nom, dict({"tools/fixe-mesure.txt": lignes_de_mesure(masquees=27)}, **fichiers))
        self.depot.revue(sommet, dossier=self.depot.lab / "brouillons")
        return sommet


class ChangeLu(Lignes):
    def test_change_lu_de_la_plage_et_aucune_prediction(self):
        """Scenario « Change read from the range »."""
        self.libre({ch("masking-example"): "spec\n"})
        for langue, lignes in (("fr", ["porte_masquage : change lu : masking-example", "porte_masquage : prédiction appliquée : aucune (invariant par défaut)"]),
                               ("en", ["masking_gate: change read: masking-example", "masking_gate: prediction applied: none (default invariant)"])):
            with self.subTest(langue):
                code, sortie, erreur = self.lancer("--language", langue, "verifier", LIBRE)
                self.assertEqual(code, 0, sortie + erreur)
                for ligne in lignes:
                    self.assertIn(ligne, sortie.splitlines())

    def test_aucun_change_lu(self):
        """Scenario « No change read » : lignes aucun / none, changes vide et prediction_appliquee nulle dans le JSON."""
        self.libre({"tools/x.txt": "x\n"})
        for langue, ligne in (("fr", "porte_masquage : change lu : aucun"), ("en", "masking_gate: change read: none")):
            with self.subTest(langue):
                self.assertIn(ligne, self.lancer("--language", langue, "verifier", LIBRE)[1].splitlines())
        r = json.loads(self.lancer("verifier", LIBRE, "--json")[1])
        self.assertEqual((r.get("changes"), r.get("prediction_appliquee", "absent")), ([], None))

    def test_prediction_appliquee_nommee(self):
        """Ligne de la prediction appliquee (change propre archive, prediction a origin/main) et JSON."""
        self.poser({ch("masking-example"): "spec\n", ch("masking-example", FICHIER): PRED0})
        self.libre({ch("masking-example"): None, ch("masking-example", FICHIER): None,
                    ar("masking-example", "2026-12-20"): "spec\n", ar("masking-example", "2026-12-20", FICHIER): PRED0})
        for langue, ligne in (("fr", "porte_masquage : prédiction appliquée : masking-example"), ("en", "masking_gate: prediction applied: masking-example")):
            with self.subTest(langue):
                code, sortie, erreur = self.lancer("--language", langue, "verifier", LIBRE)
                self.assertEqual(code, 0, sortie + erreur)
                self.assertIn(ligne, sortie.splitlines())
        r = json.loads(self.lancer("verifier", LIBRE, "--json")[1])
        self.assertEqual((r.get("changes"), r.get("prediction_appliquee")), (["masking-example"], "masking-example"))

    def test_deux_changes_propres_sortie_4(self):
        """Scenario « Two own changes » : la ligne des deux noms triés puis la ligne du calcul impossible, code 4."""
        self.poser({ch("masking-b"): "spec\n", ch("masking-b", FICHIER): PRED0})
        self.libre({ch("masking-a"): "spec\n", ch("masking-b"): None, ch("masking-b", FICHIER): None,
                    ar("masking-b", "2026-12-20"): "spec\n", ar("masking-b", "2026-12-20", FICHIER): PRED0})
        cas = (("fr", ["porte_masquage : plusieurs changes propres dans la plage : masking-a, masking-b ; aucune prédiction n'est choisie", "porte_masquage : recalcul impossible (prediction)"]),
               ("en", ["masking_gate: several own changes in the range: masking-a, masking-b; no prediction is chosen", "masking_gate: recalculation impossible (prediction)"]))
        for langue, lignes in cas:
            with self.subTest(langue):
                code, sortie, erreur = self.lancer("--language", langue, "verifier", LIBRE)
                self.assertEqual(code, 4, sortie + erreur)
                for ligne in lignes:
                    self.assertIn(ligne, sortie.splitlines())


class LigneDuChemin(Lignes):
    def test_prediction_creee_par_la_branche_ligne_du_chemin_apres_le_refus(self):
        """Scenario « Prediction created by the branch » : code 1, la ligne de refus puis la ligne du chemin lu a origin/main (premier chemin), fr et en."""
        self.libre({ch("masking-example"): "spec\n", ch("masking-example", FICHIER): PRED0})
        cas = (("fr", "porte_masquage : refusée : " + LIBRE + " : masquage : prédiction de mesure absente du change", LIGNE_CHEMIN_FR),
               ("en", "masking_gate: refused: " + LIBRE + ": masking: no measure prediction in the change", LIGNE_CHEMIN_EN))
        for langue, refus, modele in cas:
            with self.subTest(langue):
                code, sortie, erreur = self.lancer("--language", langue, "verifier", LIBRE)
                lignes = sortie.splitlines()
                self.assertEqual(code, 1, sortie + erreur)
                chemin = modele.format(chemin=CHEMIN_NEW)
                self.assertIn(refus, lignes)
                self.assertIn(chemin, lignes)
                self.assertLess(lignes.index(refus), lignes.index(chemin))

    def test_change_archive_sur_main_ligne_du_chemin_d_archive(self):
        """Scenario « Path line for an archived change » : le chemin nomme la prediction sous l'archive de origin/main."""
        self.poser({ar("masking-old", "2026-11-30"): "spec\n", ar("masking-old", "2026-11-30", FICHIER): PRED0})
        self.libre({ch("masking-old", FICHIER): PRED0})
        for langue, modele in (("fr", LIGNE_CHEMIN_FR), ("en", LIGNE_CHEMIN_EN)):
            with self.subTest(langue):
                code, sortie, erreur = self.lancer("--language", langue, "verifier", LIBRE)
                self.assertEqual(code, 1, sortie + erreur)
                self.assertIn(modele.format(chemin=CHEMIN_OLD), sortie.splitlines())

    def test_codes_inchanges_dans_le_json(self):
        """Scenario « Codes unchanged » : etat refuse, raisons du seul code absente, changes nommant le change."""
        self.libre({ch("masking-example"): "spec\n", ch("masking-example", FICHIER): PRED0})
        code, sortie, erreur = self.lancer("verifier", LIBRE, "--json")
        r = json.loads(sortie)
        self.assertEqual((code, r["etat"], r["raisons"], r.get("changes")), (1, "refuse", [ABSENTE], ["masking-example"]))


if __name__ == "__main__":
    unittest.main()
