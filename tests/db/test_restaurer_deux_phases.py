"""
Change migrer-enveloppe, corrections du tour 2 d'Argus, point N1 (db.py restaurer). Niveau : STATIQUE (aucune base, aucun conteneur : _docker_base et _sortie_base sont remplacés), aucune donnée.

Contrat : la liste des schémas est dédoublonnée ; deux phases : (1) le relevé de dépendances (pg_depend) relu et vide, (2) suppression de TOUS les schémas à restaurer, (3) restauration de tous ;
jamais de DROP SCHEMA après un pg_restore ; quality n'est jamais visé.

    uv run python tests/db/test_restaurer_deux_phases.py
Remplace : rien. Retrait : avec l'enveloppe migrer.sh.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import db  # noqa: E402


class DeuxPhases(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: [p.unlink() for p in self.dossier.iterdir()] or self.dossier.rmdir())
        for s in ("flow", "cases", "mothra"):
            (self.dossier / f"{s}.dump").write_bytes(b"")

    def lancer(self, schemas):
        appels = []

        def docker(arguments, entree=None):
            appels.append(" ".join(arguments))
            return 0

        def sortie(arguments):
            appels.append(" ".join(arguments))
            return "0"

        with mock.patch.object(db, "_docker_base", docker), mock.patch.object(db, "_sortie_base", sortie):
            db.restaurer(self.dossier, schemas, [], [])
        return appels

    @staticmethod
    def indices(appels, motif):
        return [i for i, a in enumerate(appels) if motif in a]

    def test_schema_donne_deux_fois_n_est_restaure_qu_une_fois(self):
        appels = self.lancer(["flow", "flow"])
        self.assertEqual(len(self.indices(appels, "DROP SCHEMA IF EXISTS flow CASCADE")), 1)
        self.assertEqual(len(self.indices(appels, "pg_restore")), 1)

    def test_tous_les_drop_avant_toute_restauration(self):
        appels = self.lancer(["flow", "cases", "mothra"])
        drops = self.indices(appels, "DROP SCHEMA")
        restaurations = self.indices(appels, "pg_restore")
        self.assertEqual((len(drops), len(restaurations)), (3, 3))
        self.assertLess(max(drops), min(restaurations), "jamais de suppression après une restauration")

    def test_releve_de_dependances_lu_avant_toute_suppression(self):
        appels = self.lancer(["flow", "cases"])
        releves = self.indices(appels, "pg_depend")
        self.assertTrue(releves, "le relevé n'est pas lu")
        self.assertLess(min(releves), min(self.indices(appels, "DROP SCHEMA")))

    def test_releve_non_vide_ne_supprime_ni_ne_restaure_aucun_schema(self):
        docker = mock.Mock(return_value=0)
        with mock.patch.object(db, "_sortie_base", return_value="2"), mock.patch.object(db, "_docker_base", docker):
            with self.assertRaises(db.ErreurBase):
                db.restaurer(self.dossier, ["flow", "cases"], [], [])
        docker.assert_not_called()

    def test_echec_du_premier_drop_n_en_lance_aucun_autre(self):
        appels = []

        def docker(arguments, entree=None):
            appels.append(" ".join(arguments))
            return 1

        with mock.patch.object(db, "_sortie_base", return_value="0"), mock.patch.object(db, "_docker_base", docker):
            with self.assertRaises(db.ErreurBase):
                db.restaurer(self.dossier, ["flow", "cases"], [], [])
        self.assertEqual(len(appels), 1)

    def test_quality_jamais_vise(self):
        docker = mock.Mock(return_value=0)
        with mock.patch.object(db, "_sortie_base", return_value="0"), mock.patch.object(db, "_docker_base", docker):
            with self.assertRaises(db.ErreurBase):
                db.restaurer(self.dossier, ["flow", "quality"], [], [])
        docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
