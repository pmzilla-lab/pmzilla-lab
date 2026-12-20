"""
Déclaration des suites découpées, tests/run_all/suites_decoupees.txt : lecture (règles et phrases) et annonce périmée.

    python3 -m unittest discover -s tests/run_all -v

La lecture est testée sur des dossiers jetables ; l'annonce périmée est aussi lue sur le vrai dépôt (niveau G : elle lit les vrais dossiers de tests).
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # l'aide commune est dans ce dossier
from aide_decoupage import annonce_perimee, lire_declaration  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
PERIMEE = "suites_decoupees.txt : annonce périmée : toutes les suites annoncées existent ; supprimer le fichier"


class RacineJetable(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.racine = Path(self._tmp.name)
        (self.racine / "tests" / "run_all").mkdir(parents=True)

    def suite(self, nom: str):
        dossier = self.racine / "tests" / nom
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "test_x.py").write_text("", encoding="utf-8")

    def declaration(self, texte: str):
        (self.racine / "tests" / "run_all" / "suites_decoupees.txt").write_text(texte, encoding="utf-8")


class LectureDeLaDeclaration(RacineJetable):
    def test_une_declaration_bien_formee_n_a_aucun_defaut(self):
        self.suite("vieille")
        texte = "# commentaire\n\nvieille neuve_a neuve_b  # raison\n"
        self.assertEqual(lire_declaration(texte, self.racine), ([("vieille", ["neuve_a", "neuve_b"])], []))

    def test_une_ligne_sans_nouveau_nom_est_mal_formee(self):
        self.suite("vieille")
        _, defauts = lire_declaration("vieille  # raison\n", self.racine)
        self.assertEqual(defauts, ["suites_decoupees.txt, ligne 1 mal formée : « vieille  # raison »"])

    def test_un_nom_hors_du_motif_est_mal_forme_et_le_numero_compte_les_lignes_vides(self):
        self.suite("vieille")
        _, defauts = lire_declaration("\nvieille Neuve-A\n", self.racine)
        self.assertEqual(defauts, ["suites_decoupees.txt, ligne 2 mal formée : « vieille Neuve-A »"])

    def test_un_nouveau_nom_egal_a_l_ancien_est_mal_forme(self):
        self.suite("vieille")
        annonces, defauts = lire_declaration("vieille vieille neuve\n", self.racine)
        self.assertEqual(defauts, ["suites_decoupees.txt, ligne 1 mal formée : « vieille vieille neuve »"])
        self.assertEqual(annonces, [])

    def test_un_nom_annonce_deux_fois_est_nomme(self):
        self.suite("vieille")
        self.suite("autre")
        _, defauts = lire_declaration("vieille neuve_a\nautre neuve_a neuve_b\n", self.racine)
        self.assertEqual(defauts, ["suites_decoupees.txt : suite annoncée deux fois : neuve_a"])

    def test_un_nom_annonce_deux_fois_sur_une_meme_ligne_est_nomme(self):
        self.suite("vieille")
        _, defauts = lire_declaration("vieille neuve neuve\n", self.racine)
        self.assertEqual(defauts, ["suites_decoupees.txt : suite annoncée deux fois : neuve"])

    def test_une_ancienne_suite_absente_est_nommee(self):
        _, defauts = lire_declaration("fantome neuve\n", self.racine)
        self.assertEqual(defauts, ["suites_decoupees.txt : suite d'origine absente : fantome"])

    def test_aucune_regle_ne_dit_si_un_nouveau_nom_existe(self):
        self.suite("vieille")
        self.suite("neuve_a")   # déjà là : pas un défaut
        _, defauts = lire_declaration("vieille neuve_a neuve_b\n", self.racine)
        self.assertEqual(defauts, [])

    def test_la_declaration_du_depot_n_a_aucun_defaut(self):
        fichier = RACINE / "tests" / "run_all" / "suites_decoupees.txt"
        if fichier.is_file():
            annonces, defauts = lire_declaration(fichier.read_text(encoding="utf-8"), RACINE)
            self.assertEqual(defauts, [])


class AnnoncePerimee(RacineJetable):
    def test_rouge_quand_le_fichier_existe_et_que_toutes_les_suites_annoncees_existent(self):
        for nom in ("vieille", "neuve_a", "neuve_b"):
            self.suite(nom)
        self.declaration("vieille neuve_a neuve_b  # raison\n")
        self.assertEqual(annonce_perimee(self.racine), PERIMEE)

    def test_vert_quand_le_fichier_est_absent(self):
        self.suite("vieille")
        self.assertIsNone(annonce_perimee(self.racine))

    def test_vert_quand_un_dossier_annonce_manque(self):
        for nom in ("vieille", "neuve_a"):
            self.suite(nom)
        self.declaration("vieille neuve_a neuve_b  # raison\n")
        self.assertIsNone(annonce_perimee(self.racine))

    def test_un_dossier_sans_fichier_de_test_ne_compte_pas_comme_existant(self):
        for nom in ("vieille", "neuve_a"):
            self.suite(nom)
        (self.racine / "tests" / "neuve_b").mkdir()
        self.declaration("vieille neuve_a neuve_b  # raison\n")
        self.assertIsNone(annonce_perimee(self.racine))


class AnnoncePerimeeDuDepot(unittest.TestCase):
    def test_la_declaration_du_depot_n_est_pas_perimee(self):
        self.assertIsNone(annonce_perimee(RACINE), PERIMEE)


if __name__ == "__main__":
    unittest.main()
