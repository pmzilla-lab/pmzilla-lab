"""
revue d'Argus : tests rouges avant le code.

 - P1 : le retrait du serveur jetable n'échappe jamais (docker introuvable, docker rm qui dépasse le délai) : les quatre lignes et la ligne finale s'impriment, code inchangé ;
 - P2 : pgrep illisible (introuvable, code 2 ou plus) rend le contrôle agents rouge, jamais vert ; code 1 seul vaut « aucun processus » ;
 - (contrôle plus strict, décision de l'auteur) : l'écho à blanc masque la valeur des affectations des trois variables de mot de passe ;
 - le conteneur jetable démarre avec --network none.

Valeurs de secret : sentinelles factices seulement.

    python3 -I -B -m unittest discover -s tests/simulation_geste -k test_simulation_geste. -k .Declarations. -k .Requetes. -k .ControleAgents. -k .ControleRevue. -k .ControleMotDePasse. -k .ControleRequete. -k .Planifier. -k .Conclure. -k .EchoMasque. -k .MasqueEtenduModele. -k .ValeursModele. -k .ArretModele. -k .BlocModele. -k .TemplateTest. -k .SimulationBloc.test_un_ -k .SimulationBloc.test_le_bloc -k .SimulationBloc.test_redefinition -k .SimulationBloc.test_sortir -k .Refusals. -k .Uses. -k .Blanks. -k .Code. -k .Header. -k .Simulated. -q
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_controles as tc  # noqa: E402
import test_simulation_geste as tsg  # noqa: E402

simulation_geste = tc.simulation_geste
V1, V2, V3 = tc.V1, tc.V2, tc.V3
SETTINGS = tsg.SETTINGS
SENTINELLES = {V1: "sentinelle-factice-un", V2: "sentinelle-factice-deux", V3: "sentinelle-factice-trois"}

FAUX_DOCKER_RM_LENT = """#!/usr/bin/env python3
import sys, time
args = sys.argv[1:]
if args[:1] == ["rm"]:
    time.sleep(8)
if args[:1] == ["run"]:
    print("abcdef123456")
sys.exit(0)
"""


class Retrait(tc.AvecOutil):
    """P1."""

    def sans_docker(self):
        (self.fauxbin / "docker").unlink()
        chemin = f"{self.fauxbin}:/usr/bin:/bin"
        self.assertIsNone(shutil.which("docker", path=chemin), "précondition : aucun docker sur ce PATH")
        return chemin

    def test_docker_introuvable_les_quatre_lignes_et_la_ligne_finale_s_impriment(self):
        chemin = self.sans_docker()
        r = self.lancer(self.script('REQ_A="SELECT 1"\nsortir 0'), PATH=chemin)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        lignes = [l for l in r.stdout.split("\n") if l.startswith(("contrôle", "simulation"))]
        self.assertEqual(len(lignes), 5, r.stdout + r.stderr)
        self.assertEqual([l.split(" :")[0] for l in lignes[:4]], ["contrôle agents", "contrôle revue", "contrôle mot de passe", "contrôle requête"])
        self.assertEqual(lignes[3], "contrôle requête : rouge (serveur jetable indisponible)")
        self.assertRegex(lignes[4], r"^simulation : rouge \(\d+ contrôle\(s\) rouge\(s\)\)$")

    def test_docker_rm_qui_depasse_le_delai_ne_fait_pas_planter_l_outil(self):
        (self.fauxbin / "docker").write_text(FAUX_DOCKER_RM_LENT, encoding="utf-8")
        (self.fauxbin / "docker").chmod(0o755)
        lignes, premiere = ['REQ_A="SELECT 1"'], 1
        with mock.patch.dict(os.environ, {"PATH": f"{self.fauxbin}:{os.environ.get('PATH', '')}"}), mock.patch.object(simulation_geste, "DELAI_LECTURE", 1):
            rendu = simulation_geste.lancer_controles((lignes, premiere), SETTINGS)
        self.assertEqual(len(rendu), 4, rendu)
        self.assertEqual([l.split(" :")[0] for l in rendu], ["contrôle agents", "contrôle revue", "contrôle mot de passe", "contrôle requête"])

    def test_retirer_n_echappe_jamais(self):
        for faute in (FileNotFoundError("docker"), subprocess.TimeoutExpired("docker", 1), OSError("boom")):
            with self.subTest(faute=type(faute).__name__):
                serveur = simulation_geste.ServeurJetable(SETTINGS)
                serveur.tente = True
                with mock.patch("subprocess.run", side_effect=faute):
                    serveur.retirer()   # ne lève rien


class PgrepIllisible(tc.AvecOutil):
    """P2."""

    def test_pur_illisible_est_rouge(self):
        self.assertRegex(simulation_geste.controle_agents(None, "", settings=SETTINGS), r"^contrôle agents : rouge \(")

    def test_lecture_pgrep_code_1_vert_code_2_ou_introuvable_rouge(self):
        for code, attendu_vert in ((1, True), (2, False), (3, False)):
            with self.subTest(code=code):
                (self.fauxbin / "pgrep").write_text(f"#!/bin/sh\nexit {code}\n", encoding="utf-8")
                with mock.patch.dict(os.environ, {"PATH": f"{self.fauxbin}:{os.environ.get('PATH', '')}"}):
                    verdict = simulation_geste.controle_agents(simulation_geste.lire_processus(SETTINGS), "", settings=SETTINGS)
                self.assertEqual(verdict.startswith("contrôle agents : vert"), attendu_vert, verdict)
        with self.subTest(cas="introuvable"):
            vide = Path(tempfile.mkdtemp(dir=self.travail))
            with mock.patch.dict(os.environ, {"PATH": str(vide)}):
                verdict = simulation_geste.controle_agents(simulation_geste.lire_processus(SETTINGS), "", settings=SETTINGS)
            self.assertRegex(verdict, r"^contrôle agents : rouge \(")

    def test_outil_pgrep_qui_sort_2_donne_controle_agents_rouge_et_code_1(self):
        (self.fauxbin / "pgrep").write_text("#!/bin/sh\necho 'pgrep: erreur fatale' >&2\nexit 2\n", encoding="utf-8")
        (self.fauxbin / "pgrep").chmod(0o755)
        r = self.lancer(self.script("sortir 0"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"(?m)^contrôle agents : rouge \(")
        self.assertNotRegex(r.stdout, r"(?m)^contrôle agents : vert")
        self.assertRegex(r.stdout, r"(?m)^simulation : rouge \(1 contrôle\(s\) rouge\(s\)\)$")


class EchoMasque(tsg.AvecDossier):
    """aucune valeur des trois variables de mot de passe n'est imprimée, même une fois, par l'écho à blanc."""

    def corps(self):
        return "\n".join([
            'PIN="/pin"',
            f'MDP_REP="{SENTINELLES[V3]}"',
            f'faire env {V1}="{SENTINELLES[V1]}" {V2}=\'{SENTINELLES[V2]}\' {V3}="$MDP_REP" bash "$PIN/tools/rehearse.sh" up',
            f'faire env {V1}={SENTINELLES[V1]}-nue AUTRE_VARIABLE=reste-visible true',
            "sortir 0"])

    def verifier_sortie(self, texte):
        for variable, valeur in SENTINELLES.items():
            self.assertNotIn(valeur, texte, f"la valeur de {variable} est imprimée")
        self.assertIn(V1 + "=", texte, "le nom de la variable reste visible, seule la valeur est masquée")
        self.assertIn("AUTRE_VARIABLE=reste-visible", texte, "une affectation hors des trois variables n'est pas masquée")

    def test_gabarit_a_blanc_stdout_et_journal(self):
        script = tsg.construire(self.base, self.corps())
        r = self.lancer_script(script, ETAPE_A_BLANC="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.verifier_sortie(r.stdout + r.stderr)
        for journal in self.etapes.glob("*.log"):
            if not journal.is_symlink():
                self.verifier_sortie(journal.read_text(encoding="utf-8"))

    def test_simulation_stdout(self):
        r = self.simuler(tsg.construire(self.base, self.corps()))
        self.assertIn("contrôle mot de passe : vert", r.stdout, r.stdout + r.stderr)
        self.verifier_sortie(r.stdout + r.stderr)


class ReseauJetable(tc.AvecOutil):
    """Réseau du serveur jetable."""

    def test_le_conteneur_jetable_demarre_avec_network_none(self):
        r = self.lancer(self.script('REQ_A="SELECT 1"\nsortir 0'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        runs = [a for a in self.appels() if a and a[0] == "run"]
        self.assertTrue(runs, "aucun conteneur jetable démarré")
        for a in runs:
            reseau = [a[i + 1] for i, x in enumerate(a[:-1]) if x in ("--network", "--net")] + [x.split("=", 1)[1] for x in a if x.startswith(("--network=", "--net="))]
            self.assertEqual(reseau, ["none"], a)


if __name__ == "__main__":
    unittest.main()
