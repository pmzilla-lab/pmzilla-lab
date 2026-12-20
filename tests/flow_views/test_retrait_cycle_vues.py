"""
Retrait de la préparation d'un cycle : le lecteur des vues et ses contrats (change mothra-cycle-preparation-removal, tâches 4.1 et 4.2, design D3 et D4 ;
R-20261205-02, R-20261205-05).

    bash tests/run_all.sh flow_views

Constate l'ABSENCE de ce qui est retiré (les trois vues du cycle, leur unité de masquage, leur garde de migration, leurs clés de message, leurs entrées de
contrat, le refus au seuil relevé et le code 6, qui n'existent que pour elles) et la PRÉSENCE de ce qui reste (les vingt autres vues, leurs entrées refusées,
la garde des migrations des autres vues, l'unité de la photo par version). Rouge attendu avant la tâche 4.2 : les constantes et les entrées existent encore.
Issue du critère de D3 pour le code 6 : l'unique levée de `SeuilReleveRefuse` (masquer_vue, vue de VUES_CYCLE au-dessus du plancher) ne concerne que les vues du
cycle, donc le refus, le code 6 et leurs phrases partent avec elles ; le rappel générique d'un seuil relevé (jira-flow-views) reste. Aucune donnée réelle.
"""
import inspect
import json
import re
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402

VUES_DU_CYCLE = ("v_cycle_keys", "v_cycle_summary", "v_cycle_columns")
NOMS_RETIRES = (
    "VUES_CYCLE", "VUE_CYCLE_CLES", "VUE_CYCLE_RESUME", "VUE_CYCLE_COLONNES", "COMPTES_CYCLE", "ROLES_COLONNE_CYCLE", "COLONNES_COMPTE_CYCLE",
    "_UniteCycle", "_masque_cycle", "VUES_GARDE_CYCLE", "FONCTION_CYCLE_MASQUE", "EMPREINTE_CYCLE_MASQUE", "EMPREINTES_FONCTIONS_CYCLE",
    "SeuilReleveRefuse", "CODE_SEUIL_RELEVE_REFUSE",
)
CLES_DE_MESSAGE_RETIREES = ("desc_v_cycle_keys", "desc_v_cycle_summary", "desc_v_cycle_columns", "cycle_threshold_refused", "cycle_masked_cells_refused")
# Les neuf entrées refusées qui restent, dans l'ordre du fichier (les douze moins les trois du cycle).
ENTREES_RESTANTES = ("v_team_fix_version_lag", "v_team_jira_ids", "v_teams", "quality_by_product", "v_version_quality_photo", "v_team_lead_time_throughput",
                     "v_team_weekly_resolved", "v_team_flow_inout", "v_epic_governance_wait")
GARDE_DE_MIGRATION = ("v_team_fix_version_lag", "v_teams", "v_team_jira_ids", "quality_by_team", "quality_by_product")


class LeLecteurSansLeCycle(unittest.TestCase):
    def test_aucun_nom_du_cycle_ne_reste_dans_le_lecteur(self):
        for nom in NOMS_RETIRES:
            self.assertFalse(hasattr(fv, nom), nom)

    def test_aucune_vue_du_cycle_dans_la_liste_fermee_et_les_vingt_autres_restent(self):
        for vue in VUES_DU_CYCLE:
            self.assertNotIn(vue, fv.VUES)
        self.assertEqual(len(fv.VUES), 20)
        for vue in ("v_epic_governance_wait", "v_version_quality_photo", "v_team_flow_inout", "v_team_lead_time_throughput", "v_team_status"):
            self.assertIn(vue, fv.VUES)

    def test_la_source_du_lecteur_ne_nomme_plus_les_vues_du_cycle(self):
        source = (RACINE / "tools" / "flow_views.py").read_text(encoding="utf-8")
        for vue in VUES_DU_CYCLE:
            self.assertNotIn(vue, source)
        self.assertNotIn("flow.cycle_masque", source)

    def test_la_garde_des_migrations_des_autres_vues_n_a_plus_de_parametre_du_cycle(self):
        self.assertNotIn("empreintes_cycle", inspect.signature(fv.refuser_si_non_garanti).parameters)
        self.assertTrue(hasattr(fv, "EMPREINTES_D2_A1N"))

    def test_masquer_vue_ne_refuse_plus_un_seuil_relevé_au_nom_du_cycle(self):
        source = inspect.getsource(fv.masquer_vue)
        self.assertNotIn("SeuilReleveRefuse", source)
        self.assertNotIn("VUES_CYCLE", source)


class LesMessagesSansLeCycle(unittest.TestCase):
    def test_les_cles_du_cycle_ne_sont_dans_aucun_catalogue(self):
        for langue, catalogue in CATALOGS.items():
            for cle in CLES_DE_MESSAGE_RETIREES:
                self.assertNotIn(cle, catalogue, f"{langue} {cle}")

    def test_le_texte_des_catalogues_ne_nomme_plus_la_page(self):
        texte = (RACINE / "tools" / "flow_views_messages.py").read_text(encoding="utf-8")
        self.assertNotIn("v_cycle_", texte)
        self.assertNotIn("préparation d'un cycle", texte)
        self.assertNotIn('preparation of a cycle', texte)


class LesContratsSansLeCycle(unittest.TestCase):
    def test_les_entrees_refusees_sont_les_neuf_qui_restent_les_trois_du_cycle_en_moins(self):
        liste = json.loads((RACINE / "contrats" / "vues-refusees.json").read_text(encoding="utf-8"))
        self.assertEqual(tuple(e["view"] for e in liste["refused"]), ENTREES_RESTANTES)
        self.assertEqual(tuple(g["view"] for g in liste["migrationGuard"]), GARDE_DE_MIGRATION)

    def test_aucune_entree_ne_porte_la_decision_du_cycle(self):
        liste = json.loads((RACINE / "contrats" / "vues-refusees.json").read_text(encoding="utf-8"))
        for entree in liste["refused"]:
            self.assertNotIn("R-20261124-55", entree["decisions"], entree["view"])

    def test_le_fichier_des_cas_du_cycle_n_existe_plus_et_aucun_contrat_ne_le_nomme(self):
        self.assertFalse((RACINE / "contrats" / "cas-masquage-cycle.json").exists())
        for contrat in (RACINE / "contrats").glob("*.json"):
            self.assertNotIn("cas-masquage-cycle", contrat.read_text(encoding="utf-8"), contrat.name)

    def test_le_lecteur_et_le_contrat_des_vues_ne_nomment_aucune_colonne_du_cycle(self):
        vues = (RACINE / "contrats" / "vues.json").read_text(encoding="utf-8")
        for colonne in ("epic_review_candidates", "replanned_before_start", "confirmed_in"):
            self.assertNotIn(colonne, vues)


class LesTestsDuCycleSontRetires(unittest.TestCase):
    FICHIERS = ("tests/flow_views/test_unite_cycle.py", "tests/flow_views/test_cas_masquage_cycle.py", "tests/flow_views/test_cycle_migration_statique.py",
                "tests/flow_views/test_vues_cycle_refusees.py", "tests/flow_views/test_garde_cycle.py", "tests/flow_views/test_cycle_seuil_releve.py",
                "tests/oracle_masquage/test_oracle_cycle.py")

    def test_aucun_de_ces_fichiers_n_existe_plus(self):
        for fichier in self.FICHIERS:
            self.assertFalse((RACINE / fichier).exists(), fichier)


class LaPhotoGardeSonUnite(unittest.TestCase):
    """D4 : la part de test_unite_cycle.LaReutilisation qui parle de la photo (« la photo garde sa propre unité ») ne tient plus qu'à l'unité de la photo, qui reste, sans lien avec le cycle.
    Verte avant et après : le reste de LaReutilisation ne vérifie que l'unité du cycle, qui part."""

    def test_l_unite_de_la_photo_existe_et_ne_depend_d_aucun_nom_du_cycle(self):
        self.assertTrue(hasattr(fv, "_UnitePhoto"))
        for objet in (fv._UnitePhoto, fv._masque_photo):
            self.assertIsNone(re.search(r"_UniteCycle|VUES_CYCLE|COMPTES_CYCLE", inspect.getsource(objet)))


if __name__ == "__main__":
    unittest.main()
