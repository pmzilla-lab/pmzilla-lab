"""
Incident du 22/12 : pg_restore échoue sur CREATE INDEX hnsw (« could not resize shared memory segment ») quand l'index est construit en parallèle.
db.py restaurer (retour arrière des migrations) lance donc chaque pg_restore sans travailleur parallèle de maintenance, par PGOPTIONS posé sur la
commande seule : la base réelle ne reçoit aucun réglage persistant. Et contrat de forme de « db.py status » que migrations_groupees.zsh reconnaît (B1).
Niveau : STATIQUE (aucune base, aucun conteneur : _docker_base et _sortie_base sont remplacés), aucune donnée.

    uv run python tests/db/test_restaurer_sans_parallelisme.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import db  # noqa: E402


class SansParallelisme(unittest.TestCase):
    def test_chaque_pg_restore_sans_travailleur_parallele_de_maintenance(self):
        appels = []

        def docker(arguments, entree=None):
            appels.append(list(arguments))
            return 0

        schemas = ["knowledge", "cases", "flow", "mothra"]
        with tempfile.TemporaryDirectory() as t:
            for s in schemas:
                (Path(t) / f"{s}.dump").write_bytes(b"")
            with mock.patch.object(db, "_docker_base", docker), mock.patch.object(db, "_sortie_base", lambda a: "0"):
                db.restaurer(Path(t), schemas, [], [])
        restaurations = [" ".join(a) for a in appels if "pg_restore" in a]
        self.assertEqual(len(restaurations), 4)
        for commande in restaurations:
            self.assertRegex(commande, r"PGOPTIONS=.*max_parallel_maintenance_workers=0.*pg_restore")
        for a in appels:
            self.assertNotIn("ALTER ", " ".join(a), "aucun réglage persistant sur la base réelle")


class DocumentationDeRestauration(unittest.TestCase):
    """Décision de l'auteur du 22/12 : la documentation qui restaure knowledge.chunks suit la même forme sans parallélisme."""

    def test_chaque_commande_pg_restore_documentee_sur_knowledge(self):
        racine = Path(__file__).resolve().parents[2]
        commandes = [f"{f.relative_to(racine)}:{n} {ligne.strip()}"
                     for f in sorted((racine / "docs").rglob("*.md"))
                     for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
                     if "pg_restore -U" in ligne and "quality-sans-texte" not in ligne]   # ce dump partiel ne porte aucun index HNSW
        self.assertGreaterEqual(len(commandes), 2, "les deux procédures d'installation.md (quatre schémas, puis knowledge seul)")
        fautives = [c for c in commandes if not re.search(r"PGOPTIONS=.*max_parallel_maintenance_workers=0.*pg_restore", c)]
        self.assertEqual(fautives, [])


class FormeDuStatusReconnue(unittest.TestCase):
    def test_ligne_du_role_de_releve_absent(self):
        self.assertIn("pmzilla_releve_ro", db.ROLES_AVEC_MOT_DE_PASSE)
        self.assertEqual(db.lignes_roles([db.EtatRole("pmzilla_releve_ro", "probleme", "absent")]),
                         ["Rôle pmzilla_releve_ro : problème : absent de la base"])


if __name__ == "__main__":
    unittest.main()
