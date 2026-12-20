"""Installation par la session (levées du point 10, R-20261130-31, D4 et D10) : `npm install`, `i`, `add` et `update` dans le dossier mothra d'un worktree de branche sans fin en cours,
et `npm install -g @fission-ai/openspec@<version exacte>` seulement ; chaque cas passe par `main` de la garde avec le JSON du hook et son `cwd`, dans un dépôt jetable
(aide_npm_ci.py). Aucun npm, aucun node, aucun réseau. Erreur visée par les refus : un paquet installé dans l'espace de travail, dans un autre dossier ou sous une fin de branche
en cours, ou une version non exacte (invariant 14 de mothra) ; les formes que les règles deny refusaient et que la garde seule retient (publish, exec, x, audit fix, npx, ci avec
option, abréviations) restent refusées : elles sont rejouées ici.

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/npm_guard -q -f
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_npm_ci import AvecDepot, npm_ci_conditions  # noqa: E402

PREFIXE = "garde npm : npm install refusé : "
FORME = npm_ci_conditions.PHRASE_FORME_INSTALLATION
WORKTREE = "pas dans le dossier mothra d'un worktree (espace de travail, dossier d'exécution ou autre dossier)"
FIN = "fin en cours (verrou de fin présent)"
OPENSPEC = "@fission-ai/openspec@2.0.0"


class AdmisDansUnWorktree(AvecDepot):
    def test_les_quatre_ecritures_nues(self):
        for commande in ("npm install", "npm i", "npm add", "npm update"):
            with self.subTest(commande=commande):
                self.assertEqual(self.lancer(commande), (0, ""))

    def test_paquets_a_version_exacte_et_options_bornees(self):
        for commande in ("npm install fastify@5.1.0", "npm i @fastify/cors@9.0.1", "npm add --save-exact fastify@5.1.0", "npm install -E -D typescript@5.6.3",
                         "npm install --save-dev vitest@2.1.4 --ignore-scripts", "npm install --package-lock-only", "npm install --no-audit --no-fund",
                         "npm update fastify", "npm update fastify @fastify/cors", "npm install fastify@5.1.0-rc.1"):
            with self.subTest(commande=commande):
                self.assertEqual(self.lancer(commande), (0, ""))

    def test_cd_absolu_et_cd_relatif(self):
        self.assertEqual(self.lancer(f"cd {self.mothra} && npm install", cwd=self.depot.repo), (0, ""))
        self.assertEqual(self.lancer(f"cd {self.mothra} && npm update fastify", cwd=None), (0, ""))
        self.assertEqual(self.lancer("cd mothra && npm install fastify@5.1.0", cwd=self.wt), (0, ""))

    def test_un_arbre_modifie_ou_un_paquet_different_de_origin_ne_bloque_pas(self):
        """Contrairement à npm ci : l'installation change package.json et package-lock.json ; seuls le dossier et la fin en cours comptent."""
        self.depot.ecrire(self.wt, "mothra/package.json", '{"name": "mothra", "scripts": {}, "dependencies": {"fastify": "5.1.0"}}\n')
        self.depot.ecrire(self.wt, "mothra/notes.txt", "non suivi\n")
        self.assertEqual(self.lancer("npm install"), (0, ""))
        self.assertEqual(self.lancer("npm update fastify"), (0, ""))

    def test_audit_sans_fix_reste_permis(self):
        self.assertEqual(self.lancer("npm audit"), (0, ""))
        self.assertEqual(self.lancer("npm audit --json"), (0, ""))


class RefusesHorsDuWorktree(AvecDepot):
    def refuse(self, commande, phrase, **options):
        code, erreur = self.lancer(commande, **options)
        self.assertEqual(code, 2, erreur)
        self.assertTrue(erreur.startswith(PREFIXE), erreur)
        self.assertIn(phrase, erreur)
        self.assertNotIn(str(self.depot.base), erreur)   # aucun chemin absolu, aucune commande
        return erreur

    def test_espace_de_travail_et_dossier_non_mothra(self):
        for commande in ("npm install", "npm i", "npm add", "npm update"):
            with self.subTest(commande=commande):
                self.refuse(commande, WORKTREE, cwd=self.depot.repo / "mothra")   # le worktree principal : l'espace de travail
                self.refuse(commande, WORKTREE, cwd=self.wt)                      # la racine du worktree, pas son dossier mothra
                self.refuse(commande, WORKTREE, cwd=self.mothra / "serveur")
                self.refuse(commande, WORKTREE, cwd=self.depot.base)

    def test_sans_dossier_courant_et_cd_hors_worktree(self):
        self.refuse("npm install", FORME, cwd=None)
        self.refuse(f"cd {self.depot.repo}/mothra && npm install", WORKTREE, cwd=self.mothra)
        self.refuse("cd mothra && npm install", FORME, cwd=None)

    def test_dossier_des_worktrees_different(self):
        self.refuse("npm install", WORKTREE, worktrees=self.depot.base / "autres-worktrees")

    def test_fin_de_branche_en_cours(self):
        self.depot.verrou_de_fin()
        self.refuse("npm install", FIN)
        self.refuse("npm update", FIN)

    def test_verrou_perime_refuse_dans_le_doute(self):
        self.depot.verrou_de_fin(vivant=False)
        self.refuse("npm install", FIN)


class RefusesParLaForme(AvecDepot):
    def refuse(self, commande, phrase=FORME, **options):
        code, erreur = self.lancer(commande, **options)
        self.assertEqual(code, 2, erreur)
        self.assertIn(phrase, erreur)
        return erreur

    def test_version_non_exacte_ou_absente_pour_un_ajout(self):
        for commande in ("npm install fastify", "npm i fastify@latest", "npm add fastify@^5.1.0", "npm install fastify@~5.1.0", "npm install fastify@5", "npm install fastify@5.1",
                         "npm install fastify@>=5", "npm install fastify@*", "npm install fastify@5.1.0 cors", "npm update fastify@latest", "npm update fastify@^5.0.0"):
            with self.subTest(commande=commande):
                self.refuse(commande)

    def test_sources_hors_registre(self):
        for commande in ("npm install github:x/y", "npm install git+https://exemple.invalid/x.git", "npm install ../autre", "npm install ./x.tgz", "npm install https://exemple.invalid/x.tgz",
                         "npm install npm:fastify@5.1.0", "npm install file:../x", "npm install x/y", "npm install FASTIFY@5.1.0"):
            with self.subTest(commande=commande):
                self.refuse(commande)

    def test_options_hors_liste(self):
        for commande in ("npm install -g", "npm install --global", "npm install --registry https://exemple.invalid", "npm install --prefix /tmp/x", "npm install --userconfig /tmp/x",
                         "npm install --script-shell /bin/sh", "npm install --force", "npm install --legacy-peer-deps", "npm install --workspaces",
                         "npm install --save-dev=false", "npm update --depth 9", "npm install --include=dev"):
            with self.subTest(commande=commande):
                code, _ = self.lancer(commande)
                self.assertEqual(code, 2)

    def test_alias_abreviations_et_camelcase_restent_refuses(self):
        for commande in ("npm isntall", "npm inst", "npm in", "npm up", "npm upgrade", "npm udpate", "npm upd", "npm unins", "npm uninstall fastify", "npm remove fastify",
                         "npm install-test", "npm install-ci-test", "npm cit", "npm it", "npm installTest", "npm instal"):
            with self.subTest(commande=commande):
                code, _ = self.lancer(commande)
                self.assertEqual(code, 2)

    def test_lanceurs_et_listes_restent_refuses(self):
        for commande in ("env npm install", "sudo npm install", "time npm install", "command npm install", "sh -c 'npm install'", "bash -c 'npm install'", "nohup npm install",
                         "npm install && npm update", "npm install; npm install", "npm install && npm publish", "npm install | cat", "npm install > /tmp/x", "cd mothra; npm install",
                         "npm install\nnpm update", "npm install # x", "FOO=1 npm install", "NODE_OPTIONS=--x npm install", "npm_config_registry=x npm install", "$(echo npm) install",
                         "npm install $(echo fastify@5.1.0)", "npm install fastify@5.1.0 && true", "xargs npm install", "fnm exec npm install", "uv run npm install"):
            with self.subTest(commande=commande):
                code, _ = self.lancer(commande)
                self.assertEqual(code, 2)

    def test_les_formes_que_les_regles_deny_refusaient_et_que_la_garde_seule_retient(self):
        for commande in ("npm publish", "npm publish --dry-run", "npm exec tsc", "npm x tsc", "npm audit fix", "npm audit fix --force", "npx tsc", "npx --yes create-vite x",
                         "npm ci --offline", "npm ci --ignore-scripts", "npm --prefix mothra ci", "npm uninstall fastify", "npm link", "npm version patch", "npm config set registry x"):
            with self.subTest(commande=commande):
                code, _ = self.lancer(commande)
                self.assertEqual(code, 2)

    def test_la_ligne_de_refus_ne_cite_ni_la_commande_ni_un_chemin(self):
        _, erreur = self.lancer("npm install fastify@secret-marqueur")
        self.assertNotIn("secret-marqueur", erreur)
        self.assertEqual(erreur.count("\n"), 1)


class InstallationGlobaleOpenspec(AvecDepot):
    """D10 : la seule installation globale admise ; elle ne dépend d'aucun dossier ni d'aucun dépôt."""

    def test_admise_de_n_importe_quel_dossier(self):
        for cwd in (self.mothra, self.depot.repo, self.depot.base, None):
            for commande in (f"npm install -g {OPENSPEC}",
                             "npm install -g @fission-ai/openspec@1.14.3", "npm install -g @fission-ai/openspec@2.0.0-beta.1"):
                with self.subTest(cwd=str(cwd), commande=commande):
                    self.assertEqual(self.lancer(commande, cwd=cwd), (0, ""))

    def test_admise_meme_sous_une_fin_en_cours(self):
        """Elle n'écrit rien dans un dépôt : le verrou de fin ne la concerne pas."""
        self.depot.verrou_de_fin()
        self.assertEqual(self.lancer(f"npm install -g {OPENSPEC}"), (0, ""))

    def test_version_absente_ou_non_exacte(self):
        for paquet in ("@fission-ai/openspec", "@fission-ai/openspec@latest", "@fission-ai/openspec@^2.0.0", "@fission-ai/openspec@2", "@fission-ai/openspec@2.0", "@fission-ai/openspec@>=2.0.0",
                       "@fission-ai/openspec@next", "@fission-ai/openspec@2.0.0+x y"):
            with self.subTest(paquet=paquet):
                code, erreur = self.lancer(f"npm install -g {paquet}")
                self.assertEqual(code, 2, erreur)

    def test_un_autre_paquet_ou_un_nom_voisin(self):
        for paquet in ("fastify@5.1.0", "@fission-ai/openspec-evil@2.0.0", "@fission-ai/other@2.0.0", "@other/openspec@2.0.0", "openspec@2.0.0", "@fission-ai/OpenSpec@2.0.0",
                       "@fission-ai/openspec@2.0.0@3.0.0", "@fission-ai/openspec/x@2.0.0"):
            with self.subTest(paquet=paquet):
                code, _ = self.lancer(f"npm install -g {paquet}")
                self.assertEqual(code, 2)

    def test_options_et_paquets_en_plus_ou_formes_voisines(self):
        for commande in (f"npm install -g {OPENSPEC} fastify@5.1.0", f"npm install -g {OPENSPEC} --registry https://exemple.invalid", f"npm install -g -g {OPENSPEC}",
                         f"npm install -g --global {OPENSPEC}", f"npm install -g --save-exact {OPENSPEC}", f"npm update -g {OPENSPEC}", "npm update -g", "npm install -g",
                         f"cd {self.mothra} && npm install -g {OPENSPEC}", f"sudo npm install -g {OPENSPEC}", f"env npm install -g {OPENSPEC}", f"npm isntall -g {OPENSPEC}",
                         f"npm install -g {OPENSPEC} && npm publish", f"npm install -g {OPENSPEC}; true", f"npm uninstall -g {OPENSPEC}", f"npm exec -g {OPENSPEC}",
                         f"npm install --prefix /tmp/x -g {OPENSPEC}", f"npm install -g {OPENSPEC} --ignore-scripts",
                         f"npm i -g {OPENSPEC}", f"npm add -g {OPENSPEC}", f"npm add --global {OPENSPEC}", f"npm install --global {OPENSPEC}", f"npm install {OPENSPEC} -g",
                         f"npm i --global {OPENSPEC}", f"npm install {OPENSPEC} --global"):
            with self.subTest(commande=commande):
                code, _ = self.lancer(commande)
                self.assertEqual(code, 2)

    def test_installation_non_globale_de_openspec_dans_l_espace_de_travail_refusee(self):
        code, erreur = self.lancer(f"npm install {OPENSPEC}", cwd=self.depot.repo / "mothra")
        self.assertEqual(code, 2)
        self.assertIn(WORKTREE, erreur)


class MessageEtJournal(AvecDepot):
    def test_le_message_est_celui_du_module_et_ne_nomme_que_des_phrases_fixes(self):
        code, erreur = self.lancer("npm install", cwd=self.depot.repo / "mothra")
        self.assertEqual((code, erreur.rstrip("\n")), (2, npm_ci_conditions.message_installation([("worktree", None)])))

    def test_une_verification_qui_echoue_refuse(self):
        import unittest.mock
        with unittest.mock.patch.object(npm_ci_conditions, "echecs_installation", side_effect=SystemExit(0)):
            code, erreur = self.lancer("npm install")
        self.assertEqual(code, 2)
        self.assertIn("vérification impossible", erreur)

    def test_la_cause_du_journal_est_celle_des_refus_npm(self):
        causes = []
        import contextlib
        import io
        import json
        entree = json.dumps({"tool_name": "Bash", "tool_input": {"command": "npm install"}, "cwd": str(self.depot.repo / "mothra")})
        from aide_npm_ci import npm_guard
        with contextlib.redirect_stderr(io.StringIO()):
            code = npm_guard.main([], entree, worktrees=self.depot.worktrees, journaliser=causes.append)
        self.assertEqual((code, causes), (2, ["npm-commande"]))


class PureFonctions(unittest.TestCase):
    def test_forme_installation(self):
        f = npm_ci_conditions.forme_installation
        self.assertEqual(f("npm install", "/x/mothra"), ("mothra", "/x/mothra"))
        self.assertIsNone(f("npm install", None))
        self.assertIsNone(f("npm install", "relatif"))
        self.assertEqual(f(f"npm install -g {OPENSPEC}", None), ("global", None))
        self.assertIsNone(f("npm ci", "/x/mothra"))
        self.assertIsNone(f("npm", "/x/mothra"))
        self.assertIsNone(f("", "/x/mothra"))
        self.assertIsNone(f(None, "/x/mothra"))
        self.assertIsNone(f("cd /x/mothra && npm install\n", "/x/mothra"))


if __name__ == "__main__":
    unittest.main()
