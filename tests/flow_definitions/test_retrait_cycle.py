"""tools/flow_definitions.py : la garde du chargement ne lit plus que trois tables (change mothra-cycle-preparation-removal, tâche 5.2, design D5 ; R-20261205-02).

    bash tests/run_all.sh flow_definitions

`TABLES_CYCLES` garde trois tables (`ref_labels`, `ref_dw_columns`, `ref_dw_statuses`) : le verrou, la requête de la garde et le décompte `EXISTS` n'en nomment plus que trois, jamais
`ref_cycles`. Les phrases `référentiel des cycles déjà chargé (cycle_referential_present)` et `référentiel des cycles : non chargé, ses tables restent vides` restent telles quelles
(D12 : les renommer serait une phrase nouvelle). Rouge attendu avant la tâche 5.2. Données inventées ; aucune base.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER))
sys.path.insert(0, str(DOSSIER.parents[1] / "tools"))
import flow_definitions as fd  # noqa: E402
from test_flow_definitions import FausseConnexion  # noqa: E402

TROIS = ("ref_labels", "ref_dw_columns", "ref_dw_statuses")


class LaGardeNeLitQueTroisTables(unittest.TestCase):
    def test_la_liste_des_tables_gardees_est_ces_trois_la_et_pas_la_table_des_cycles(self):
        self.assertEqual(tuple(fd.TABLES_CYCLES), TROIS)
        self.assertNotIn("ref_cycles", fd.REQUETE_VERROU)
        self.assertNotIn("ref_cycles", fd.REQUETE_GARDE)

    def test_le_verrou_et_la_garde_nomment_trois_tables_et_aucune_autre(self):
        conn = FausseConnexion()
        fd.charger_definitions(conn, {})
        lectures = [s for s in conn.instructions if not re.match(r"(INSERT|DELETE)\b", s)]
        self.assertEqual(set(re.findall(r"flow\.(\w+)", lectures[0])), set(TROIS))
        self.assertEqual(lectures[1].count("EXISTS"), 3)

    def test_aucune_ecriture_ne_touche_la_table_des_cycles(self):
        conn = FausseConnexion()
        fd.charger_definitions(conn, {})
        self.assertEqual([s for s in conn.instructions if "ref_cycles" in s], [])

    def test_une_ligne_deja_chargee_refuse_toujours_sans_aucune_ecriture_avec_la_meme_phrase(self):
        conn = FausseConnexion(cycle_present=True)
        with self.assertRaises(fd.CyclesDejaCharges) as refus:
            fd.charger_definitions(conn, {})
        self.assertEqual(str(refus.exception), "définitions de flux : référentiel des cycles déjà chargé (cycle_referential_present), rien n'est écrit")
        self.assertEqual(conn.ecritures(), [])


if __name__ == "__main__":
    unittest.main()
