"""Le lanceur de migrations ne retombe jamais sur les réglages réels (change jira-flow-forbidden-project-lock, revue d'Argus, constat P1).
Partie sans base ; aucun test ne lit le vrai Flux-Lab/flux.yaml.

Sans PMZILLA_LAB_FLOW_CONFIG, `db.lire_liste_interdite()` et `db.migrer(...)` en appel de bibliothèque ne lisent jamais le chemin par défaut des réglages
(Flux-Lab/flux.yaml du dossier de contenu) : soit un refus (ErreurListeInterdite), soit une liste fictive explicite, jamais le fichier de l'auteur.
Le dossier de contenu est ici un dossier temporaire dont le flux.yaml porte un marqueur ; lire ce fichier, c'est lire le fichier de l'auteur.
Seule la ligne de commande `migrate` garde le droit de prendre le chemin par défaut : elle n'est pas couverte ici.
"""
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import db  # noqa: E402
import flux_config  # noqa: E402
import lab_paths  # noqa: E402

MARQUEUR = "ZZMARQUEUR"
VARIABLE = "PMZILLA_LAB_FLOW_CONFIG"


class SansVariable(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.contenu = Path(tmp.name)
        (self.contenu / "Flux-Lab").mkdir()
        self.defaut = self.contenu / "Flux-Lab" / "flux.yaml"
        self.defaut.write_text(f"forbidden_projects: [{MARQUEUR}]\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != VARIABLE}
        for patcheur in (unittest.mock.patch.dict(os.environ, env, clear=True),
                         unittest.mock.patch.object(lab_paths, "content_root", return_value=self.contenu)):
            patcheur.start()
            self.addCleanup(patcheur.stop)
        self.lus = []
        reel = flux_config.forbidden_from_file

        def espion(chemin):
            self.lus.append(Path(chemin))
            if Path(chemin).parent.name == "Flux-Lab":          # le chemin par défaut n'est jamais lu, même ici
                return None
            return reel(chemin)
        patcheur = unittest.mock.patch.object(flux_config, "forbidden_from_file", side_effect=espion)
        patcheur.start()
        self.addCleanup(patcheur.stop)

    def chemins_par_defaut_lus(self):
        return [c for c in self.lus if c.parent.name == "Flux-Lab"]

    def test_lire_liste_interdite_ne_lit_pas_le_chemin_par_defaut(self):
        with self.assertRaises(db.ErreurListeInterdite):          # le refus est la seule issue
            db.lire_liste_interdite()
        self.assertEqual(self.chemins_par_defaut_lus(), [], "les réglages par défaut (Flux-Lab/flux.yaml) ont été lus")

    def test_migrer_en_bibliotheque_n_ecrit_jamais_la_liste_par_defaut(self):
        dossier = self.contenu / "migrations"
        dossier.mkdir()
        fichier = dossier / "0055_forbidden_project_lock.sql"
        fichier.write_text("SELECT 1;\n", encoding="utf-8")
        migration = db.Migration(55, fichier.name, fichier, "x")
        conn = unittest.mock.MagicMock()
        with unittest.mock.patch.object(db, "calculer_etat", return_value=db.Etat([], [migration])):
            with self.assertRaises(db.ErreurListeInterdite) as refus:          # spec : « Library call without a list » : refus, code 6
                db.migrer(conn, [migration])
        self.assertEqual(db.CODE_LISTE_INTERDITE, 6)          # le code que la ligne de commande rend pour ce refus
        self.assertEqual(self.chemins_par_defaut_lus(), [], "les réglages par défaut (Flux-Lab/flux.yaml) ont été lus")
        requetes = [str(appel.args[0]) for appel in conn.execute.call_args_list if appel.args]
        self.assertFalse([q for q in requetes if "SELECT 1;" in q or "INSERT INTO public.schema_migrations" in q or "forbidden_projects" in q],
                         "aucune migration ne doit être appliquée ni enregistrée")

    def test_la_variable_posee_est_lue(self):          # témoin : le chemin de la variable reste le chemin normal
        fictif = self.contenu / "fictif.yaml"
        fictif.write_text("forbidden_projects: [SUPX]\n", encoding="utf-8")
        with unittest.mock.patch.dict(os.environ, {VARIABLE: str(fictif)}):
            self.assertEqual(db.lire_liste_interdite(), ("SUPX",))
        self.assertEqual(self.chemins_par_defaut_lus(), [])


if __name__ == "__main__":
    unittest.main()
