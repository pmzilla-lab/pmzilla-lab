"""Alignement de la CLI OpenSpec (change workflow-openspec-cli-2-4-1 : exigences 3 et 4, design D4, D5, D6).

    uv run --with pyyaml python -m unittest discover -s tests/composants -p "test_alignement_openspec.py" -v
"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_openspec import DOCKERFILE, GUIDE, verifier  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
VERSION = re.compile(r"\d+\.\d+\.\d+")


class Copie(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)
        for chemin in (DOCKERFILE, GUIDE):
            (self.dossier / chemin).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(RACINE / chemin, self.dossier / chemin)

    def changer(self, chemin, ancien, nouveau):
        fichier = self.dossier / chemin
        texte = fichier.read_text(encoding="utf-8")
        self.assertIn(ancien, texte)
        fichier.write_text(texte.replace(ancien, nouveau, 1), encoding="utf-8")

    def epingle(self):
        return re.search(r"RUN npm install -g @fission-ai/openspec@(\d+\.\d+\.\d+)", (self.dossier / DOCKERFILE).read_text(encoding="utf-8")).group(1)

    def verifier(self):
        return "\n".join(verifier(self.dossier))


class Alignement(Copie):
    def test_guide_et_image_s_accordent(self):
        self.assertEqual(verifier(RACINE), [])

    def test_guide_et_image_different_ligne_d_installation(self):
        self.changer(GUIDE, "npm install -g @fission-ai/openspec@" + self.epingle(), "npm install -g @fission-ai/openspec@9.9.9")
        sortie = self.verifier()
        self.assertIn(GUIDE, sortie)
        self.assertIn(DOCKERFILE, sortie)
        self.assertNotRegex(sortie, VERSION)

    def test_guide_et_image_different_phrase_de_version(self):
        self.changer(GUIDE, "version " + self.epingle() + ", the version of the local CI image", "version 9.9.9, the version of the local CI image")
        sortie = self.verifier()
        self.assertIn(GUIDE, sortie)
        self.assertNotRegex(sortie, VERSION)

    def test_guide_et_image_different_ligne_de_controle(self):
        self.changer(GUIDE, "`openspec --version` (" + self.epingle() + ")", "`openspec --version` (9.9.9)")
        sortie = self.verifier()
        self.assertIn(GUIDE, sortie)
        self.assertNotRegex(sortie, VERSION)

    def test_ligne_du_guide_absente(self):
        for ancien in ("npm install -g @fission-ai/openspec@", "the version of the local CI image", "`openspec --version` ("):
            with self.subTest(ancien=ancien):
                shutil.copy(RACINE / GUIDE, self.dossier / GUIDE)
                self.changer(GUIDE, ancien, "XXX")
                sortie = self.verifier()
                self.assertIn(GUIDE, sortie)
                self.assertNotRegex(sortie, VERSION)

    def test_ligne_d_installation_retiree_de_l_image(self):
        self.changer(DOCKERFILE, "RUN npm install -g @fission-ai/openspec@" + self.epingle(), "RUN true")
        sortie = self.verifier()
        self.assertIn(DOCKERFILE, sortie)
        self.assertNotRegex(sortie, VERSION)

    def test_ligne_d_installation_doublee_dans_l_image(self):
        ligne = "RUN npm install -g @fission-ai/openspec@" + self.epingle()
        self.changer(DOCKERFILE, ligne, ligne + "\n" + ligne)
        sortie = self.verifier()
        self.assertIn(DOCKERFILE, sortie)
        self.assertNotRegex(sortie, VERSION)

    def test_version_non_exacte_dans_l_image(self):
        self.changer(DOCKERFILE, "@fission-ai/openspec@" + self.epingle(), "@fission-ai/openspec@latest")
        self.assertIn(DOCKERFILE, self.verifier())


class ImageEtGuide(unittest.TestCase):
    """Exigence 4 (D4) et procédure du guide (D5), sur l'arbre réel."""

    def lignes_image(self):
        return (RACINE / DOCKERFILE).read_text(encoding="utf-8").splitlines()

    def test_etape_de_construction_apres_l_installation(self):
        lignes = self.lignes_image()
        positions = [i for i, l in enumerate(lignes) if re.match(r"\s*RUN\s+npm install -g @fission-ai/openspec@\d", l)]
        self.assertEqual(len(positions), 1, "une seule ligne d'installation de la CLI OpenSpec attendue")
        suivante = next((l for l in lignes[positions[0] + 1:] if l.strip() and not l.strip().startswith("#")), "")
        self.assertRegex(suivante, r"^\s*RUN\b.*openspec.*--version", "ci/Dockerfile : l'étape qui lance la CLI doit suivre l'installation")

    def test_l_etape_n_ecrit_pas_la_version_une_seconde_fois(self):
        lignes = self.lignes_image()
        porteuses = [l for l in lignes if "@fission-ai/openspec@" in l and not l.lstrip().startswith("#")]
        self.assertEqual(len(porteuses), 1, "seule la ligne d'installation porte @fission-ai/openspec@")
        etape = [l for l in lignes if re.match(r"^\s*RUN\b.*openspec.*--version", l)]
        self.assertTrue(etape, "ci/Dockerfile : étape de contrôle de la CLI absente")
        for l in etape:
            self.assertNotRegex(l, VERSION)

    def test_procedure_du_guide_decrit_l_essai_et_le_retour(self):
        texte = (RACINE / GUIDE).read_text(encoding="utf-8")
        debut = texte.index("### Update the OpenSpec CLI")
        section = texte[debut: texte.index("### Update the CI image")]
        for attendu in ("gestes.sh cli openspec", "validate --all --strict", "fnm"):
            self.assertIn(attendu, section, f"{GUIDE}, 'Update the OpenSpec CLI' : mention de '{attendu}' attendue")


if __name__ == "__main__":
    unittest.main()
