"""
Oracle de la longueur de tools/spec_drift.py (tâche 1.4, design D6, niveau C).

    python3 -I -m unittest discover -s tests/spec_drift -t . -q

La fixture, dans tests/spec_drift/oracle/, est figée : les fichiers de spec de main au commit a0488428 qui portent une exigence
longue, et la liste des 18 exigences que « openspec validate --strict --json » signale sur eux (exigences_signalees.txt). Le test
compare la mesure de l'outil à cette mesure externe ; il n'appelle aucune commande OpenSpec.
"""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import spec_drift  # noqa: E402

ORACLE = Path(__file__).resolve().parent / "oracle"
SEUIL = 500


def liste_enregistree():
    """{(capacité, nom): longueur} de la liste enregistrée ; les lignes de commentaire sont sautées."""
    resultat = {}
    for ligne in (ORACLE / "exigences_signalees.txt").read_text(encoding="utf-8").split("\n"):
        if not ligne or ligne.startswith("#"):
            continue
        capacite, nom, longueur = ligne.split("\t")
        resultat[(capacite, nom)] = int(longueur)
    return resultat


def mesure_de_l_outil():
    """{(capacité, nom): longueur} de chaque exigence des fichiers figés, par la fonction de mesure de l'outil."""
    resultat = {}
    for fichier in sorted(ORACLE.glob("*/spec.md")):
        for nom, bloc in spec_drift.lire_blocs(fichier.read_text(encoding="utf-8")):
            resultat[(fichier.parent.name, nom)] = spec_drift.longueur(bloc)
    return resultat


class TestOracleDeLaLongueur(unittest.TestCase):
    def test_la_fixture_est_complete(self):
        self.assertEqual(len(liste_enregistree()), 18)
        self.assertEqual(len(list(ORACLE.glob("*/spec.md"))), 8)

    def test_la_mesure_signale_exactement_les_18_exigences_enregistrees(self):
        signalees = {cle for cle, n in mesure_de_l_outil().items() if n > SEUIL}
        attendues = set(liste_enregistree())
        self.assertEqual(sorted(signalees - attendues), [], "signalées en trop")
        self.assertEqual(sorted(attendues - signalees), [], "enregistrées mais non signalées")

    def test_la_mesure_retrouve_la_longueur_de_chaque_exigence_enregistree(self):
        mesures = mesure_de_l_outil()
        ecarts = {cle: (n, mesures.get(cle)) for cle, n in liste_enregistree().items() if mesures.get(cle) != n}
        self.assertEqual(ecarts, {}, "(enregistrée, mesurée)")

    def test_check_et_l_oracle_partagent_la_meme_fonction(self):
        self.assertTrue(callable(spec_drift.longueur))
        source = Path(spec_drift.__file__).read_text(encoding="utf-8")
        self.assertEqual(source.count("def longueur("), 1)


if __name__ == "__main__":
    unittest.main()
