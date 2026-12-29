"""
Change migrer-enveloppe, corrections du tour 3 d'Argus, point N13. Ecrit AVANT le code.

Un seul contrat de nom : le convertisseur --role-lecture, quand --sortie designe un DOSSIER (chemin terminant par "/"), y ecrit <nom de la migration sans .sql>.md,
le fichier exact que lit migrer.sh (dossier_revue_role/<court_nom>.md). Bout en bout : revue complete d'Argus -> convertisseur -> migrer.sh admet la migration du role.

    uv run python tests/outils_figes/test_enveloppe_migrer_convertisseur.py
Remplace : l'ecriture a la main de la revue du role. Retrait : avec l'enveloppe migrer.sh.
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "revue_vers_json"))
import test_enveloppe_migrer as banc  # noqa: E402
from aide_revue import AvecDepot, OUTIL  # noqa: E402


class ConvertisseurVersMigrer(banc.BancCorrections):
    NOM = "0058_releve_ro_role.sql"

    def test_le_fichier_ecrit_par_le_convertisseur_est_celui_que_lit_migrer_sh(self):
        sql = (banc.RACINE / "db" / "migrations" / "0057_releve_ro_role.sql").read_text(encoding="utf-8")
        self.migration(self.NOM, sql)
        self.ecrire(self.aux / "droits-role.txt", "public.schema_migrations\n")
        self.ecrire(self.aux / "empreintes.txt", "A\nA\n")
        self.ecrire(self.aux / "role-absent-avant.txt", "")  # le banc repond « non » a role-existe : cas nominal, role pas encore cree
        m = re.search(r'^dossier_revue_role="\$donnees/([^"]+)"', (banc.SOURCE / banc.ENVELOPPE).read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(m)
        dossier = self.donnees / m.group(1)
        depot = self.aux / "depot-revue"
        depot.mkdir()
        env = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}
        git = lambda *a: subprocess.run(["git", "-c", "user.name=S", "-c", "user.email=s@example.invalid", "-c", "commit.gpgsign=false", *a], cwd=str(depot), env=env, capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q")
        (depot / "a.txt").write_text("un\n")
        git("add", "a.txt")
        git("commit", "-q", "-m", "un")
        commit, arbre = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
        revue = self.aux / "revue-argus.md"
        revue.write_text(f"revue : forme=complete ; modele=opus ; sommet={commit} ; verdict=passe ; bloquants=0\nRien a signaler.\n", encoding="utf-8")
        migration = self.epinglee / "db" / "migrations" / self.NOM
        if not migration.exists():
            migration = next(p for p in self.epinglee.rglob(self.NOM))
        r = subprocess.run([sys.executable, "-I", str(OUTIL), str(revue), arbre, "--role-lecture", "pmzilla_releve_ro", "--migration", str(migration),
                            "--relations", "public.schema_migrations", "--sortie", str(dossier) + "/", "--repo", str(depot)], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([p.name for p in dossier.iterdir()], [self.NOM[:-4] + ".md"])
        res = self.va()
        self.assertEqual(res.returncode, 0, self.sorties(res))


if __name__ == "__main__":
    unittest.main()
