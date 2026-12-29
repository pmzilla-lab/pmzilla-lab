"""
Tests de tools/sauvegarde_sanctum.sh : copie datée, refus d'écraser, rotation, sauvegarde du 2026-10-07 conservée.

    uv run python -m unittest discover -s tests/sauvegarde_sanctum -v

Faux sanctum et faux dossier de sauvegardes dans un dossier temporaire (variables SANCTUM_SOURCE, SANCTUM_SAUVEGARDES,
SANCTUM_DATE) : le vrai sanctum n'est jamais lu ni copié.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "sauvegarde_sanctum.sh"
SECRET = "contenu-du-vecu-a-ne-jamais-afficher"


class Sauvegarde(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.source = base / "memory"
        (self.source / "pmzilla-delivery-bmad" / "sessions").mkdir(parents=True)
        (self.source / "pmzilla-delivery-bmad" / "MEMORY.md").write_text(SECRET, encoding="utf-8")
        (self.source / "pmzilla-delivery-bmad" / "sessions" / "s.md").write_text(SECRET, encoding="utf-8")
        (self.source / "pmzilla-scaling-bmad").mkdir()
        (self.source / "pmzilla-scaling-bmad" / "MEMORY.md").write_text(SECRET, encoding="utf-8")
        self.dest = base / "sauvegardes"

    def tearDown(self):
        self.temp.cleanup()

    def lancer(self, date: str, garder: str = "6", source: Path | None = None):
        env = {**os.environ, "SANCTUM_SOURCE": str(source or self.source), "SANCTUM_SAUVEGARDES": str(self.dest),
               "SANCTUM_DATE": date, "SANCTUM_GARDER": garder}
        return subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env)

    def dossiers(self) -> list[str]:
        return sorted(p.name for p in self.dest.iterdir()) if self.dest.exists() else []

    def test_copie_datee_avec_le_nombre_de_fichiers(self):
        fait = self.lancer("2026-11-01")
        self.assertEqual(fait.returncode, 0, fait.stderr)
        self.assertIn("bmad-memory-2026-11-01 (3 fichiers)", fait.stdout)
        copie = self.dest / "bmad-memory-2026-11-01"
        self.assertEqual((copie / "pmzilla-delivery-bmad" / "MEMORY.md").read_text(encoding="utf-8"), SECRET)
        self.assertTrue((copie / "pmzilla-delivery-bmad" / "sessions" / "s.md").is_file())

    def test_n_affiche_jamais_le_contenu(self):
        fait = self.lancer("2026-11-01")
        self.assertNotIn(SECRET, fait.stdout + fait.stderr)

    def test_refuse_d_ecraser_la_sauvegarde_du_jour(self):
        self.lancer("2026-11-01")
        (self.source / "pmzilla-scaling-bmad" / "MEMORY.md").write_text("nouveau", encoding="utf-8")
        fait = self.lancer("2026-11-01")
        self.assertEqual(fait.returncode, 0)
        self.assertIn("La sauvegarde du jour existe déjà", fait.stdout)
        copie = self.dest / "bmad-memory-2026-11-01" / "pmzilla-scaling-bmad" / "MEMORY.md"
        self.assertEqual(copie.read_text(encoding="utf-8"), SECRET)       # l'ancienne copie est intacte

    def test_rotation_garde_les_plus_recentes_et_affiche_ce_qu_elle_supprime(self):
        for jour in range(1, 9):                                           # 8 sauvegardes, 6 gardées
            fait = self.lancer(f"2026-11-0{jour}")
            self.assertEqual(fait.returncode, 0, fait.stderr)
        self.assertEqual(self.dossiers(), [f"bmad-memory-2026-11-0{j}" for j in range(3, 9)])
        self.assertIn("Supprimée : ", fait.stdout)

    def test_la_sortie_nomme_ce_qui_est_supprime(self):
        for jour in range(1, 7):
            self.lancer(f"2026-11-0{jour}")
        fait = self.lancer("2026-11-07")
        self.assertIn(f"Supprimée : {self.dest}/bmad-memory-2026-11-01 (3 fichiers)", fait.stdout)
        self.assertEqual(fait.stdout.count("Supprimée"), 1)             # une seule : les 6 plus récentes restent

    def test_la_sauvegarde_du_2026_10_07_n_est_jamais_supprimee(self):
        ancienne = self.dest / "bmad-memory-2026-10-07"
        (ancienne / "pmzilla-delivery-bmad").mkdir(parents=True)
        (ancienne / "pmzilla-delivery-bmad" / "MEMORY.md").write_text("ancien", encoding="utf-8")
        for jour in range(1, 9):
            self.lancer(f"2026-11-0{jour}")
        self.assertIn("bmad-memory-2026-10-07", self.dossiers())
        self.assertEqual((ancienne / "pmzilla-delivery-bmad" / "MEMORY.md").read_text(encoding="utf-8"), "ancien")
        # la protégée s'ajoute aux 6 plus récentes (elle est la plus ancienne : sans protection, elle serait supprimée)
        self.assertEqual(self.dossiers(), ["bmad-memory-2026-10-07"] + [f"bmad-memory-2026-11-0{j}" for j in range(3, 9)])

    def test_les_autres_dossiers_du_dossier_des_sauvegardes_ne_sont_pas_touches(self):
        autre = self.dest / "autre-chose"
        autre.mkdir(parents=True)
        (autre / "f.txt").write_text("x", encoding="utf-8")
        for jour in range(1, 9):
            self.lancer(f"2026-11-0{jour}")
        self.assertTrue((autre / "f.txt").is_file())

    def test_source_absente_ou_vide(self):
        fait = self.lancer("2026-11-01", source=Path(self.temp.name) / "absent")
        self.assertEqual(fait.returncode, 2)
        self.assertIn("Sanctum introuvable ou vide", fait.stdout)
        self.assertEqual(self.dossiers(), [])

    def test_date_invalide(self):
        fait = self.lancer("hier")
        self.assertEqual(fait.returncode, 2)
        self.assertEqual(self.dossiers(), [])

    def test_deuxieme_sauvegarde_du_meme_jour_avec_une_etiquette(self):
        self.lancer("2026-11-01")
        fait = self.lancer("2026-11-01-lot6")
        self.assertEqual(fait.returncode, 0, fait.stderr)
        self.assertEqual(self.dossiers(), ["bmad-memory-2026-11-01", "bmad-memory-2026-11-01-lot6"])
        self.assertEqual(self.lancer("2026-11-01-lot6").returncode, 0)        # jamais d'écrasement non plus

    def test_une_sauvegarde_etiquetee_n_est_ni_comptee_ni_supprimee_par_la_rotation(self):
        self.lancer("2026-11-01-lot6")
        for jour in ("2026-11-02", "2026-11-03", "2026-11-04"):
            self.lancer(jour, garder="2")
        self.assertEqual(self.dossiers(), ["bmad-memory-2026-11-01-lot6", "bmad-memory-2026-11-03", "bmad-memory-2026-11-04"])

    def test_etiquette_invalide(self):
        for date in ("2026-11-01-", "2026-11-01-A B", "2026-11-01-../x"):
            self.assertEqual(self.lancer(date).returncode, 2, date)
        self.assertEqual(self.dossiers(), [])


class SauvegardeQuotidienne(unittest.TestCase):
    """Change guard-sanctum-backup : nom temporaire, rétention, sanctum trouvé depuis tout dossier de code. Sanctum fictif seulement."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.maison = self.base / "maison"
        self.maison.mkdir()
        self.source = self.base / "memory"
        self._sanctum(self.source)
        self.dest = self.base / "sauvegardes"
        self.bin = self.base / "bin"
        self.bin.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def _sanctum(dossier: Path):
        (dossier / "a" / "sessions").mkdir(parents=True)
        (dossier / "a" / "vecu-secret.md").write_text(SECRET, encoding="utf-8")
        (dossier / "a" / "sessions" / "s.md").write_text(SECRET, encoding="utf-8")
        (dossier / "b.md").write_text(SECRET, encoding="utf-8")

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SANCTUM_", "PMZILLA_LAB_", "DB_BACKUP_"))}
        env.update({"HOME": str(self.maison), "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}"})
        env.update(extra)
        return env

    def lancer(self, date="2026-03-10", **extra):
        env = self.env(SANCTUM_SOURCE=str(self.source), SANCTUM_SAUVEGARDES=str(self.dest), SANCTUM_DATE=date)
        env.update(extra)
        return subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env, timeout=60)

    def dossiers(self, dest=None):
        dest = dest or self.dest
        return sorted(p.name for p in dest.iterdir()) if dest.exists() else []

    def fichiers(self, dossier: Path):
        return sorted(str(p.relative_to(dossier)) for p in dossier.rglob("*") if p.is_file())

    def ancienne(self, jour):
        dossier = self.dest / f"bmad-memory-{jour}"
        dossier.mkdir(parents=True)
        (dossier / "ancien.md").write_text("ancien", encoding="utf-8")
        return dossier

    def faux_cp(self, corps):
        chemin = self.bin / "cp"
        chemin.write_text("#!/bin/bash\n" + corps, encoding="utf-8")
        chemin.chmod(0o755)

    def test_meme_defaut_de_retention_que_la_base(self):
        for jour in range(1, 16):
            self.assertEqual(self.lancer(f"2026-02-{jour:02d}").returncode, 0)
        self.assertEqual(self.dossiers(), [f"bmad-memory-2026-02-{j:02d}" for j in range(2, 16)])   # 14, comme la base
        base = (SCRIPT.parent / "db_backup.sh").read_text(encoding="utf-8")
        self.assertIn("DB_BACKUP_GARDER:-14}", base)
        self.assertIn("SANCTUM_GARDER:-14}", SCRIPT.read_text(encoding="utf-8"))

    def test_retention_invalide_refusee_sans_rien_creer_ni_supprimer(self):
        self.ancienne("2026-03-08")
        self.ancienne("2026-03-09")
        for valeur in ("0", "-1", "abc"):
            fait = self.lancer(SANCTUM_GARDER=valeur)
            self.assertEqual(fait.returncode, 2, valeur)
            self.assertIn(f"SANCTUM_GARDER invalide : {valeur}", fait.stdout)
            self.assertEqual(self.dossiers(), ["bmad-memory-2026-03-08", "bmad-memory-2026-03-09"], valeur)

    def test_etiquetee_deja_presente_code_0(self):
        self.assertEqual(self.lancer("2026-03-10-lot6").returncode, 0)
        (self.source / "b.md").write_text("nouveau", encoding="utf-8")
        fait = self.lancer("2026-03-10-lot6")
        self.assertEqual(fait.returncode, 0)
        self.assertIn("La sauvegarde du jour existe déjà", fait.stdout)
        self.assertEqual((self.dest / "bmad-memory-2026-03-10-lot6" / "b.md").read_text(encoding="utf-8"), SECRET)

    def test_sanctum_sans_fichier(self):
        vide = self.base / "vide"
        (vide / "sous").mkdir(parents=True)
        fait = self.lancer(SANCTUM_SOURCE=str(vide))
        self.assertEqual(fait.returncode, 2)
        self.assertIn("Sanctum introuvable ou vide", fait.stdout)
        self.assertEqual(self.dossiers(), [])

    def test_copie_refusee(self):
        self.ancienne("2026-03-09")
        self.faux_cp('dest="${@: -1}"; mkdir -p "$dest"; echo "cp: vecu-secret.md: Permission denied" >&2; exit 1\n')
        fait = self.lancer(SANCTUM_GARDER="1")
        self.assertEqual(fait.returncode, 2)
        self.assertIn("Copie échouée", fait.stdout)
        self.assertNotIn("vecu-secret", fait.stdout + fait.stderr)
        self.assertEqual(self.dossiers(), ["bmad-memory-2026-03-09"])

    def test_copie_incomplete_puis_nouvel_essai(self):
        self.ancienne("2026-03-09")
        self.faux_cp('/bin/cp "$@" || exit 1\ndest="${@: -1}"; find "$dest" -name s.md -type f -delete\n')
        fait = self.lancer(SANCTUM_GARDER="1")
        self.assertEqual(fait.returncode, 2)
        self.assertIn("Copie incomplète : 2 fichiers sur 3", fait.stdout)
        self.assertEqual(self.dossiers(), ["bmad-memory-2026-03-09"])   # ni nom du jour ni dossier temporaire
        self.assertEqual(self.fichiers(self.dest / "bmad-memory-2026-03-09"), ["ancien.md"])
        (self.bin / "cp").unlink()
        fait = self.lancer()
        self.assertEqual(fait.returncode, 0, fait.stdout)
        self.assertEqual(len(self.fichiers(self.dest / "bmad-memory-2026-03-10")), 3)

    def test_le_nom_date_n_apparait_qu_une_fois_la_copie_verifiee(self):
        vu = self.base / "vu"
        self.faux_cp(f'/bin/cp "$@" || exit 1\nls -A "{self.dest}" > "{vu}"\n')
        self.assertEqual(self.lancer().returncode, 0)
        pendant = vu.read_text(encoding="utf-8").split()
        self.assertNotIn("bmad-memory-2026-03-10", pendant)
        self.assertEqual(len(pendant), 1)
        self.assertTrue(pendant[0].startswith(".partiel-bmad-memory-2026-03-10."), pendant)

    def test_dossier_temporaire_d_un_passage_interrompu_retire(self):
        mort = subprocess.Popen(["true"])
        mort.wait()
        reste = self.dest / f".partiel-bmad-memory-2026-03-09.{mort.pid}"
        reste.mkdir(parents=True)
        (reste / "x.md").write_text("x", encoding="utf-8")
        fait = self.lancer()
        self.assertEqual(fait.returncode, 0, fait.stdout)
        self.assertEqual(self.dossiers(), ["bmad-memory-2026-03-10"])
        self.assertEqual(len(self.fichiers(self.dest / "bmad-memory-2026-03-10")), 3)

    def depot_temporaire(self):
        """Dépôt principal jetable avec un worktree « run » ; les deux scripts y sont copiés, le sanctum fictif n'est que dans le principal."""
        principal = self.base / "PMZilla-Lab" / "workspace"
        (principal / "tools").mkdir(parents=True)
        for nom in ("sauvegarde_sanctum.sh", "lab_paths.sh"):
            (principal / "tools" / nom).write_bytes((SCRIPT.parent / nom).read_bytes())
        git = ["git", "-C", str(principal), "-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-q", "-b", "main"], ["add", "tools"], ["commit", "-q", "-m", "i"],
                     ["worktree", "add", "-q", "--detach", str(principal.parent / "run"), "main"]):
            subprocess.run(git + args, check=True, capture_output=True)
        self._sanctum(principal / "_bmad" / "memory")
        return principal.parent / "run" / "tools" / "sauvegarde_sanctum.sh"

    def test_lance_depuis_l_arbre_run(self):
        script = self.depot_temporaire()
        donnees = self.base / "donnees"
        fait = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=60,
                              env=self.env(PMZILLA_LAB_DATA=str(donnees), SANCTUM_DATE="2026-03-10"))
        self.assertEqual(fait.returncode, 0, fait.stdout + fait.stderr)
        copie = donnees / "sauvegardes" / "bmad-memory-2026-03-10"
        self.assertEqual(self.fichiers(copie), ["a/sessions/s.md", "a/vecu-secret.md", "b.md"])

    def test_dossier_de_contenu_introuvable(self):
        script = self.depot_temporaire()
        donnees = self.base / "donnees"
        fait = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=60,
                              env=self.env(PMZILLA_LAB_DATA=str(donnees), PMZILLA_LAB_WORKSPACE=str(self.base / "absent")))
        self.assertEqual(fait.returncode, 78, fait.stdout + fait.stderr)
        self.assertEqual(self.dossiers(donnees / "sauvegardes"), [])


if __name__ == "__main__":
    unittest.main()
