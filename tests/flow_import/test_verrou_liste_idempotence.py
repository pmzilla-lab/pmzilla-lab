"""Liste interdite de flow : idempotence et message (change jira-flow-forbidden-project-lock, revue d'Argus, constats P4 et 5). Partie sans base.

P4 : la base ne garde qu'une variante de casse d'un projet (index unique sur lower(btrim(project)), INSERT ... ON CONFLICT DO NOTHING). La comparaison de
la liste de la base à celle des réglages se fait donc sur l'ensemble normalisé (strip, casefold) : un second import sans changement n'écrit rien, même
avec deux variantes de casse dans les réglages ou une autre casse en base.
Constat 5 : quand la liste est réécrite et que rien d'autre ne l'est, l'import n'annonce pas « aucun nouveau passage » : une écriture a été validée.
Clé fictive SUPX seule ; aucun test ne lit le vrai Flux-Lab/flux.yaml.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import flow_import  # noqa: E402
from test_derivation import FausseConnexionDerivation  # noqa: E402


def lancer(reglages: str, connexion, *argv):
    """flow_import.main avec une fausse connexion et un fichier de réglages à soi : (code, stdout, stderr)."""
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "flux.yaml"
        fichier.write_text(reglages, encoding="utf-8")
        sortie, erreur = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur), \
                mock.patch.object(db, "connect", side_effect=lambda *a, **k: connexion), \
                mock.patch.object(flow_import, "lire_reglages", return_value={}), \
                mock.patch.object(flow_import, "CONFIG_FILE", fichier):
            try:
                flow_import.main(["--language", "en", *argv])
            except SystemExit as arret:
                code = arret.code if isinstance(arret.code, int) else (0 if arret.code is None else 1)
    return code, sortie.getvalue(), erreur.getvalue()


def ecrit(connexion):
    return [s for s, _ in connexion.ecritures if "flow.forbidden_projects" in s]


class IdempotenceCasse(unittest.TestCase):
    def test_deux_variantes_de_casse_dans_les_reglages_la_base_en_garde_une(self):
        connexion = FausseConnexionDerivation(liste_interdits=["SUPX"])          # ce que la base garde de ["SUPX", "supx"]
        self.assertEqual(lancer("forbidden_projects: [SUPX, supx]\n", connexion)[0], 0)
        self.assertEqual(ecrit(connexion), [])

    def test_une_autre_casse_en_base_n_est_pas_un_changement(self):
        connexion = FausseConnexionDerivation(liste_interdits=["supx"])
        self.assertEqual(lancer("forbidden_projects: [SUPX]\n", connexion)[0], 0)
        self.assertEqual(ecrit(connexion), [])

    def test_espaces_et_casse_ensemble(self):
        connexion = FausseConnexionDerivation(liste_interdits=["SUPX"])
        self.assertEqual(lancer("forbidden_projects: ['  supx ', SUPX]\n", connexion)[0], 0)
        self.assertEqual(ecrit(connexion), [])

    def test_un_vrai_changement_reecrit_toujours(self):
        connexion = FausseConnexionDerivation()
        self.assertEqual(lancer("forbidden_projects: [SUPX, supx]\n", connexion)[0], 0)
        self.assertEqual([s.split(" (")[0] for s in ecrit(connexion)], ["INSERT INTO flow.forbidden_projects"])


class MessageQuandLaListeEstReecrite(unittest.TestCase):
    def test_liste_reecrite_seule_n_annonce_pas_aucun_nouveau_passage(self):
        connexion = FausseConnexionDerivation()
        code, sortie, _ = lancer("forbidden_projects: [SUPX]\n", connexion)
        self.assertEqual(code, 0)
        self.assertEqual(len(ecrit(connexion)), 1)
        self.assertEqual(connexion.valide, 1)
        self.assertNotIn("no new run", sortie)

    def test_liste_inchangee_garde_le_message_aucun_nouveau_passage(self):          # témoin : rien n'est écrit, la phrase reste vraie
        connexion = FausseConnexionDerivation(liste_interdits=["SUPX"])
        code, sortie, _ = lancer("forbidden_projects: [SUPX]\n", connexion)
        self.assertEqual((code, ecrit(connexion)), (0, []))
        self.assertIn("no new run", sortie)

    def test_essai_a_blanc_la_liste_n_est_pas_ecrite_le_message_reste_vrai(self):
        connexion = FausseConnexionDerivation()
        code, sortie, _ = lancer("forbidden_projects: [SUPX]\n", connexion, "--dry-run")
        self.assertEqual((code, connexion.valide), (0, 0))
        self.assertIn("no new run", sortie)


if __name__ == "__main__":
    unittest.main()
