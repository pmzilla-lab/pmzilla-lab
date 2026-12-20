"""tools/flow_referential.py : le référentiel des cycles n'a plus de cycle ni de rôle de colonne (change mothra-cycle-preparation-removal, tâche 5.2, design D5 ;
R-20261205-02, R-20261205-12).

    bash tests/run_all.sh flow_referential

Constate l'ABSENCE de ce qui est retiré (`Cycle`, le champ `cycles`, `Etiquette.cycle_cle`, le rôle d'étiquette `cycle`, `FORME_CLE_CYCLE`, les codes `cycle_key_form`,
`cycle_dates`, `cycle_duplicate`, `label_cycle_key` et `column_role`, `Colonne.role`, `ROLES_COLONNE`, `ref_cycles` dans `TABLES_A_VIDER`, les écritures de `ref_cycles`, de
`cycle_key` et de `column_role`) et la PRÉSENCE de ce qui reste (l'ordre des codes qui restent, `epic_commitment_column`, les cinq rôles d'étiquettes, les drapeaux de colonne et de
statut, les quatre tables du référentiel et les trois des définitions). Rouge attendu avant la tâche 5.2. Données inventées ; aucune base.
"""
from __future__ import annotations

import dataclasses
import re
import sys
import unittest
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER))
sys.path.insert(0, str(DOSSIER.parents[1] / "tools"))
import flow_referential as fr  # noqa: E402
import test_flow_referential as base  # noqa: E402

CODES_ATTENDUS = ("label_role", "label_duplicate", "label_undeclared", "confirmation_meaning", "single_label_role", "column_duplicate", "start_column",
                  "ready_column", "status_column", "flow_status_duplicate", "flow_status_segment", "commitment_flag", "ready_flag", "unplanned_type",
                  "blocking_link_type", "epic_commitment_column")
NOMS_RETIRES = ("Cycle", "FORME_CLE_CYCLE", "ROLES_COLONNE")


def champs(classe) -> list[str]:
    return [f.name for f in dataclasses.fields(classe)]


class CeQuiPart(unittest.TestCase):
    def test_aucun_nom_du_cycle_ne_reste_dans_le_module(self):
        for nom in NOMS_RETIRES:
            self.assertFalse(hasattr(fr, nom), nom)

    def test_les_structures_n_ont_plus_ni_cycles_ni_cle_de_cycle_ni_role_de_colonne(self):
        self.assertNotIn("cycles", champs(fr.Referentiel))
        self.assertNotIn("cycle_cle", champs(fr.Etiquette))
        self.assertEqual(champs(fr.Etiquette), ["etiquette", "role", "sens"])
        self.assertNotIn("role", champs(fr.Colonne))
        self.assertEqual(champs(fr.Colonne)[:6], ["nom", "position", "depart", "revue_passee", "pret", "active"])

    def test_les_codes_restants_gardent_leur_ordre_et_les_cinq_codes_retires_n_existent_plus(self):
        self.assertEqual(tuple(fr.CODES), CODES_ATTENDUS)
        for code in ("cycle_key_form", "cycle_dates", "cycle_duplicate", "label_cycle_key", "column_role"):
            self.assertNotIn(code, fr.CODES)

    def test_le_role_d_etiquette_cycle_n_est_plus_connu(self):
        self.assertEqual(set(fr.ROLES_ETIQUETTE), {"up_merge", "epic_review", "pilot_domain", "ready", "confirmation"})
        ref = base.ajouter(base.valide(), "etiquettes", base.etiq("t-cycle-bis", "cycle"))
        self.assertEqual(list(fr.valider(ref, base.declarees(ref))), ["label_role"])

    def test_la_table_des_cycles_n_est_plus_videe_ni_ecrite(self):
        self.assertNotIn("ref_cycles", fr.TABLES_A_VIDER)
        conn = base.FausseConnexion()
        ref = base.valide()
        fr.ecrire(conn, ref, base.declarees(ref))
        self.assertEqual([s for s in conn.instructions if "ref_cycles" in s], [])
        self.assertEqual([s for s in conn.instructions if "cycle_key" in s or "column_role" in s], [])

    def test_aucun_texte_du_module_ne_nomme_le_cycle_de_huit_semaines_dans_ses_instructions(self):
        source = (DOSSIER.parents[1] / "tools" / "flow_referential.py").read_text(encoding="utf-8")
        for motif in ("ref_cycles", "cycle_key", "column_role", "cycle_cle", "FORME_CLE_CYCLE"):
            self.assertFalse(motif in source, motif)


class CeQuiReste(unittest.TestCase):
    def test_les_quatre_tables_du_referentiel_et_les_trois_des_definitions_restent_videes(self):
        self.assertEqual({t for t in fr.TABLES_A_VIDER if t != "ref_not_done_resolutions"},
                         {"ref_labels", "ref_dw_columns", "ref_dw_statuses", "ref_state", "ref_flow_statuses", "ref_unplanned_types", "ref_blocking_link_types"})
        self.assertIn("ref_not_done_resolutions", fr.TABLES_A_VIDER)

    def test_les_drapeaux_de_colonne_et_de_statut_restent(self):
        self.assertIn("engagement_epic", champs(fr.Colonne))
        self.assertIn("gouvernance", champs(fr.Statut))

    def test_les_insertions_d_etiquettes_portent_le_sens_et_pas_la_cle_de_cycle(self):
        conn = base.FausseConnexion()
        ref = base.valide()
        fr.ecrire(conn, ref, base.declarees(ref))
        etiquettes = [s for s in conn.instructions if s.startswith("INSERT INTO flow.ref_labels")]
        self.assertEqual(len(etiquettes), len(ref.etiquettes))
        for sql in etiquettes:
            colonnes = [c.strip() for c in re.search(r"\(([^)]*)\)\s*VALUES", sql).group(1).split(",")]
            self.assertEqual(colonnes, ["label", "role", "meaning"])

    def test_les_insertions_de_colonnes_portent_les_drapeaux_et_pas_le_role(self):
        conn = base.FausseConnexion()
        ref = base.valide()
        fr.ecrire(conn, ref, base.declarees(ref))
        colonnes = [s for s in conn.instructions if s.startswith("INSERT INTO flow.ref_dw_columns")]
        self.assertEqual(len(colonnes), len(ref.colonnes))
        for sql in colonnes:
            noms = [c.strip() for c in re.search(r"\(([^)]*)\)\s*VALUES", sql).group(1).split(",")]
            self.assertNotIn("column_role", noms)
            self.assertIn("is_epic_commitment", noms)

    def test_un_referentiel_sans_aucune_etiquette_de_cycle_est_valide_et_s_ecrit(self):
        ref = base.valide()
        self.assertEqual(list(fr.valider(ref, base.declarees(ref))), [])
        conn = base.FausseConnexion()
        fr.ecrire(conn, ref, base.declarees(ref))
        self.assertTrue(conn.ecritures())


if __name__ == "__main__":
    unittest.main()
