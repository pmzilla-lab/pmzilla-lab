"""
Contrôle des dépendances npm de Mothra avant les suites du script de la base jetable (change fix-dbtest-npm-ci) : le script copié dans une
racine temporaire hors de tout dépôt Git, avec un faux docker, un faux npm et un faux lanceur de suites ; ni Docker, ni réseau, ni vrai npm.

    bash tests/run_all.sh dbtest_npm

Cas : verrou caché à jour (npm non lancé), absent ou plus ancien que le verrou (npm ci lancé dans mothra/ sous la forme admise, puis recontrôle),
conditions de la garde non remplies (arrêt code 2 avant tout conteneur, commande exacte dite, npm non lancé), npm ci en échec ou sans effet
(arrêt code 2 avant toute suite), suite sans npm (aucun contrôle), racine sans mothra/package-lock.json (aucun contrôle), conditions réelles
du module de la garde hors d'un worktree (refus).
"""
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]

FAUX_DOCKER = """#!/bin/bash
echo "docker $*" >> "$FX/docker.log"
case "${1:-}" in
  exec) [ "${2:-}" = -i ] && cat >/dev/null ;;   # comme le vrai docker : l'entrée est lue, sinon l'écrivain du tuyau reçoit SIGPIPE (pipefail)
  ps) exit 0 ;;
  run) echo id-nouveau; exit 0 ;;
esac
exit 0
"""
FAUX_NPM = """#!/bin/bash
echo "npm $* pwd=$(pwd -P)" >> "$FX/npm.log"
[ "${FAUX_NPM_ECHEC:-0}" = "1" ] && exit 1
[ "${FAUX_NPM_SANS_EFFET:-0}" = "1" ] && exit 0
mkdir -p node_modules && : > node_modules/.package-lock.json
exit 0
"""
FAUX_LANCEUR = """#!/bin/bash
echo "suite=$1" >> "$FX/suites"
exit 0
"""
CONDITIONS_OK = "#!/bin/bash\nexit 0\n"
CONDITIONS_REFUSEES = "#!/bin/bash\necho 'garde npm : npm ci refusé : arbre non propre'\nexit 1\n"


def ecrire(chemin: Path, texte: str, executable: bool = False) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    if executable:
        chemin.chmod(chemin.stat().st_mode | stat.S_IXUSR)


class DbtestNpm(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dbtest-npm-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.racine = self.tmp / "racine"
        self.fx = self.tmp / "fx"
        self.fx.mkdir()
        for nom in ("dbtest.sh", "e2e_steps.sh", "lab_paths.sh", "npm_ci_conditions.py"):
            (self.racine / "tools").mkdir(parents=True, exist_ok=True)
            shutil.copy(RACINE / "tools" / nom, self.racine / "tools" / nom)
        shutil.copy(RACINE / "docker-compose.yml", self.racine / "docker-compose.yml")
        ecrire(self.racine / "tests" / "run_all.sh", "#!/bin/bash\nSUITES_NPM=(mothra:mothra)\n")
        (self.racine / "tests" / "flow_store").mkdir(parents=True)
        ecrire(self.racine / "mothra" / "package-lock.json", "{}\n")
        self.bin = self.tmp / "bin"
        ecrire(self.bin / "docker", FAUX_DOCKER, True)
        ecrire(self.bin / "npm", FAUX_NPM, True)
        ecrire(self.tmp / "run_all_faux.sh", FAUX_LANCEUR, True)
        self.conditions = self.tmp / "conditions.sh"

    def lance(self, *arguments, conditions=None, extra=None):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("DBTEST_", "PMZILLA_LAB_DB_", "MOTHRA_")) and k not in ("FINISH_LOCK_TOKEN", "CDPATH")}
        env.update({"PATH": f"{self.bin}:{env.get('PATH', '')}", "FX": str(self.fx), "GIT_CEILING_DIRECTORIES": str(self.tmp),
                    "DBTEST_RUN_ALL": str(self.tmp / "run_all_faux.sh"), "DBTEST_ATTENTE": "1", "DBTEST_SONDE": "/usr/bin/true"})
        if conditions is not None:
            ecrire(self.conditions, conditions, True)
            env["DBTEST_NPM_CONDITIONS"] = str(self.conditions)
        env.update(extra or {})
        r = subprocess.run(["/bin/bash", str(self.racine / "tools" / "dbtest.sh"), *arguments], capture_output=True, text=True, env=env,
                           stdin=subprocess.DEVNULL, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def journal(self, nom: str) -> list:
        f = self.fx / nom
        return f.read_text(encoding="utf-8").splitlines() if f.exists() else []

    def verrou_cache(self, plus_ancien: bool = False):
        cache = self.racine / "mothra" / "node_modules" / ".package-lock.json"
        ecrire(cache, "{}\n")
        verrou = self.racine / "mothra" / "package-lock.json"
        t = verrou.stat().st_mtime
        os.utime(cache, (t - 100, t - 100) if plus_ancien else (t + 100, t + 100))

    def test_verrou_cache_a_jour_npm_non_lance(self):
        self.verrou_cache()
        code, sortie = self.lance("mothra", conditions=CONDITIONS_REFUSEES)
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal("npm.log"), [])
        self.assertEqual(self.journal("suites"), ["suite=mothra"])

    def test_verrou_cache_absent_npm_ci_lance_dans_mothra_puis_la_suite(self):
        code, sortie = self.lance("mothra", conditions=CONDITIONS_OK)
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal("npm.log"), [f"npm ci pwd={self.racine / 'mothra'}"])
        self.assertIn(f"cd {self.racine}/mothra && npm ci", sortie)
        self.assertEqual(self.journal("suites"), ["suite=mothra"])

    def test_verrou_cache_plus_ancien_que_le_verrou_npm_ci_lance(self):
        self.verrou_cache(plus_ancien=True)
        code, sortie = self.lance("mothra", conditions=CONDITIONS_OK)
        self.assertEqual(code, 0, sortie)
        self.assertEqual(len(self.journal("npm.log")), 1)

    def test_avec_e2e_le_controle_a_lieu_aussi(self):
        code, sortie = self.lance("--e2e", conditions=CONDITIONS_REFUSEES, extra={"DBTEST_E2E_PASSE": "/usr/bin/true"})
        self.assertEqual(code, 2, sortie)
        self.assertEqual(self.journal("npm.log"), [])

    def test_conditions_refusees_arret_avant_tout_conteneur_avec_la_commande_exacte(self):
        code, sortie = self.lance("mothra", conditions=CONDITIONS_REFUSEES)
        self.assertEqual(code, 2, sortie)
        self.assertIn("garde npm : npm ci refusé : arbre non propre", sortie)
        self.assertIn(f"dbtest : lancer : cd {self.racine}/mothra && npm ci", sortie)
        self.assertEqual(self.journal("npm.log"), [])
        self.assertEqual(self.journal("suites"), [])
        self.assertFalse([l for l in self.journal("docker.log") if l.startswith("docker run")])

    def test_npm_ci_en_echec_arret_avant_toute_suite(self):
        code, sortie = self.lance("mothra", conditions=CONDITIONS_OK, extra={"FAUX_NPM_ECHEC": "1"})
        self.assertEqual(code, 2, sortie)
        self.assertIn("npm ci en échec", sortie)
        self.assertEqual(self.journal("suites"), [])
        self.assertFalse([l for l in self.journal("docker.log") if l.startswith("docker run")])

    def test_npm_ci_sans_effet_arret_avant_toute_suite(self):
        code, sortie = self.lance("mothra", conditions=CONDITIONS_OK, extra={"FAUX_NPM_SANS_EFFET": "1"})
        self.assertEqual(code, 2, sortie)
        self.assertIn("après npm ci", sortie)
        self.assertEqual(self.journal("suites"), [])

    def test_suite_sans_npm_aucun_controle(self):
        code, sortie = self.lance("flow_store", conditions=CONDITIONS_REFUSEES)
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal("npm.log"), [])
        self.assertEqual(self.journal("suites"), ["suite=flow_store"])

    def test_sans_verrou_dans_la_racine_aucun_controle(self):
        (self.racine / "mothra" / "package-lock.json").unlink()
        code, sortie = self.lance("mothra", conditions=CONDITIONS_REFUSEES)
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.journal("npm.log"), [])

    def test_conditions_reelles_hors_d_un_worktree_refusees(self):
        code, sortie = self.lance("mothra")
        self.assertEqual(code, 2, sortie)
        self.assertIn("npm ci non lancé", sortie)
        self.assertIn(f"cd {self.racine}/mothra && npm ci", sortie)
        self.assertEqual(self.journal("npm.log"), [])
        self.assertEqual(self.journal("suites"), [])


if __name__ == "__main__":
    unittest.main()
