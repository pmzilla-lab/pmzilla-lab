"""La liste des projets interdits de version_photo vient des réglages de l'outil (change jira-flow-forbidden-project-lock, revue d'Argus, constat P3).

`main(argv, environ, ouvrir_magasin)` prend ses règles dans le fichier de `environ["VERSION_PHOTO_SETTINGS"]` : la liste interdite vient du même fichier,
par le lecteur commun, jamais de `os.environ` ni de PMZILLA_LAB_FLOW_CONFIG du processus. Aucun test ne lit le vrai Flux-Lab/flux.yaml : le dossier de
contenu du processus est un dossier temporaire sans réglages. Magasin en mémoire, aucune base.
"""
import os
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import aide_version_photo as aide
from aide_version_photo import Espace, MagasinMemoire

import lab_paths  # noqa: E402  (tools/ est sur sys.path par l'aide)

AUTRE = "forbidden_projects: [ZZAUTRE]\n"


class ListeDesReglagesInjectes(Espace):
    reglages_texte = aide.REGLAGES          # porte forbidden_projects: [SUPX] (réglage ajouté à l'aide)

    def setUp(self):
        super().setUp()
        self.autre = self.racine / "autre.yaml"
        self.autre.write_text(AUTRE, encoding="utf-8")
        self.vide = self.racine / "contenu"
        self.vide.mkdir()
        env = {k: v for k, v in os.environ.items() if k != "PMZILLA_LAB_FLOW_CONFIG"}
        env["PMZILLA_LAB_FLOW_CONFIG"] = str(self.autre)
        patcheur = unittest.mock.patch.dict(os.environ, env, clear=True)
        patcheur.start()
        self.addCleanup(patcheur.stop)
        patcheur = unittest.mock.patch.object(lab_paths, "content_root", return_value=self.vide)
        patcheur.start()
        self.addCleanup(patcheur.stop)

    def test_la_liste_vient_du_fichier_des_reglages_de_l_outil(self):
        magasin = MagasinMemoire()
        code, _, erreur, _, _ = self.lancer("reconstruct", magasin=magasin)
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(tuple(getattr(magasin, "interdits", ())), ("SUPX",))          # pas ZZAUTRE, la liste de os.environ

    def test_sans_liste_dans_les_reglages_de_l_outil_refus_code_6_meme_si_l_environnement_en_porte_une(self):
        self.ecrire_reglages("defect_types: [zzdefaut]\nportfolio_types: [zzepic]\n")          # sans forbidden_projects
        magasin = MagasinMemoire()
        code, _, erreur, _, ouvertures = self.lancer("reconstruct", magasin=magasin)
        self.assertEqual((code, ouvertures), (6, 0))          # refus avant toute connexion
        self.assertNotIn("ZZAUTRE", erreur)

    def test_la_liste_n_exige_pas_la_variable_du_processus(self):
        os.environ.pop("PMZILLA_LAB_FLOW_CONFIG")
        magasin = MagasinMemoire()
        code, _, erreur, _, _ = self.lancer("reconstruct", magasin=magasin)
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(tuple(getattr(magasin, "interdits", ())), ("SUPX",))


if __name__ == "__main__":
    unittest.main()
