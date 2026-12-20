"""Convertisseur revue vers JSON : une exception non prévue dans convertir ou ecrire est un refus `interne` (code 6), jamais le code 1 du rouge, et rien n'est créé.

    bash tests/run_all.sh revue_vers_json
"""
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import OUTIL, PREFIXE, AvecDepot, env_propre, exiger_outil  # noqa: E402

# Pilote : charge l'outil réel par son chemin, remplace une fonction par une exception inattendue, puis appelle main comme le fait la ligne de commande.
PILOTE = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("revue_vers_json", sys.argv[1])
outil = importlib.util.module_from_spec(spec)
spec.loader.exec_module(outil)
def panne(*a, **k):
    raise RuntimeError("panne simulée")
setattr(outil, sys.argv[2], panne)
sys.exit(outil.main(sys.argv[3:]))
"""


class ExceptionInattendue(AvecDepot):
    def lancer_avec_panne(self, fonction, revue):
        exiger_outil()
        pilote = self.tmp / "pilote.py"
        pilote.write_text(PILOTE, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(pilote), str(OUTIL), fonction, str(revue), self.arbre1, "--sortie", str(self.sortie), "--repo", str(self.depot)],
                              cwd=str(self.tmp), env=env_propre(), capture_output=True, text=True, timeout=60)

    def verifie(self, r):
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertNotEqual(r.returncode, 1)
        self.assertEqual(r.stderr.strip(), PREFIXE + "refus : interne")
        self.assertEqual(r.stdout, "")
        self.assertFalse(self.sortie.exists())
        self.assertEqual(list(self.sortie.parent.iterdir()), [])

    def test_ecrire_qui_leve_runtimeerror_donne_6_interne(self):
        self.verifie(self.lancer_avec_panne("ecrire", self.verte()))

    def test_ecrire_qui_leve_sur_une_revue_rouge_ne_donne_pas_1(self):
        self.verifie(self.lancer_avec_panne("ecrire", self.rouge([("bug", "tools/a.py", "la borne est fausse")])))

    def test_convertir_qui_leve_runtimeerror_donne_6_interne(self):
        self.verifie(self.lancer_avec_panne("convertir", self.verte()))


if __name__ == "__main__":
    unittest.main()
