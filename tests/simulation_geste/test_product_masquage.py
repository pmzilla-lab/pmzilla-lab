"""
Masking tests of the product with its real password names, assertions unchanged (design D5, D7 point 6).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers_product_masquage import (CORPS, GABARIT, MIGR, DEBUT, V1, V2, V3, Arret, AfterNameInAddress, AvecDossier, Bloc, MasqueEtendu, Valeurs, bloc, construire)  # noqa: E402


SENTINELLES = {V1: "sentinelle-factice-un", V2: "sentinelle-factice-deux", V3: "sentinelle-factice-trois"}


class EchoMasque(AvecDossier):
    """DN1 : aucune valeur des trois variables de mot de passe n'est imprimée, même une fois, par l'écho à blanc."""

    def corps(self):
        return "\n".join([
            'PIN="/pin"',
            f'MDP_REP="{SENTINELLES[V3]}"',
            f'faire env {V1}="{SENTINELLES[V1]}" {V2}=\'{SENTINELLES[V2]}\' {V3}="$MDP_REP" bash "$PIN/tools/db_rehearsal.sh" up',
            f'faire env {V1}={SENTINELLES[V1]}-nue AUTRE_VARIABLE=reste-visible true',
            "sortir 0"])

    def verifier_sortie(self, texte):
        for variable, valeur in SENTINELLES.items():
            self.assertNotIn(valeur, texte, f"la valeur de {variable} est imprimée")
        self.assertIn(V1 + "=", texte, "le nom de la variable reste visible, seule la valeur est masquée")
        self.assertIn("AUTRE_VARIABLE=reste-visible", texte, "une affectation hors des trois variables n'est pas masquée")

    def test_gabarit_a_blanc_stdout_et_journal(self):
        script = construire(self.base, self.corps())
        r = self.lancer_script(script, ETAPE_A_BLANC="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.verifier_sortie(r.stdout + r.stderr)
        for journal in self.etapes.glob("*.log"):
            if not journal.is_symlink():
                self.verifier_sortie(journal.read_text(encoding="utf-8"))

    def test_simulation_stdout(self):
        r = self.simuler(construire(self.base, self.corps()))
        self.assertIn("contrôle mot de passe : vert", r.stdout, r.stdout + r.stderr)
        self.assertIn("docker", self.appels_lances, "le contrôle des conteneurs n'a pas appelé le faux docker")
        self.verifier_sortie(r.stdout + r.stderr)


class MasqueEtenduModele(MasqueEtendu, AvecDossier):
    gabarit = GABARIT


class ValeursModele(Valeurs, AvecDossier):
    gabarit = GABARIT


class ArretModele(Arret, AvecDossier):
    gabarit = GABARIT


class BlocModele(Bloc, AvecDossier):
    gabarit = GABARIT


class TemplateTest(AfterNameInAddress, AvecDossier):
    gabarit = GABARIT


FONCTIONS = ("faire", "masquer", "masquer_ou_arreter", "arreter", "connues", "ecrire", "fin")   # written here: a name dropped by the tool must redden


class SimulationBloc(AvecDossier):
    def _simuler(self, texte: str):
        chemin = self.base / "geste.zsh"
        chemin.write_text(texte, encoding="utf-8")
        return self.simuler(chemin)

    def _geste(self, nouveau_bloc: str) -> str:
        texte = construire(self.base, "faire true\nsortir 0").read_text(encoding="utf-8")
        return texte.replace(bloc(texte), nouveau_bloc)

    def test_un_bloc_qui_n_est_pas_celui_du_gabarit_est_refuse(self):
        actuel = bloc(GABARIT.read_text(encoding="utf-8"))
        ancien = actuel[:actuel.index("SECRETS=()")] if "SECRETS=()" in actuel else actuel[:actuel.index("faire() {")]
        cas = {
            "faire_ancien_sans_masquage": ancien + 'faire() {\n  print -r -- "+ $*"\n  "$@"\n}\n',
            "une_ligne_modifiee": actuel.replace("code=1\n", "code=1 \n:\n", 1),
            "marqueur_recopie_sans_le_bloc": DEBUT + " (marqueur : BLOC-GESTE v2)\nsortir() { exit \"$1\"; }\nfaire() { \"$@\" }\n",
        }
        for nom, nouveau in cas.items():
            with self.subTest(cas=nom):
                texte = self._geste(nouveau)
                self.assertNotEqual(bloc(texte), actuel)
                r = self._simuler(texte)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("hors gabarit", r.stdout)
                self.assertNotIn("à blanc :", r.stdout, "le geste refusé ne doit pas être joué")

    def test_le_bloc_du_gabarit_est_admis(self):
        r = self._simuler(self._geste(bloc(GABARIT.read_text(encoding="utf-8"))))
        self.assertNotIn("hors gabarit", r.stdout)
        self.assertIn("à blanc : true", r.stdout)

    def _refuse(self, ligne: str):
        texte = construire(self.base, ligne + "\nfaire true\nsortir 0").read_text(encoding="utf-8")
        r = self._simuler(texte)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("hors gabarit", r.stdout)
        self.assertNotIn("à blanc :", r.stdout, "le geste refusé ne doit pas être joué")

    def test_redefinition_en_tete_de_ligne_refusee(self):
        for nom in FONCTIONS:
            for ligne in (f'{nom}() {{ "$@"; }}', f'function {nom} {{ "$@"; }}'):
                with self.subTest(ligne=ligne):
                    self._refuse(ligne)

    def test_redefinition_ailleurs_dans_la_ligne_refusee(self):
        for nom in FONCTIONS:
            for ligne in (f'x=1; {nom}() {{ "$@"; }}', f'if true; then {nom}() {{ "$@"; }}; fi', f"functions[{nom}]='\"$@\"'", f"x=1; functions[{nom}]='\"$@\"'"):
                with self.subTest(ligne=ligne):
                    self._refuse(ligne)

    def test_sortir_et_avant_fin_restent_redefinissables(self):
        for ligne in ('sortir() { code="$1"; exit "$1"; }', 'avant_fin() { print -r -- fin; }'):
            with self.subTest(ligne=ligne):
                r = self._simuler(construire(self.base, ligne + "\nfaire true\nsortir 0").read_text(encoding="utf-8"))
                self.assertNotIn("hors gabarit", r.stdout)
                self.assertIn("à blanc : true", r.stdout)

    def test_le_geste_groupe_des_migrations_n_est_pas_hors_gabarit(self):
        r = self.simuler(MIGR)
        self.assertNotIn("hors gabarit", r.stdout)
        self.assertIn("à blanc : ", r.stdout)


if __name__ == "__main__":
    unittest.main()
