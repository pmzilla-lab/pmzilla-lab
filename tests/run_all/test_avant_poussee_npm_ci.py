"""
test-strategy-run-prerequisites, tâche 1.4 (design D4, scénarios npm ci dans les bornes décidées par l'auteur, H-3 du 20/12 18:45) : le lancement avant poussée reconstruit
node_modules par « npm ci --no-audit --no-fund », seule commande npm du lancement, et seulement si le dossier n'a pas de npm-shrinkwrap.json et si package.json,
package-lock.json et .npmrc sont ceux d'origin/main ; sinon code 7 en secondes, avec la cause, sans appel à npm.

    python3 -m unittest discover -s tests/run_all -p 'test_avant_poussee_npm_ci.py' -v

Doublures seulement (voir test_avant_poussee_prerequis.py, dont la fixture est reprise) : worktree lié d'un dépôt Git jetable dont origin/main est posé sur la tête de la
branche (les fichiers de paquet sont donc identiques), uv, fnm, node, npm et tools/ci_local.sh doublés. La doublure de npm ci écrit le verrou caché que lit
npm_lock_check.py. Jamais un vrai npm, jamais le vrai réseau, jamais le vrai dossier de données.
"""
import json
import re
import subprocess
import time
import unittest

import test_avant_poussee_prerequis as base
from aide_avant_poussee import RACINE_DEPOT

DOSSIER = base.DOSSIER
P = base.P
FIN = base.FIN
COMMANDE = "npm ci --no-audit --no-fund"
CACHE = {"lockfileVersion": 3, "packages": {k: v for k, v in base.VERROU["packages"].items() if k}}
# npm doublé : note ses arguments ; « ci » réussit en écrivant le verrou caché (ou échoue, ou dort) selon les marques de l'état ; « ci » note aussi les variables npm_config_*.
FAUX_NPM_CI = """#!/bin/bash
E="$FAUX_ETAT"
echo "args=$*" >> "$E/npm.log"
if [ "$1" = ci ]; then
  touch "$E/marque_npm_ci"
  env | grep '^npm_config_' >> "$E/npm_config.log"
  if [ -f "$E/npm_ci_echec" ]; then
    echo "npm ERR! simulé : réseau absent"
    exit "$(cat "$E/npm_ci_echec")"
  fi
  mkdir -p node_modules/a
  echo '{}' > node_modules/a/package.json
  printf '%s' '""" + json.dumps(CACHE) + """' > node_modules/.package-lock.json
  exit 0
fi
printf 'TAP version 13\\nok 1 - alpha\\n1..1\\n# tests 1\\n# pass 1\\n# fail 0\\n# cancelled 0\\n# skipped 0\\n# todo 0\\n'
exit 0
"""


class NpmCi(base.Prerequis):
    def setUp(self):
        super().setUp()
        (self.base / "bin" / "npm").write_text(FAUX_NPM_CI)
        (self.base / "bin" / "npm").chmod(0o755)
        # origin/main sur la tête de la branche : package.json, package-lock.json et .npmrc identiques, rien de non commité
        self.ecrire(f"{DOSSIER}/package.json", '{"name": "mothra"}\n')
        self.valider("package.json du dossier npm")
        self.aligner_origin()
        self.installer_modules("absent")

    def aligner_origin(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def appels_npm(self):
        return self.appels("npm.log")

    def octets_paquet(self):
        return {nom: (self.racine / DOSSIER / nom).read_bytes() for nom in ("package.json", "package-lock.json")}

    def refus_rapide(self, cause):
        """Code 7 en moins de 10 secondes, la ligne de cause exacte, la clôture, aucun appel à npm, aucune suite, aucun relevé."""
        debut = time.monotonic()
        resultat = self.lancer_prerequis()
        self.assertLess(time.monotonic() - debut, 10, "échec en secondes")
        self.verifier_echec(resultat, P + "node_modules non reconstruit", exact=P + "node_modules non reconstruit : conditions de npm ci non remplies : " + cause)
        self.assertEqual(self.appels_npm(), [], "npm jamais appelé")
        self.assertFalse(self.marque("marque_npm_ci"))


class Reconstruction(NpmCi):
    def test_node_modules_absent_reconstruit(self):
        resultat = self.lancer_prerequis(npm_config_registry="http://exemple.invalide", npm_config_ignore_scripts="false")
        lignes = resultat.stdout.splitlines()
        absent = P + f"node_modules absent (node_modules absent ou différent du verrou : {DOSSIER}) : reconstruction : {COMMANDE}"
        self.assertIn(absent, lignes, resultat.stdout)
        i = lignes.index(absent)
        self.assertRegex(lignes[i + 1], "^" + re.escape(P + "node_modules reconstruit en ") + r"\d+ s$", resultat.stdout)
        self.assertEqual([l for l in self.appels_npm() if l.startswith("args=ci")], [f"args={COMMANDE[4:]}"])
        self.assertEqual(self.appels("npm_config.log"), [], "aucune variable npm_config_* du lanceur transmise à npm ci")
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= self.suites_lancees(), "le lancement va jusqu'aux gardes : " + resultat.stdout)
        self.assertEqual(self.git("status", "--porcelain"), "", "node_modules est ignoré : l'arbre reste propre pour le relevé")

    def test_npm_ci_est_la_seule_commande_npm(self):
        avant = self.octets_paquet()
        resultat = self.lancer_prerequis()
        self.assertNotEqual(resultat.returncode, 7, resultat.stdout)
        appels = [l for l in self.appels_npm() if l.startswith("args=")]
        self.assertEqual([l for l in appels if l != "args=test"], [f"args={COMMANDE[4:]}"], "ni install, ni update, ni ajout de paquet : seulement ci")
        self.assertEqual(sum(1 for l in appels if l.startswith("args=ci")), 1, "npm ci appelé exactement une fois")
        self.assertEqual(self.octets_paquet(), avant, "package.json et package-lock.json identiques avant et après")

    def test_npm_ci_en_echec(self):
        (self.etat / "npm_ci_echec").write_text("1")
        resultat = self.lancer_prerequis()
        self.verifier_echec(resultat, P + "node_modules non reconstruit", exact=P + "node_modules non reconstruit : npm ci en échec (code 1)",
                            sortie_commande=("npm ERR! simulé : réseau absent",))
        self.assertTrue(self.marque("marque_npm_ci"))


class ConditionsNonRemplies(NpmCi):
    def test_npm_shrinkwrap_present_refuse(self):
        self.ecrire(f"{DOSSIER}/npm-shrinkwrap.json", json.dumps(base.VERROU))
        self.valider("un npm-shrinkwrap.json")
        self.aligner_origin()   # package.json, package-lock.json et .npmrc identiques à origin/main : seul le shrinkwrap reste
        self.refus_rapide(f"npm-shrinkwrap.json présent : {DOSSIER}/npm-shrinkwrap.json")

    def test_package_json_different_de_origin_main(self):
        self.ecrire(f"{DOSSIER}/package.json", '{"name": "mothra", "dependencies": {"b": "1.0.0"}}\n')
        self.valider("package.json modifié par la branche")
        self.refus_rapide(f"package.json différent de origin/main : {DOSSIER}/package.json")

    def test_npmrc_different_de_origin_main(self):
        self.ecrire(f"{DOSSIER}/.npmrc", "registry=http://exemple.invalide/\n")
        self.valider(".npmrc ajouté par la branche")
        self.refus_rapide(f".npmrc absent de origin/main ou différent : {DOSSIER}/.npmrc")


class LancementComplet(NpmCi):
    def test_lancement_complet_ne_reconstruit_pas_node_modules(self):
        reglages = {"RUN_ALL_ROOT": str(self.racine), "RUN_ALL_SUITES_NPM": f"{DOSSIER}:{DOSSIER}", "FAUX_ETAT": str(self.etat), "FAUX_INTERP": str(self.interp),
                    "FNM_DIR": str(self.fnm_dir), "TMPDIR": str(self.tmp), "RUN_ALL_WORKTREES": str(self.worktrees),
                    "PATH": f"{self.base / 'bin'}:/usr/bin:/bin:/usr/sbin:/sbin"}
        resultat = self.lancer(session=None, **reglages)
        self.assertEqual(resultat.returncode, 7, resultat.stdout + resultat.stderr)
        self.assertIn(f"run_all : dépendances npm à mettre en conformité avant un lancement complet (node_modules absent ou différent du verrou : {DOSSIER})",
                      resultat.stdout.splitlines(), resultat.stdout)
        self.assertIn(f"run_all : lancer : cd {self.racine}/{DOSSIER} && npm ci", resultat.stdout.replace(str(self.racine.resolve()), str(self.racine)), resultat.stdout)
        self.assertEqual(self.appels_npm(), [], "npm jamais appelé")
        self.assertNotIn("prérequis node_modules", resultat.stdout)


class GardeNpmInchangee(unittest.TestCase):
    def test_npm_ci_conditions_identique_a_origin_main(self):
        # R-20261221-20 retire le crochet npm et remplace la borne de R-20261220-145 pour tools/npm_guard.py seul (décision de l'auteur 21/12 13:41)
        for reference in ("origin/main", "main"):
            if subprocess.run(["git", "rev-parse", "--verify", "-q", reference + "^{commit}"], cwd=RACINE_DEPOT, capture_output=True).returncode == 0:
                break
        else:
            self.fail("ni origin/main ni main lisibles : la comparaison de la garde npm est impossible")
        sortie = subprocess.run(["git", "diff", reference, "--", "tools/npm_ci_conditions.py"], cwd=RACINE_DEPOT, capture_output=True, text=True)
        self.assertEqual(sortie.returncode, 0, sortie.stderr)
        self.assertEqual(sortie.stdout, "", "tools/npm_ci_conditions.py ne change pas (décision de l'auteur du 20/12 18:45)")


if __name__ == "__main__":
    unittest.main()
