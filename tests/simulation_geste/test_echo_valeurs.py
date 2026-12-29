"""
(revue d'Argus, tour 2) : tests rouges avant le code.

Le masquage de faire (modele-geste.zsh) couvre toute occurrence de la VALEUR d'un des trois mots de passe,
quelle que soit la forme : NOM=valeur, --env=NOM=valeur, -eNOM=valeur, chaine passee a sh -c, autre nom (PGPASSWORD), URL de connexion.
Le nom de la variable et les arguments sans valeur secrete restent visibles. Valeurs factices seulement.

    python3 -I -B -m unittest discover -s tests/simulation_geste -k test_simulation_geste. -k .Declarations. -k .Requetes. -k .ControleAgents. -k .ControleRevue. -k .ControleMotDePasse. -k .ControleRequete. -k .Planifier. -k .Conclure. -k .EchoMasque. -k .MasqueEtenduModele. -k .ValeursModele. -k .ArretModele. -k .BlocModele. -k .TemplateTest. -k .SimulationBloc.test_un_ -k .SimulationBloc.test_le_bloc -k .SimulationBloc.test_redefinition -k .SimulationBloc.test_sortir -k .Refusals. -k .Uses. -k .Blanks. -k .Code. -k .Header. -k .Simulated. -q
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_controles as tc  # noqa: E402
import test_simulation_geste as tsg  # noqa: E402

V1, V2, V3 = tc.V1, tc.V2, tc.V3
VALEUR = "factice-valeur-9137"

FORMES = {
    "env_long": f'faire docker run --env={V1}={VALEUR} image',
    "env_court": f'faire docker run -e{V2}={VALEUR} image',
    "env_court_separe": f'faire docker run -e {V3}={VALEUR} image',
    "chaine_sh_c": f'faire sh -c "export {V1}={VALEUR}; echo fait"',
    "autre_nom": f'faire env PGPASSWORD={VALEUR} psql',
    "url_connexion": f'faire psql "postgresql://utilisateur:{VALEUR}@hote:5432/base"',
    "valeur_dans_variable": f'MDP="{VALEUR}"\nfaire print -r -- "mdp=$MDP fin"',
}


# Fakes each form launches outside the dry run; the notification of the end of the gesture comes last.
APPELS_HORS_BLANC = {"env_long": ["docker", "osascript"], "env_court": ["docker", "osascript"], "chaine_sh_c": ["osascript"],
                     "autre_nom": ["psql", "osascript"], "url_connexion": ["psql", "osascript"]}


class MasqueEtendu:
    gabarit = None

    def corps(self, forme):
        # La valeur est d'abord vue sous un des trois noms (forme exacte), puis reprise sous la forme testee.
        return "\n".join([f'export {V1}="{VALEUR}"', f'faire env {V1}="{VALEUR}" true', FORMES[forme], "sortir 0"])

    def verifier(self, forme, blanc):
        texte = self.gabarit.read_text(encoding="utf-8")
        script = tsg.construire(self.base, self.corps(forme), gabarit=texte)
        r = self.lancer_script(script, **({"ETAPE_A_BLANC": "1"} if blanc else {"appels": APPELS_HORS_BLANC[forme]}))
        sortie = r.stdout + r.stderr
        self.assertNotIn(VALEUR, sortie, f"forme {forme} : la valeur est imprimee")
        self.assertIn("***", sortie, f"forme {forme} : aucun marqueur de masquage")
        for journal in self.etapes.glob("*.log"):
            if not journal.is_symlink():
                self.assertNotIn(VALEUR, journal.read_text(encoding="utf-8"), f"forme {forme} : la valeur est au journal")

    def test_formes_a_blanc(self):
        for forme in FORMES:
            with self.subTest(forme=forme):
                self.verifier(forme, True)

    def test_formes_hors_blanc_echo_plus(self):
        for forme in ("env_long", "env_court", "chaine_sh_c", "autre_nom", "url_connexion"):
            with self.subTest(forme=forme):
                self.verifier(forme, False)

    def test_le_nom_et_le_reste_de_la_commande_restent_visibles(self):
        script = tsg.construire(self.base, f'faire docker run --env={V1}={VALEUR} image-visible\nsortir 0', gabarit=self.gabarit.read_text(encoding="utf-8"))
        r = self.lancer_script(script, ETAPE_A_BLANC="1")
        self.assertIn(f"--env={V1}=", r.stdout)
        self.assertIn("image-visible", r.stdout)
        self.assertNotIn(VALEUR, r.stdout + r.stderr)


class MasqueEtenduModele(MasqueEtendu, tsg.AvecDossier):
    gabarit = tsg.GABARIT


if __name__ == "__main__":
    unittest.main()
