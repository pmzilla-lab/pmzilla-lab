"""Verrou du projet interdit sur les dépendances (change jira-flow-forbidden-project-lock, tâche 1.10 ; spec jira-flow-dependencies « Dependency
outputs hold no key or prefix of a forbidden project »). Faux flow_store qui rend, comme une base remplie avant le verrou, un ticket déclaré
bloqué par SUPX-4, un lien dont la source est SUPX-5 et un ticket déclaré dont le parent est SUPX-2 ; aucune base, aucune connexion.

compute (par équipe, --by project, --keys) puis diagnose : aucune chaîne SUPX dans le Terminal ni dans les rapports écrits, et chaque
sortie égale celle des mêmes données sans ces liens. Un réglage forbidden_projects absent : code 6 avant toute lecture.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import dependencies_jira as dj  # noqa: E402

AUJOURDHUI = dt.date.today()
PHRASES = ("forbidden project list missing, empty or unreadable (forbidden_projects): nothing written",
           "liste des projets interdits absente, vide ou illisible (forbidden_projects) : rien n'est écrit")


def ticket(equipe, etat="In Progress", categorie="in progress", parent=""):
    return {"type": "Story", "etat": etat, "categorie": categorie, "cree": AUJOURDHUI - dt.timedelta(days=60), "resolu": None,
            "debut": AUJOURDHUI - dt.timedelta(days=30), "motif": "", "equipe": equipe, "parent": parent}


def donnees(avec_supx: bool) -> dict:
    tickets = {"AAA-1": ticket("Alpha"), "BBB-1": ticket("Beta"), "CCC-1": ticket("Gamma", "Open", "to do"),
               "BBB-2": ticket("Beta")}
    liens = [("AAA-1", "BBB-1", "Blocks", "sortant"), ("CCC-1", "BBB-2", "Blocks", "sortant")]
    if avec_supx:
        tickets["AAA-1"] = ticket("Alpha", parent="SUPX-2")
        liens += [("BBB-1", "SUPX-4", "Blocks", "entrant"), ("SUPX-5", "BBB-2", "Blocks", "sortant")]
    return {"tickets": tickets, "liens": sorted(liens), "colonnes": {}, "liens_types": [("Outward issue link (Blocks)", "Blocks", "sortant")],
            "liens_simples": [], "fichiers": ["base"]}


class Base(unittest.TestCase):
    CONTENU = "forbidden_projects: [SUPX]\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.racine = Path(tmp.name) / "Flux-Lab"
        self.racine.mkdir()
        if self.CONTENU is not None:
            (self.racine / "flux.yaml").write_text(self.CONTENU, encoding="utf-8")

    def lancer(self, args, avec_supx):
        """(code, sortie, rapports) : les rapports écrits par ce lancement, nom -> texte."""
        lecture = mock.Mock(side_effect=lambda settings: donnees(avec_supx))
        sortie = io.StringIO()
        code = 0
        magasin = types.SimpleNamespace(lire_dependances=lecture)
        with mock.patch.dict(sys.modules, {"flow_store": magasin}), mock.patch.dict(os.environ), \
                mock.patch.object(dj, "FLUX_DIR", self.racine), mock.patch.object(dj, "CONFIG_FILE", self.racine / "flux.yaml"), \
                mock.patch.object(dj, "REPORT_DIR", self.racine / "rapports"), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
            os.environ.pop("CLAUDECODE", None)
            os.environ["PMZILLA_LAB_FLOW_CONFIG"] = str(self.racine / "flux.yaml")
            try:
                dj.main(args)
            except SystemExit as arret:
                code = arret.code if isinstance(arret.code, int) else (0 if arret.code is None else 1)
                if isinstance(arret.code, str):
                    sortie.write(arret.code)
        self.lecture = lecture
        dossier = self.racine / "rapports"
        rapports = {p.name: p.read_text(encoding="utf-8") for p in sorted(dossier.glob("*"))} if dossier.exists() else {}
        for p in (dossier.glob("*") if dossier.exists() else []):
            p.unlink()
        return code, sortie.getvalue(), rapports


class SansProjetInterdit(Base):
    COMMANDES = {"equipe": ["compute", "--name", "x", "--language", "en"],
                 "projet": ["compute", "--by", "project", "--keys", "--name", "x", "--language", "en"],
                 "diagnostic": ["diagnose", "--language", "en"]}

    def test_aucune_chaine_interdite_et_des_comptes_egaux_a_ceux_de_la_base_sans_ces_liens(self):
        for nom, args in self.COMMANDES.items():
            with self.subTest(commande=nom):
                code_s, sortie_s, rapports_s = self.lancer(args, avec_supx=False)
                code_a, sortie_a, rapports_a = self.lancer(args, avec_supx=True)
                self.assertEqual((code_a, code_s), (0, 0), sortie_a)
                self.assertNotIn("SUPX", (sortie_a + "".join(rapports_a.values())).upper())
                self.assertEqual(sortie_a, sortie_s)
                self.assertEqual(rapports_a, rapports_s)

    def test_les_attentes_inconnues_ne_comptent_pas_le_lien_interdit(self):
        _, sortie_s, rapports_s = self.lancer(self.COMMANDES["projet"], avec_supx=False)
        _, sortie_a, rapports_a = self.lancer(self.COMMANDES["projet"], avec_supx=True)
        self.assertEqual(rapports_a, rapports_s)
        self.assertNotIn("out-of-scope", sortie_a + "".join(rapports_a.values()))
        self.assertNotIn("hors périmètre", sortie_a + "".join(rapports_a.values()))


class ListeAbsente(Base):
    CONTENU = "jira_site: https://exemple.invalid\n"

    def test_refus_avec_le_code_6_avant_toute_lecture(self):
        for args in (["compute", "--name", "x", "--language", "en"], ["diagnose", "--language", "en"]):
            with self.subTest(args=args):
                code, sortie, rapports = self.lancer(args, avec_supx=True)
                self.assertEqual(code, 6, sortie)
                self.assertTrue(any(p in sortie for p in PHRASES), sortie)
                self.lecture.assert_not_called()
                self.assertEqual(rapports, {})
                self.assertNotIn("SUPX", sortie)


if __name__ == "__main__":
    unittest.main()
