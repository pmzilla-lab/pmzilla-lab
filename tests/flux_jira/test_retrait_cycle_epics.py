"""flux_jira.py : le cycle de huit semaines n'existe plus (change mothra-cycle-preparation-removal, tâches 6.3 et 6.5, design D7, D8, D12 ; R-20261205-02, R-20261205-06,
R-20261205-12).

    bash tests/run_all.sh flux_jira

Constate l'ABSENCE de ce qui est retiré : la sous-commande `cycles` (le parseur la refuse, code 2, « invalid choice »), `calculer_cycles`, `lignes_cycles`, `cmd_cycles`,
`flow_store.lire_donnees_cycles`, les lignes par cycle de l'idée à Ready et des passages, l'état `cycle_in_progress`, l'arrêt « aucun bloc cycles » ; et la PRÉSENCE de ce qui
reste : l'idée à Ready sur tous les épics du pilote arrivés à Ready, sans fenêtre (R-20261205-12), la référence « épics plus vieux que la référence » prise sur son 85e centile,
la répartition des passages par nombre de soumissions, les colonnes, les statuts, les âges. Rouge attendu avant les tâches 6.3 et 6.5. Données inventées ; aucune base.
"""
import contextlib
import datetime as dt
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(ICI.parents[1] / "tools"))
from aide_epics import DISCOVERY, contexte, epic, periode  # noqa: E402
from aide_espace import faux_store, fj  # noqa: E402
from test_epics_commande import Base, REGLAGES, SORTIE, epics_du_jeu  # noqa: E402
import flow_store  # noqa: E402

NOMS_RETIRES = ("calculer_cycles", "lignes_cycles", "cmd_cycles", "cycle_du_jour")
CLES_DE_MESSAGE_RETIREES = ("cycles_none_configured", "cycles_no_csv", "cycles_title", "cycles_intro", "cycles_window", "cycles_epic_heading",
                            "epics_cell_cycle_in_progress", "epics_line_cycle")
CLES_CELLULE_RESTANTES = ("total.atteints", "total.p50", "total.p85", "sans_entree")


def fin_ready(jour: str) -> dict:
    """Épic créé 20 jours avant son arrivée à Ready le jour donné (colonne de départ puis colonne Ready)."""
    fin = dt.date.fromisoformat(jour)
    debut = fin - dt.timedelta(days=20)
    return epic(debut.isoformat(), etat="s-pret", transitions=[(fin.isoformat(), "s-idee", "s-pret")])


class LIdeeAReadyCouvreTousLesEpicsArrivesAReadySansFenetre(unittest.TestCase):
    def test_un_epic_arrive_a_ready_hors_de_toute_ancienne_fenetre_de_cycle_est_compte(self):
        epics = [fin_ready("2025-06-10"), fin_ready("2026-03-10"), fin_ready("2026-12-24"), fin_ready("2027-02-01"), fin_ready("2024-11-05")]
        r = fj.calculer_idee_a_ready(epics, contexte(aujourdhui=dt.date(2027, 3, 1)))
        self.assertEqual(r["total.atteints"].valeur, 5)
        self.assertEqual((r["total.p50"].valeur, r["total.p50"].n), (20.0, 5))
        self.assertEqual(r["total.p85"].valeur, 20.0)

    def test_aucune_cellule_par_cycle_et_le_contexte_n_a_besoin_d_aucun_cycle(self):
        ctx = contexte()
        self.assertNotIn("cycles", ctx)
        r = fj.calculer_idee_a_ready([fin_ready("2026-03-10")], ctx)
        self.assertEqual(set(r), set(CLES_CELLULE_RESTANTES))

    def test_sans_correspondance_validee_toutes_les_cellules_restantes_sont_non_calculees(self):
        r = fj.calculer_idee_a_ready([fin_ready("2026-03-10")], contexte(discovery={**DISCOVERY, "validated": False}))
        self.assertEqual(set(r), set(CLES_CELLULE_RESTANTES))
        self.assertTrue(all(b.genre == "etat" and b.valeur == "not_computed" for b in r.values()))

    def test_un_epic_arrive_a_ready_sans_entree_connue_est_compte_a_part_hors_duree(self):
        e = epic("2026-01-06", etat="s-pret", transitions=[("2026-03-10", "s-brouillon", "s-pret")])
        r = fj.calculer_idee_a_ready([e], contexte())
        self.assertEqual((r["total.atteints"].valeur, r["sans_entree"].valeur, r["total.p50"].n), (1, 1, 0))

    def test_la_reference_des_epics_plus_vieux_est_le_85e_centile_global(self):
        epics = [fin_ready(f"2026-0{m}-15") for m in (1, 2, 3, 4, 5)]
        r = fj.calculer_idee_a_ready(epics, contexte())
        self.assertEqual(r["total.p85"].valeur, 20.0)
        vieux = [epic("2026-02-01", etat="s-revue", transitions=[("2026-02-02", "s-idee", "s-revue")]) for _ in range(6)]
        brut = fj.calculer_age(vieux, contexte(aujourdhui=dt.date(2026, 3, 31), reference_p85=r["total.p85"].valeur))
        self.assertEqual(brut["plus_vieux_que_reference"].valeur, 6)


class LesPassagesSontLaRepartitionSeule(unittest.TestCase):
    def test_seules_les_trois_cellules_de_repartition_restent(self):
        e = epic(periodes=[periode("epic_review", "2026-02-10", "2026-02-20"), periode("epic_review", "2026-03-10")])
        r = fj.calculer_passages([e], contexte())
        self.assertEqual(set(r), {"repartition.1", "repartition.2", "repartition.3+"})
        self.assertEqual((r["repartition.1"].valeur, r["repartition.2"].valeur, r["repartition.3+"].valeur), (0, 1, 0))

    def test_aucune_etiquette_epic_review_declaree_aucune_section(self):
        self.assertIsNone(fj.calculer_passages([epic()], contexte(epic_review=False)))


class IlNYAPlusDeCycleEnCours(unittest.TestCase):
    def test_l_etat_et_ses_textes_n_existent_plus(self):
        from flux_jira_messages import CATALOGS
        self.assertFalse("cycle_in_progress" in fj.TEXTES_ETAT)
        for langue, catalogue in CATALOGS.items():
            for cle in CLES_DE_MESSAGE_RETIREES:
                self.assertFalse(cle in catalogue, f"{cle} {langue}")

    def test_aucun_nom_du_cycle_ne_reste_dans_la_source_des_epics(self):
        source = (ICI.parents[1] / "tools" / "flux_jira.py").read_text(encoding="utf-8")
        for motif in ("cycle_in_progress", "cycles_none_configured", "cfg.cycles(", "def cmd_cycles", "def calculer_cycles", "lire_donnees_cycles"):
            self.assertFalse(motif in source, motif)
        for nom in NOMS_RETIRES:
            self.assertFalse(hasattr(fj, nom), nom)

    def test_le_lecteur_de_la_base_ne_lit_plus_les_donnees_des_cycles(self):
        self.assertFalse(hasattr(flow_store, "lire_donnees_cycles"))
        self.assertTrue(hasattr(flow_store, "lire_epics"))


class LeRapportDesEpicsSeLitSansLeBlocCycles(Base):
    def test_sans_bloc_cycles_le_rapport_s_ecrit_et_ne_s_arrete_plus(self):
        self.assertNotIn("cycles:", REGLAGES)
        code, console, _ = self.epics_cmd()
        self.assertIsNone(code, console)
        self.assertTrue((self.rapports / (SORTIE + ".json")).exists())

    def test_un_flux_sans_aucun_cycle_et_sans_domaine_de_cycle_ne_refuse_pas_pour_autant(self):
        self.ecrire("flux.yaml", 'export_timezone: Etc/GMT+5\ndeclared_labels:\n  pilot_domain: {prefix: "zz-", labels: ["zz-dom"]}\n')
        code, console, _ = self.epics_cmd()
        self.assertIsNone(code, console)
        self.assertNotIn("Aucun cycle", console)

    def test_le_json_n_a_aucune_cle_de_cycle_ni_aucun_etat_de_cycle_en_cours(self):
        self.epics_cmd()
        texte = self.lire_rapport(SORTIE + ".json")
        self.assertIsNone(re.search(r"\b20\d\d-(C[1-6]|EOY)\b", texte))
        self.assertNotIn("cycle_in_progress", texte)
        r = json.loads(texte)
        self.assertEqual(set(r["sections"]), {"idea_to_ready", "epic_review_passages", "epics_per_column", "age"})
        ligne = r["sections"]["idea_to_ready"]["rows"][0]
        self.assertEqual(set(ligne["cells"]), set(CLES_CELLULE_RESTANTES))
        self.assertEqual(ligne["cells"]["total.atteints"], {"value": 6, "state": "ok"})
        passages = r["sections"]["epic_review_passages"]["rows"][0]["cells"]
        self.assertEqual(set(passages), {"repartition.1", "repartition.2", "repartition.3+"})

    def test_le_markdown_n_a_ni_ligne_par_cycle_ni_section_de_cycle_dans_les_deux_langues(self):
        for langue, section in (("fr", "## De l'idée à Ready"), ("en", "## Idea to Ready")):
            self.epics_cmd("--language", langue)
            md = self.md()
            self.assertIn(section, md)
            self.assertIsNone(re.search(r"\b20\d\d-(C[1-6]|EOY)\b|tous les cycles|cycle planifié|planned cycle|cycle en cours|cycle in progress", md), md)

    def test_un_bloc_cycles_laisse_dans_les_reglages_arrete_avec_la_cle_sans_aucune_valeur_ni_appel_a_la_base(self):
        self.ecrire("flux.yaml", REGLAGES + "cycles:\n  2026-C1: {fix_version: ZZVERSION-alpha, start: 2026-01-05, end: 2026-02-27}\n")
        code, console, erreur = self.epics_cmd()
        self.assertIsInstance(code, str)
        self.assertIn("cycles", code)
        self.assertNotIn("ZZVERSION", code + console + erreur)
        self.assertEqual(self.appels, [])


class LaSousCommandeCyclesNExistePlus(unittest.TestCase):
    def lancer(self, *argv):
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur), self.assertRaises(SystemExit) as arret:
            fj.main(list(argv))
        return arret.exception.code, sortie.getvalue() + erreur.getvalue()

    def test_cycles_est_refuse_par_le_parseur_code_2_invalid_choice(self):
        store = mock.Mock(side_effect=AssertionError("aucune lecture"))
        with mock.patch.object(fj, "config", store):
            code, texte = self.lancer("cycles")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", texte)
        store.assert_not_called()

    def test_l_aide_ne_liste_plus_cycles_et_garde_epics(self):
        with mock.patch.object(fj, "config", mock.Mock(side_effect=AssertionError("aucune lecture"))):
            code, texte = self.lancer("--help")
        self.assertEqual(code, 0)
        self.assertIn("epics", texte)
        self.assertIsNone(re.search(r"[{,]cycles[,}]", texte), texte)

    def test_les_phrases_de_la_sous_commande_ne_sont_plus_dans_aucun_catalogue(self):
        from flux_jira_messages import CATALOGS
        for langue, catalogue in CATALOGS.items():
            restes = [cle for cle in catalogue if cle.startswith("cycles_") and cle != "cycles_timezone_unknown"]   # cycles_timezone_unknown reste : utilisée par test_fuseau_commun.py
            self.assertEqual(restes, [], langue)


if __name__ == "__main__":
    unittest.main()
