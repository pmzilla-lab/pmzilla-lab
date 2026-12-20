"""
La copie figée du lecteur porte la liste des vues refusées (tâche 15.4a du refus des vues fermées ; conception V1, « Frozen copy of the reader » ; R-20261123-29 G5).

    bash tests/run_all.sh outils_figes

Le lecteur résout le fichier depuis son propre dossier, `<dossier du lecteur>/../contrats/vues-refusees.json`, jamais depuis le dossier courant : dans la copie figée, c'est
`copie/contrats/vues-refusees.json`. La liste fermée `tools/outils_figes/liste.txt` porte donc la ligne `C contrats/vues-refusees.json`, et l'enveloppe `flow_views.sh` nomme
`copie/contrats/vues-refusees.json` dans son contrôle d'empreinte, de sorte que le script de copie le recopie avec le lecteur et le rafraîchisse quand il change. Sans le fichier dans
la copie, le lecteur refuse toutes les vues (échec fermé) : sûr, mais la session ne lirait plus aucune vue. Sans base ; aucune donnée ; aucun dossier réel.

Remplace : rien. Retrait : avec le bac à sable (la liste fermée), ou avec le fichier.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "tools" / "outils_figes"
FICHIER = "contrats/vues-refusees.json"
DEPENDANCES_DU_LECTEUR = ("flow_views.py", "db.py", "messages.py", "flow_views_messages.py", "lab_paths.py")

CHARGER = (
    "import importlib.util, sys\n"
    "dossier, chemin = sys.argv[1], sys.argv[2]\n"
    "sys.path.insert(0, dossier)\n"
    "spec = importlib.util.spec_from_file_location('flow_views_copie', chemin)\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "print(module.FICHIER_VUES_REFUSEES)\n"
    "print(module.LISTE_ILLISIBLE)\n"
)


def liste_figee() -> list[tuple[str, str]]:
    sortie = []
    for ligne in (SOURCE / "liste.txt").read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("#"):
            genre, chemin = ligne.split(" ", 1)
            sortie.append((genre, chemin))
    return sortie


class LaCopieFigeePorteLeFichier(unittest.TestCase):
    def test_la_liste_fermee_porte_la_ligne_du_fichier_des_vues_refusees(self):
        self.assertIn(("C", FICHIER), liste_figee())

    def test_l_enveloppe_du_lecteur_controle_l_empreinte_du_fichier_de_la_copie(self):
        texte = (SOURCE / "flow_views.sh").read_text(encoding="utf-8").replace("\\\n", " ")
        m = re.search(r"^fige_verifier (.*)$", texte, re.M)
        self.assertIsNotNone(m)
        self.assertIn(f"copie/{FICHIER}", m.group(1).split())

    def test_le_fichier_de_la_liste_existe_dans_le_depot(self):
        self.assertTrue((RACINE / FICHIER).is_file())


class LeLecteurFigeResoutLeFichierDepuisSonDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.copie = self.base / "copie"
        (self.copie / "tools").mkdir(parents=True)
        for nom in DEPENDANCES_DU_LECTEUR:
            shutil.copy(RACINE / "tools" / nom, self.copie / "tools" / nom)
        self.ailleurs = self.base / "ailleurs"
        self.ailleurs.mkdir()

    def charger(self) -> list[str]:
        r = subprocess.run([sys.executable, "-I", "-c", CHARGER, str(self.copie / "tools"), str(self.copie / "tools" / "flow_views.py")],
                           capture_output=True, text=True, cwd=str(self.ailleurs))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    def test_avec_le_fichier_dans_la_copie_le_lecteur_l_ouvre_et_la_liste_est_lisible(self):
        (self.copie / "contrats").mkdir()
        shutil.copy(RACINE / FICHIER, self.copie / FICHIER)
        chemin, illisible = self.charger()
        self.assertEqual(Path(chemin).resolve(), (self.copie / FICHIER).resolve())
        self.assertEqual(illisible, "False")

    def test_sans_le_fichier_dans_la_copie_le_lecteur_refuse_toutes_les_vues(self):
        chemin, illisible = self.charger()
        self.assertEqual(Path(chemin).resolve(), (self.copie / FICHIER).resolve())
        self.assertEqual(illisible, "True")


if __name__ == "__main__":
    unittest.main()
