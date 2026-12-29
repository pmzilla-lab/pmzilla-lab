"""
Bascule vers l'atelier simple (change test-strategy-simple-push, tâche 1.6, design D8 ; R-20261216-14) : le CONVERTISSEUR est le seul écrivain de la revue d'Argus par arbre, dans le dossier lu par
pousser_main.sh (<données>/revue-poussee/<arbre>.json), et aucun outil ne lance d'API facturée.

Contrat posé par ce test (tools/revue_vers_json.py) :
  - `--sortie <données>/revue-poussee/<arbre>.json` dont le dossier n'existe pas encore : le convertisseur le crée (propriétaire seul) et écrit le fichier (0 vert, 1 rouge), clés format, arbre, verdict, constats ;
  - un refus (code 6) ne crée ni fichier ni dossier ;
  - aucun autre outil de tools/ ne nomme le dossier `revue-poussee` hors le convertisseur et l'enveloppe qui le lit (le sous-commande `revue` de selection_juge.py part avec le juge) ;
  - aucune source du convertisseur, de l'enveloppe ni du lanceur n'appelle une API facturée (jamais d'import réseau, de clé, d'adresse de l'API).

    uv run --with pyyaml python tests/revue_vers_json/test_sortie_dossier_revue.py
"""
import json
import re
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_revue import CONSTAT_1, OUTILS, RACINE, AvecDepot  # noqa: E402


class SortieDansLeDossierDesRevues(AvecDepot):
    def setUp(self):
        super().setUp()
        self.dossier = self.tmp / "donnees" / "revue-poussee"      # n'existe pas
        self.cible = self.dossier / f"{self.arbre1}.json"

    def test_vert_cree_le_dossier_et_ecrit_le_fichier_de_l_arbre(self):
        r = self.lancer(self.verte(), sortie=self.cible)
        self.assertEqual(r.returncode, 0, r.stderr)
        lu = json.loads(self.cible.read_text(encoding="utf-8"))
        self.assertEqual((lu["format"], lu["arbre"], lu["verdict"], lu["constats"]), (1, self.arbre1, "vert", []))
        self.assertEqual(stat.S_IMODE(self.dossier.stat().st_mode) & 0o077, 0, "dossier du propriétaire seul")
        self.assertEqual(stat.S_IMODE(self.cible.stat().st_mode) & 0o077, 0, "fichier du propriétaire seul")
        self.assertEqual([p.name for p in self.dossier.iterdir()], [self.cible.name], "aucun résidu")

    def test_rouge_ecrit_aussi_le_fichier_de_l_arbre(self):
        r = self.lancer(self.rouge([CONSTAT_1]), sortie=self.cible)
        self.assertEqual(r.returncode, 1, r.stderr)
        lu = json.loads(self.cible.read_text(encoding="utf-8"))
        self.assertEqual((lu["arbre"], lu["verdict"]), (self.arbre1, "rouge"))
        self.assertEqual(len(lu["constats"]), 1)

    def test_un_refus_ne_cree_ni_fichier_ni_dossier(self):
        r = self.lancer(self.verte(modele="haiku"), sortie=self.cible)
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertFalse(self.cible.exists())
        self.assertFalse(self.dossier.exists(), "un refus ne laisse aucun dossier")

    def test_un_arbre_qui_n_est_pas_celui_de_la_revue_est_refuse_sans_rien_ecrire(self):
        r = self.lancer(self.verte(), arbre=self.arbre2, sortie=self.dossier / f"{self.arbre2}.json")
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertFalse(self.dossier.exists())


class UnSeulEcrivain(unittest.TestCase):
    def sources(self):
        chemins = [p for p in (OUTILS.glob("*.py")) if p.is_file()] + [p for p in (OUTILS / "outils_figes").glob("*.sh")] + [RACINE / "tests" / "run_all.sh", OUTILS / "suite_engine.sh"]
        return chemins

    def test_seuls_le_convertisseur_et_l_enveloppe_nomment_le_dossier_des_revues(self):
        nomment = sorted(p.relative_to(RACINE).as_posix() for p in self.sources() if "revue-poussee" in p.read_text(encoding="utf-8", errors="replace"))
        self.assertEqual([n for n in nomment if n not in ("tools/revue_vers_json.py", "tools/outils_figes/pousser_main.sh", "tools/outils_figes/migrer.sh")], [],
                         "ces outils nomment encore le dossier des revues : un seul écrivain (le convertisseur), lecteurs : les enveloppes (pousser_main.sh, migrer.sh en lecture seule, R-20261221-22)")


class SansApiFacturee(unittest.TestCase):
    MOTIFS = (r"ANTHROPIC_API_KEY", r"api\.anthropic\.com", r"^\s*(import|from)\s+anthropic", r"^\s*(import|from)\s+(requests|urllib|http|socket|httpx|aiohttp)\b", r"sk-ant-")

    def test_aucune_source_du_chemin_de_poussee_n_appelle_une_api_facturee(self):
        for chemin in (OUTILS / "revue_vers_json.py", OUTILS / "outils_figes" / "pousser_main.sh", RACINE / "tests" / "run_all.sh", OUTILS / "suite_engine.sh"):
            texte = chemin.read_text(encoding="utf-8")
            for motif in self.MOTIFS:
                with self.subTest(source=chemin.name, motif=motif):
                    self.assertIsNone(re.search(motif, texte, re.M), f"{chemin.name} : appel d'API facturée ({motif})")


if __name__ == "__main__":
    unittest.main()
