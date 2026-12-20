"""
Change test-strategy-test-database-mark (exigences « No path to the real database or the rehearsal copy poses the mark » et « The mark is posed only by the scripts that start a
throwaway database » ; design D4, D5) : contrôles statiques, sans base ni connexion.

    python3 -m unittest discover -s tests/db -p "test_marque_jetable_chemins.py" -v

  1. le nom de la marque, parmi les fichiers suivis de tools/, ci/, db/ et mothra/, n'apparaît que dans tools/db.py (la lecture), tools/dbtest.sh, ci/passage.sh et tools/ci_local.sh ;
  2. aucune migration (db/migrations/) ne nomme la marque ; tools/db.py ne contient aucun ALTER DATABASE sur une ligne qui nomme la marque (jamais d'écriture dans la règle) ;
  3. la marque est posée (ALTER DATABASE pmzilla SET pmzilla_lab.base_jetable = 'oui') par tools/dbtest.sh (après pg_isready), ci/passage.sh (phase base) et par le texte de la mesure du
     masquage de tools/ci_local.sh (MS_RESET_PY, après CREATE DATABASE pmzilla).
Rouges avant le code : 1 et 3 (aucun fichier ne nomme encore la marque). 2 : témoins (le contrôle est appliqué à une copie jetable plantée d'une migration et d'une écriture dans la
règle : il doit les nommer), verts avant le code. Aucune connexion.
"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
MARQUE = "pmzilla_lab.base_jetable"
DOSSIERS = ("tools", "ci", "db", "mothra")
AIDE_PYTHON = "tests/flow_store/aide_base.py"
AIDE_TS = "mothra/server/test/db/base-jetable.ts"
# Les six fichiers qui nomment la marque (change test-strategy-test-database-mark-helpers, D1) : la règle (lecture), trois scripts qui démarrent une base jetable, deux aides de test
# qui marquent la base pmzilla_test_<hex> qu'elles viennent de créer.
ATTENDUS = ["ci/passage.sh", AIDE_TS, AIDE_PYTHON, "tools/ci_local.sh", "tools/db.py", "tools/dbtest.sh"]
POSE = re.compile(r"ALTER DATABASE pmzilla SET pmzilla_lab\.base_jetable\s*=\s*.{0,12}oui")


def fichiers_suivis(racine=RACINE):
    sortie = subprocess.run(["git", "ls-files", "-z", "--", *DOSSIERS, AIDE_PYTHON], cwd=racine, capture_output=True, check=True).stdout
    return [c for c in sortie.decode("utf-8").split("\0") if c]


def lire(chemin):
    try:
        return chemin.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return ""


def noms_de_la_marque(racine, chemins):
    return sorted(c for c in chemins if MARQUE in lire(Path(racine) / c))


def violations(racine, chemins):
    """Les fichiers que le contrôle de D5 nomme : une migration qui nomme la marque ; un ALTER DATABASE sur une ligne de tools/db.py qui nomme la marque."""
    trouves = []
    for chemin in chemins:
        texte = lire(Path(racine) / chemin)
        if chemin.startswith("db/migrations/") and MARQUE in texte:
            trouves.append(chemin)
        if chemin == "tools/db.py" and any(MARQUE in ligne and "ALTER DATABASE" in ligne.upper() for ligne in texte.splitlines()):
            trouves.append(chemin)
    return sorted(trouves)


class LaMarqueNEstNommeeQueParSesSixFichiers(unittest.TestCase):
    def test_liste_exacte(self):
        self.assertEqual(noms_de_la_marque(RACINE, fichiers_suivis()), ATTENDUS)

    def test_aucune_migration_ni_ecriture_dans_la_regle(self):
        self.assertEqual(violations(RACINE, fichiers_suivis()), [])

    def test_temoin_une_migration_qui_nomme_la_marque_est_nommee(self):
        with tempfile.TemporaryDirectory() as dossier:
            copie = Path(dossier)
            for chemin in [c for c in fichiers_suivis() if c.startswith("db/migrations/")][:1] + ["tools/db.py"]:
                (copie / chemin).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RACINE / chemin, copie / chemin)
            migration = next(p for p in (copie / "db" / "migrations").iterdir())
            migration.write_text(lire(migration) + f"\nALTER DATABASE pmzilla SET {MARQUE} = 'oui';\n", encoding="utf-8")
            chemins = [str(p.relative_to(copie)) for p in copie.rglob("*") if p.is_file()]
            self.assertEqual(violations(copie, chemins), [f"db/migrations/{migration.name}"])

    def test_temoin_une_ecriture_dans_la_regle_est_nommee(self):
        with tempfile.TemporaryDirectory() as dossier:
            copie = Path(dossier)
            (copie / "tools").mkdir()
            shutil.copy(RACINE / "tools" / "db.py", copie / "tools" / "db.py")
            (copie / "tools" / "db.py").write_text(lire(copie / "tools" / "db.py") + f"\nREQUETE = \"ALTER DATABASE pmzilla SET {MARQUE} = 'oui'\"\n", encoding="utf-8")
            self.assertEqual(violations(copie, ["tools/db.py"]), ["tools/db.py"])


class LaMarqueEstPoseeParLesTroisScripts(unittest.TestCase):
    def test_dbtest_la_pose_apres_pg_isready(self):
        texte = lire(RACINE / "tools" / "dbtest.sh")
        pose = POSE.search(texte)
        self.assertIsNotNone(pose, "tools/dbtest.sh pose la marque")
        self.assertGreater(pose.start(), texte.index("pg_isready"), "après que la base répond")

    def test_passage_ci_la_pose_dans_la_phase_base(self):
        texte = lire(RACINE / "ci" / "passage.sh")
        self.assertIsNotNone(POSE.search(texte), "ci/passage.sh pose la marque")

    def test_mesure_du_masquage_la_pose_apres_la_creation_de_la_base(self):
        texte = lire(RACINE / "tools" / "ci_local.sh")
        debut = texte.index("MS_RESET_PY='")
        fin = texte.index("MS_ROLES_PY='")
        bloc = texte[debut:fin]
        pose = POSE.search(bloc)
        self.assertIsNotNone(pose, "le texte de remise à zéro de la mesure pose la marque")
        self.assertGreater(pose.start(), bloc.index("CREATE DATABASE pmzilla"), "après la recréation de pmzilla")


class LesAidesDeTestMarquentSeulementLeurBase(unittest.TestCase):
    """Change test-strategy-test-database-mark-helpers : scénarios « Helpers never mark pmzilla » et « Python helper poses after its guard »."""

    def test_les_aides_ne_marquent_jamais_pmzilla(self):
        for chemin in (AIDE_PYTHON, AIDE_TS):
            texte = lire(RACINE / chemin)
            self.assertIn(MARQUE, texte, f"{chemin} pose la marque")
            self.assertIsNone(re.search(r'ALTER DATABASE\s+"?pmzilla"?(?![\w])', texte, re.IGNORECASE), f"{chemin} ne marque jamais pmzilla")

    def test_l_aide_python_pose_apres_sa_garde_et_apres_la_creation(self):
        texte = lire(RACINE / AIDE_PYTHON)
        corps = texte[texte.index("def setUp(self):"):]
        garde = corps.index("if not BASE_DISPONIBLE")
        creation = corps.index("CREATE DATABASE")
        pose = corps.index(MARQUE)
        self.assertGreater(creation, garde, "la création vient après le test de BASE_DISPONIBLE")
        self.assertGreater(pose, creation, "la marque est posée après la création de la base")


if __name__ == "__main__":
    unittest.main()
