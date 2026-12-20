"""Option d'espace de travail de l'installation (R-20261205-35 (3), design D1 de reduire-gestes-auteur-session) : `-w`, `--workspace` et `--workspace=` vers un paquet du dépôt,
c'est-à-dire une entrée de `workspaces` du package.json du dossier d'installation ou le nom du paquet de cette entrée ; toute autre valeur, `--workspaces`, `-ws`,
`--include-workspace-root`, deux options et `-g` restent refusés. Un dépôt jetable (aide_npm_ci.py), aucun npm, aucun node, aucun réseau.

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/npm_guard -q -f
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_npm_ci import AvecDepot, npm_ci_conditions  # noqa: E402

PREFIXE = "garde npm : npm install refusé : "
FORME = npm_ci_conditions.PHRASE_FORME_INSTALLATION
ESPACE = "espace npm hors des paquets du dépôt"
PAQUET = "@mothra/serveur"
RACINE = '{"name": "mothra", "workspaces": ["serveur", "web"]}\n'


class AvecEspaces(AvecDepot):
    def setUp(self):
        super().setUp()
        self.depot.ecrire(self.wt, "mothra/package.json", RACINE)
        self.depot.ecrire(self.wt, "mothra/serveur/package.json", '{"name": "%s"}\n' % PAQUET)
        self.depot.ecrire(self.wt, "mothra/web/package.json", '{"name": "web"}\n')


class EspaceAdmis(AvecEspaces):
    def test_dossier_et_nom_du_paquet_sous_les_trois_ecritures(self):
        for valeur in ("serveur", PAQUET, "web"):
            for ecriture in (f"-w {valeur}", f"--workspace {valeur}", f"--workspace={valeur}"):
                with self.subTest(ecriture=ecriture):
                    self.assertEqual(self.lancer(f"npm install -E fastify@5.1.0 {ecriture}"), (0, ""))

    def test_avec_cd_et_update_et_ordre_libre(self):
        self.assertEqual(self.lancer(f"cd {self.mothra} && npm install -w serveur fastify@5.1.0 -E", cwd=self.depot.repo), (0, ""))
        self.assertEqual(self.lancer("npm update fastify -w serveur"), (0, ""))
        self.assertEqual(self.lancer("npm i -w web"), (0, ""))


class EspaceRefuse(AvecEspaces):
    def refuse(self, commande, phrase, **options):
        code, erreur = self.lancer(commande, **options)
        self.assertEqual(code, 2, erreur)
        self.assertTrue(erreur.startswith(PREFIXE), erreur)
        self.assertIn(phrase, erreur)
        self.assertNotIn(str(self.depot.base), erreur)
        return erreur

    def test_valeur_inconnue(self):
        for valeur in ("autre", "mothra", "serveur/", "./serveur", "../serveur", "SERVEUR", "@mothra/web", "/tmp"):
            with self.subTest(valeur=valeur):
                self.refuse(f"npm install -w {valeur}", ESPACE)

    def test_package_json_invalide_ou_absent(self):
        for texte in ("{pas du json", "[]", '{"workspaces": "serveur"}', '{"workspaces": [1]}'):
            with self.subTest(texte=texte):
                self.depot.ecrire(self.wt, "mothra/package.json", texte)
                self.refuse("npm install -w serveur", ESPACE)
        (self.mothra / "package.json").unlink()
        self.refuse("npm install -w serveur", ESPACE)

    def test_entree_generique_ou_hors_du_dossier_jamais_admise(self):
        self.depot.ecrire(self.wt, "mothra/package.json", '{"workspaces": ["x*", "..", "../x", "/tmp"]}\n')
        for valeur in ("..", "../x", "/tmp"):
            with self.subTest(valeur=valeur):
                self.refuse(f"npm install -w {valeur}", ESPACE)

    def test_entree_qui_est_un_lien_ou_sort_du_dossier(self):
        os.symlink(self.wt / "README.md", self.mothra / "lien")
        os.makedirs(self.depot.base / "dehors")
        os.symlink(self.depot.base / "dehors", self.mothra / "sortie")
        self.depot.ecrire(self.wt, "mothra/package.json", '{"workspaces": ["lien", "sortie"]}\n')
        self.depot.ecrire(self.depot.base / "dehors", "package.json", '{"name": "externe"}\n')
        for valeur in ("lien", "sortie", "externe"):
            with self.subTest(valeur=valeur):
                self.refuse(f"npm install -w {valeur}", ESPACE)

    def test_l_espace_n_est_calcule_qu_apres_la_condition_du_dossier(self):
        erreur = self.refuse("npm install -w inconnu", "pas dans le dossier mothra d'un worktree", cwd=self.depot.repo / "mothra")
        self.assertNotIn(ESPACE, erreur)
        self.depot.verrou_de_fin()
        erreur = self.refuse("npm install -w inconnu", "fin en cours (verrou de fin présent)")
        self.assertNotIn(ESPACE, erreur)

    def test_formes_voisines_refusees_par_la_forme(self):
        for commande in ("npm install --workspaces", "npm install -ws", "npm install --include-workspace-root", "npm install -w serveur -w web",
                         "npm install -w serveur --workspace web", "npm install --workspace=serveur --workspace=web", "npm install -g -w serveur",
                         "npm install -w serveur -g", "npm install -w", "npm install --workspace", "npm install --workspace=", "npm install -w -E",
                         "npm install -w serveur --workspaces", "npm install -w serveur --include-workspace-root", "npm install -wserveur", "npm install --workspaces=true", "npm install -w '*'", "npm install -w *"):
            with self.subTest(commande=commande):
                self.refuse(commande, FORME)

    def test_les_phrases(self):
        self.assertIn("-w ou --workspace <paquet du dépôt>", FORME)
        self.assertIn("[-w <paquet du dépôt>]", npm_ci_conditions.FIN_INSTALLATION)
        self.assertEqual(npm_ci_conditions.phrase("espace"),
                         "espace npm hors des paquets du dépôt (-w ou --workspace : un dossier de workspaces du package.json, ou le nom de son paquet)")
        self.assertNotIn("espace", npm_ci_conditions.PHRASES)


class FonctionsPures(AvecEspaces):
    def test_paquets_du_depot(self):
        self.assertEqual(npm_ci_conditions.paquets_du_depot(str(self.mothra)), frozenset({"serveur", PAQUET, "web"}))

    def test_paquets_du_depot_illisible(self):
        self.assertIsNone(npm_ci_conditions.paquets_du_depot(str(self.depot.base / "absent")))
        self.depot.ecrire(self.wt, "mothra/package.json", "{")
        self.assertIsNone(npm_ci_conditions.paquets_du_depot(str(self.mothra)))

    def test_forme_installation_garde_ses_deux_valeurs(self):
        f = npm_ci_conditions.forme_installation
        self.assertEqual(f("npm install -w serveur", "/x/mothra"), ("mothra", "/x/mothra"))
        self.assertEqual(npm_ci_conditions.espace_demande("npm install -w serveur"), "serveur")
        self.assertEqual(npm_ci_conditions.espace_demande("npm install --workspace=web -E"), "web")
        self.assertIsNone(npm_ci_conditions.espace_demande("npm install -E"))


if __name__ == "__main__":
    unittest.main()
