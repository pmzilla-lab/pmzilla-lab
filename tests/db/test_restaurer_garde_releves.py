"""
Tests unitaires du code de l'enveloppe migrer.sh dans tools/db.py et tools/garde_session.py : relevé de dépendances, restaurer sans rôle préexistant supprimé,
sous-commandes de db.py refusées à une session. Aucune base, aucun conteneur : les appels au conteneur sont remplacés. Aucune donnée.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import db  # noqa: E402
import garde_session as g  # noqa: E402


class RequeteDependances(unittest.TestCase):
    def test_schema_hors_liste_refuse(self):
        with self.assertRaises(db.ErreurBase):
            db._requete_dependances(["quality"])
        with self.assertRaises(db.ErreurBase):
            db._requete_dependances([])

    def test_requete_nomme_les_schemas_et_pg_depend(self):
        texte = db._requete_dependances(["flow", "cases"])
        self.assertIn("'flow', 'cases'", texte)
        self.assertIn("pg_depend", texte)

    def test_role_existe_refuse_un_nom_hors_modele(self):
        with self.assertRaises(db.ErreurBase):
            db.role_existe(mock.Mock(), "Bad;Role")


class Restaurer(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: [p.unlink() for p in self.dossier.iterdir()] or self.dossier.rmdir())
        (self.dossier / "flow.dump").write_bytes(b"")

    def _lancer(self, sorties, roles):
        appels = []

        def docker(arguments, entree=None):
            appels.append(" ".join(arguments))
            return 0

        def sortie(arguments):
            appels.append(" ".join(arguments))
            return sorties.pop(0)

        with mock.patch.object(db, "_docker_base", docker), mock.patch.object(db, "_sortie_base", sortie):
            db.restaurer(self.dossier, ["flow"], [], roles)
        return appels

    def test_releve_non_vide_arrete_avant_tout_drop_schema(self):
        with mock.patch.object(db, "_sortie_base", return_value="3"), mock.patch.object(db, "_docker_base", return_value=0) as docker:
            with self.assertRaises(db.ErreurBase):
                db.restaurer(self.dossier, ["flow"], [], [])
        docker.assert_not_called()

    def test_role_absent_non_supprime(self):
        appels = self._lancer(["0", "0"], ["pmzilla_x"])
        self.assertFalse(any("DROP ROLE" in a for a in appels))

    def test_role_present_supprime(self):
        appels = self._lancer(["0", "1"], ["pmzilla_x"])
        self.assertTrue(any("DROP OWNED BY pmzilla_x; DROP ROLE pmzilla_x" in a for a in appels))


class GardeSousCommandes(unittest.TestCase):
    def test_sous_commandes_refusees(self):
        for sous in ("restaurer", "applied", "empreinte-catalogue", "droits-role", "role-existe", "dependances-externes"):
            self.assertTrue(g.regle_gestes_delegues("uv", ["uv", "run", "tools/db.py", sous]), sous)
            self.assertTrue(g.regle_gestes_delegues("python3", ["python3", "tools/db.py", sous, "x"]), sous)

    def test_status_non_vise_par_cette_regle(self):
        self.assertFalse(g.regle_gestes_delegues("uv", ["uv", "run", "tools/db.py", "status"]))


if __name__ == "__main__":
    unittest.main()
