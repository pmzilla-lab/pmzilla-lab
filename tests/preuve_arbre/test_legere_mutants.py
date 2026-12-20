"""
tools/preuve_arbre.py, mutants de la porte légère (change light-gate-doc-branches, tâche 2.1) : chaque condition de `documentaire` / `ensemble_leger` est retirée dans une copie du module ; le scénario qui la garde
doit alors donner un autre résultat que celui du module réel. Un mutant que le scénario ne distingue pas du réel est un test qui ne garde rien.
Remplace : rien. Retrait : avec la porte légère.

    bash tests/run_all.sh preuve_arbre
"""
import importlib.util
import shutil
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SOURCE = (RACINE / "tools" / "preuve_arbre.py").read_text(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_legere import AvecDepot, ENSEMBLE_VRAI, MASQUAGE_VIDE, SORTIE_LECTEURS, SORTIE_PLAGE  # noqa: E402


def charger(dossier: Path, ancien: str, nouveau: str):
    """Le module `preuve_arbre` de la copie où `ancien` (une seule fois dans le source) est remplacé par `nouveau`."""
    assert SOURCE.count(ancien) == 1, f"ancre absente ou multiple : {ancien!r}"
    (dossier / "preuve_arbre.py").write_text(SOURCE.replace(ancien, nouveau), encoding="utf-8")
    for fichier in (RACINE / "tools").iterdir():   # les autres outils (sélecteur, contrôle de masquage, lab_paths) par des liens : seul preuve_arbre.py change
        cible = dossier / fichier.name
        if fichier.name != "preuve_arbre.py" and not cible.exists() and not cible.is_symlink():
            cible.symlink_to(fichier)
    spec = importlib.util.spec_from_file_location("preuve_arbre_mutant", dossier / "preuve_arbre.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Mutants(AvecDepot):
    def mutant(self, ancien, nouveau):
        dossier = self.base_dossier / "mutant"
        dossier.mkdir(exist_ok=True)
        return charger(dossier, ancien, nouveau)

    def reel(self):
        sys.path.insert(0, str(RACINE / "tools"))
        import preuve_arbre
        return preuve_arbre

    def verifier(self, scenario, ancien, nouveau):
        """Le scénario est juste sur le module réel et faux sur le mutant."""
        self.assertTrue(scenario(self.reel()), "le scénario échoue sur le module réel")
        self.assertFalse(scenario(self.mutant(ancien, nouveau)), "le mutant n'est pas vu par le scénario")

    def test_mutant_sans_le_controle_des_prefixes(self):
        sommet = self.branche({"openspec/a.md": "d\n", "docs/b.md": "d\n"})
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet)[0] is None, "if not chemins_documentaires(chemins):", "if False:")

    def test_mutant_sans_la_plage_vide(self):
        self.verifier(lambda m: m.documentaire(self.depot, self.base, self.base) == (None, "aucun chemin changé"), "if not chemins:", "if False:")

    def test_mutant_sans_le_refus_du_masquage(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(masquage=('{"format": 1, "paths": ["openspec/a.md"]}', 0))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, "        if masques:", "        if False:")

    def test_mutant_qui_accepte_un_autre_code_du_masquage(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(masquage=(MASQUAGE_VIDE, 4))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, "if code not in (0, 1):", "if False:")

    def test_mutant_qui_croit_le_code_un_sans_liste(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(masquage=(MASQUAGE_VIDE, 1))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, " or (code == 1 and not chemins)", "")

    def test_mutant_sans_le_code_trois_du_selecteur(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=("select_suites : exécution complète requise : x\n", 3))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils) == (None, "exécution complète requise par la sélection"),
                      "    if code == 3:", "    if False:")

    def test_mutant_qui_accepte_un_autre_code_du_selecteur(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(lecteurs=(SORTIE_LECTEURS, 2))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, """    code, sortie_lecteurs = _lancer([sys.executable, "-I", selecteur, "--openspec-readers", "--root", repo])
    if code != 0:""", """    code, sortie_lecteurs = _lancer([sys.executable, "-I", selecteur, "--openspec-readers", "--root", repo])
    if False:""")

    def test_mutant_sans_le_refus_des_suites_du_mac(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(plage=(SORTIE_PLAGE + "select_suites : hooks : x\n", 0))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, "        if suite in du_mac:", "        if False:")

    def test_mutant_sans_le_controle_des_gardes(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        sans = "select_suites : backlog : x\n"
        outils = self.outils_doubles(plage=(sans, 0), lecteurs=(sans, 0))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, " or not all(g in suites for g in GARDES_LEGERES)", "")

    def test_mutant_sans_la_regle_des_noms(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        outils = self.outils_doubles(lecteurs=(SORTIE_LECTEURS + "select_suites : mauvais.nom : x\n", 0))
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, outils=outils)[0] is None, " or not all(SUITE_LEGERE.fullmatch(s) for s in suites)", "")

    def test_mutant_sans_la_marque_de_suspension(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.marque.write_text("x\n")
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, suspension=self.marque)[0] is None, "        if _suspendue(suspension):", "        if False:")

    def test_mutant_qui_ne_suspend_pas_sur_une_marque_illisible(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        import os
        os.chmod(self.donnees / "ci", 0o000)
        if os.geteuid() == 0:
            self.skipTest("un administrateur lit tout")
        self.verifier(lambda m: m.documentaire(self.depot, self.base, sommet, suspension=self.marque)[0] is None, """    except Exception:
        return True
    return True""", """    except Exception:
        return False
    return True""")

    def test_mutant_qui_ignore_l_arbre_du_sommet(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(self.base), ",".join(ENSEMBLE_VRAI))
        self.verifier(lambda m: m.preuve_legere(self.depot, self.base, sommet, self.arbre_de(self.base), index=self.index) is None, "if code != 0 or sortie.strip() != arbre:", "if False:")

    def test_mutant_qui_additionne_ou_couvre_partiellement(self):
        sommet = self.branche({"openspec/a.md": "d\n"})
        self.ligne_index(self.arbre_de(sommet), "backlog,secret_scan")
        self.verifier(lambda m: m.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet), index=self.index) is None,
                      "index_proven(arbre, suites, index if index is not None else preuves_index_donnees_path())", "index_proven(arbre, (), index if index is not None else preuves_index_donnees_path())")

    def test_mutant_qui_lit_le_fichier_d_une_variable_d_essai(self):
        import os
        from unittest import mock
        sommet = self.branche({"openspec/a.md": "d\n"})
        autre = self.base_dossier / "autre-index"
        autre.write_text(f"{self.arbre_de(sommet)}\tcle\t{','.join(ENSEMBLE_VRAI)}\n")

        def scenario(m):
            with mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.donnees), "CI_LOCAL_PREUVES_INDEX": str(autre)}):
                return m.preuve_legere(self.depot, self.base, sommet, self.arbre_de(sommet)) is None
        self.verifier(scenario, "index if index is not None else preuves_index_donnees_path()", "index if index is not None else preuves_index_path()")


if __name__ == "__main__":
    unittest.main()
