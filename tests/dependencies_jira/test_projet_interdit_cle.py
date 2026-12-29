"""Second verrou du projet interdit sur les dépendances : le projet du ticket, pas seulement le préfixe de sa clé (change
jira-flow-forbidden-project-lock, D1 « la clé, puis le projet » ; revue Argus h04). lire_dependances (base) et le chargeur CSV de fixtures
rendent "projet" ; ecarter_interdits écarte un ticket dont le projet est interdit alors que le préfixe de sa clé est autorisé.
Données fictives, aucune base, aucune connexion.
"""
from __future__ import annotations

import csv
import sys
import tempfile
import datetime as dt
import unittest
import unittest.mock
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(RACINE / "tests" / "flux_jira"))
import chargeur_csv  # noqa: E402
import dependencies_jira as dj  # noqa: E402
import flow_store  # noqa: E402

MOMENT = dt.datetime(2026, 1, 5, 9, 0)


def ligne(cle, projet, parent=None):
    return (cle, projet, "Story", "In Progress", "In Progress", MOMENT, None, MOMENT, None, parent, "Alpha", ["Alpha"])


class FausseConnexion:
    def __init__(self, tickets):
        self.tickets = tickets

    def execute(self, requete, params=None):
        return list(self.tickets) if requete is flow_store.REQUETE_TICKETS else []

    def close(self):
        pass


class ProjetRendu(unittest.TestCase):
    REGLAGES = {"forbidden_projects": ["SUPX"]}

    def lire(self, *lignes):
        with unittest.mock.patch.object(flow_store, "ouvrir", return_value=FausseConnexion(lignes)):
            return flow_store.lire_dependances(self.REGLAGES)

    def test_la_voie_base_rend_le_projet_ou_le_prefixe_de_la_cle(self):
        data = self.lire(ligne("AAA-1", "SUPX"), ligne("BBB-1", None), ligne("CCC-1", "CCC"))
        self.assertEqual({c: t["projet"] for c, t in data["tickets"].items()}, {"AAA-1": "SUPX", "BBB-1": "BBB", "CCC-1": "CCC"})

    def test_un_ticket_de_projet_interdit_au_prefixe_autorise_est_ecarte(self):
        data = self.lire(ligne("AAA-1", "SUPX"), ligne("BBB-1", "BBB"))
        garde = dj.ecarter_interdits(data, ("SUPX",))
        self.assertEqual(sorted(garde["tickets"]), ["BBB-1"])

    def test_ecarter_interdits_ne_fait_pas_confiance_au_prefixe_seul(self):
        data = {"tickets": {"AAA-1": {"projet": "supx", "parent": ""}, "BBB-1": {"projet": "BBB", "parent": ""}}, "liens": []}
        self.assertEqual(sorted(dj.ecarter_interdits(data, ("SUPX",))["tickets"]), ["BBB-1"])


class ProjetRenduParCsv(unittest.TestCase):
    def test_le_chargeur_csv_rend_le_projet_comme_la_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "fictif.csv"
            with chemin.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["Issue key", "Issue Type", "Status", "Status Category", "Created", "Resolved", "Resolution",
                            "Status Category Changed", "Team", "Parent key"])
                w.writerow(["AAA-1", "Story", "In Progress", "In Progress", "05/Jan/2026 09:00", "", "", "05/Jan/2026 09:00", "Alpha", ""])
                w.writerow(["SUPX-2", "Story", "Open", "To Do", "05/Jan/2026 09:00", "", "", "", "Beta", ""])
            data = chargeur_csv.lire_dependances({"colonnes": chargeur_csv.COLONNES_PAR_DEFAUT_DEPENDANCES}, [str(chemin)])
        self.assertEqual({c: t["projet"] for c, t in data["tickets"].items()}, {"AAA-1": "AAA", "SUPX-2": "SUPX"})


if __name__ == "__main__":
    unittest.main()
