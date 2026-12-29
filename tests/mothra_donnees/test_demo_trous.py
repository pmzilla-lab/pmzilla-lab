"""Tests du témoin « sans donnée » du jeu de démo (besoin 173, change mothra-curve-gaps, tranche 1, tâche 1.1 ; design D6 ; ligne A de « Tests » ;
exigence « The demo dataset holds a no-data witness team » de mothra-public-demo). Écrits avant le code par la testeuse, sans lire le code à écrire.
Jeu inventé seulement, préfixe « Démo », clés SYN-. Aucune donnée réelle.

Hypothèses de la testeuse, à confirmer et jamais à affaiblir (le design ne nomme pas l'équipe) :
  - le témoin se reconnaît à sa forme, jamais à son nom : c'est l'équipe du jeu de démo qui a des éléments terminés dans le plus ancien et dans le plus récent
    des trois trimestres clos et aucun dans celui du milieu ; il n'y en a qu'un ;
  - il est dans demo_organisation.json, dans un value stream existant (les quatre value streams restent), et demo.construire(...) le produit ;
  - « la taille standard » de la grappe est lue chez les autres équipes de démo (au moins vingt éléments par trimestre clos non témoin) : le témoin y est ;
  - les deux témoins existants (cellule masquée, échantillon insuffisant) restent ce qu'ils sont ;
  - les tests avec base ne tournent que sous DBTEST_PORT, comme ceux de test_demo.py ; sans base, la suite sans base ci-dessous porte le rouge.

    bash tests/run_all.sh mothra_donnees
"""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER))
sys.path.insert(0, str(DOSSIER.parents[1] / "tests" / "flow_store"))
import aide_base  # noqa: E402
import test_demo as base  # noqa: E402  (organisation, demo, finis, instants : les mêmes définitions, jamais recopiées)
from test_demo import INSTANT_B, demo, equipes_de, finis, lecture, organisation  # noqa: E402

TRIMESTRES_CLOS = (0, 1, 2)     # 0 : le dernier trimestre clos, 2 : le plus ancien ; 1 est celui du milieu


def sans_element_au_milieu(tickets) -> list[str]:
    """Les équipes de démo qui ont des éléments terminés dans le plus récent et dans le plus ancien trimestre clos, aucun dans celui du milieu."""
    return [e for e in sorted({t["equipe"] for t in tickets})
            if finis(tickets, e, 0, INSTANT_B) and finis(tickets, e, 2, INSTANT_B) and not finis(tickets, e, 1, INSTANT_B)]


class TemoinSansDonneeDansLeJeu(unittest.TestCase):
    """Scénario « Witness loaded » (côté jeu) : une équipe de démo sans aucun élément fini dans le trimestre clos du milieu."""

    def setUp(self):
        self.tickets = demo().construire(INSTANT_B)
        self.temoins = sans_element_au_milieu(self.tickets)

    def le_temoin(self) -> str:
        self.assertEqual(len(self.temoins), 1, f"témoin sans donnée attendu, un seul : {self.temoins}")
        return self.temoins[0]

    def test_une_seule_equipe_du_jeu_n_a_aucun_element_fini_au_trimestre_clos_du_milieu(self):
        self.assertEqual(len(self.temoins), 1, f"témoin sans donnée attendu, un seul : {self.temoins}")

    def test_le_temoin_est_dans_l_organisation_de_demo_et_dans_un_value_stream_existant(self):
        temoin = self.le_temoin()
        org = organisation()
        self.assertIn(temoin, equipes_de(org))
        self.assertEqual(len(org["value_streams"]), 4, "le témoin se rattache à un value stream existant : aucun value stream n'est ajouté")
        propres = [vs["nom"] for vs in org["value_streams"] if temoin in vs["equipes"]]
        self.assertEqual(len(propres), 1, "une équipe dans un seul value stream")
        self.assertIn(temoin, demo().EQUIPES)

    def test_le_temoin_porte_la_marque_de_fiction(self):
        temoin = self.le_temoin()
        self.assertTrue(temoin.startswith(base.MARQUE) and len(temoin) > len(base.MARQUE), temoin)

    def test_le_temoin_a_des_grappes_de_taille_standard_aux_deux_trimestres_extremes(self):
        temoin = self.le_temoin()
        for k in (0, 2):
            n = len(finis(self.tickets, temoin, k, INSTANT_B))
            self.assertGreaterEqual(n, lecture.SEUIL_MASQUAGE, f"{temoin} : trimestre clos {k}")
            self.assertGreaterEqual(n, 20, f"{temoin} : trimestre clos {k}, taille standard (vingt éléments, comme les autres équipes de démo)")
        self.assertEqual(len(finis(self.tickets, temoin, 1, INSTANT_B)), 0)

    def test_le_temoin_a_un_cycle_stable(self):
        temoin = self.le_temoin()
        cycles = {round(lecture.cycle(t)) for k in (0, 2) for t in finis(self.tickets, temoin, k, INSTANT_B)}
        self.assertEqual(len(cycles), 1, f"un seul temps de cycle sur les deux trimestres : {cycles}")

    def test_le_temoin_n_a_ni_cellule_masquee_ni_echantillon_insuffisant(self):
        temoin = self.le_temoin()
        for k in (0, 2):
            n = len(finis(self.tickets, temoin, k, INSTANT_B))
            self.assertGreaterEqual(n, lecture.FIABLE_P85, f"{temoin} : trimestre clos {k} : ni masquée ni insuffisante")
        total = sum(len(finis(self.tickets, temoin, k, INSTANT_B)) for k in TRIMESTRES_CLOS)
        self.assertGreaterEqual(total, lecture.FIABLE_P85, "l'année groupée non plus")

    def test_les_deux_temoins_existants_restent_ce_qu_ils_sont(self):
        self.le_temoin()
        autres = [e for e in equipes_de(organisation()) if e not in self.temoins]
        masquees = [e for e in autres if any(1 <= len(finis(self.tickets, e, k, INSTANT_B)) < lecture.SEUIL_MASQUAGE for k in TRIMESTRES_CLOS)]
        self.assertEqual(len(masquees), 2, f"cellule masquée (4 éléments) et échantillon insuffisant (5 éléments) : {masquees}")
        verdicts = {e: lecture.verdict_h1(self.tickets, e) for e in autres}
        self.assertEqual(sum(1 for v in verdicts.values() if v == "échantillon insuffisant"), 1, verdicts)
        for e in autres:
            self.assertGreaterEqual(len(finis(self.tickets, e, 1, INSTANT_B)), 1, f"{e} : le milieu n'est vide que pour le témoin sans donnée")

    def test_deux_instants_du_meme_trimestre_donnent_les_memes_termines_du_temoin(self):
        a, b = demo().construire(base.INSTANT_A), demo().construire(INSTANT_B)
        self.assertEqual(len(sans_element_au_milieu(a)), 1)
        self.assertEqual(sans_element_au_milieu(a), sans_element_au_milieu(b))
        self.assertEqual(sorted(t["cle"] for t in a if t["equipe"] in sans_element_au_milieu(a) and t["resolu"]),
                         sorted(t["cle"] for t in b if t["equipe"] in sans_element_au_milieu(b) and t["resolu"]))


class TemoinSansDonneeAvecBase(aide_base.AvecBase):
    """Scénario « Witness loaded » (côté vue) : le profil de démo chargé dans la base jetable, la vue du lead time de flow_app lue par le rôle de l'application (masking-optional). Sautés sans DBTEST_PORT."""

    def lancer(self):
        return subprocess.run([sys.executable, "-B", "-I", str(base.SCRIPT), "--profil", "demo"], capture_output=True, text=True,
                              env=dict(os.environ), stdin=subprocess.DEVNULL, timeout=300)

    def lire(self, requete):
        self.conn.rollback()
        self.conn.execute("SET ROLE pmzilla_mothra_views")
        try:
            return self.conn.execute(requete).fetchall()
        finally:
            self.conn.execute("RESET ROLE")

    def lire_lignes(self):
        self.assertEqual(self.lancer().returncode, 0)
        return self.lire("SELECT team, period, quarter_start, items_lt, items_ct, lead_median_days, cycle_median_days FROM flow_app.v_team_lead_time_throughput")

    def test_une_seule_equipe_a_une_ligne_aux_trimestres_extremes_et_aucune_au_milieu_avec_l_annee_groupee(self):
        lignes = self.lire_lignes()
        debut = lambda k: lecture.t1.debut_trimestre(datetime.now(timezone.utc), k + 1).date()
        par_equipe: dict[str, dict] = {}
        for equipe, periode, depart, *reste in lignes:
            par_equipe.setdefault(equipe, {})["groupee" if periode == "pooled_year" else depart] = reste
        temoins = [e for e, r in par_equipe.items() if debut(0) in r and debut(2) in r and debut(1) not in r]
        self.assertEqual(len(temoins), 1, f"témoin sans ligne au trimestre du milieu : {temoins}")
        ligne_groupee = par_equipe[temoins[0]].get("groupee")
        self.assertIsNotNone(ligne_groupee, "le témoin a une ligne pour l'année groupée")
        autres = [e for e in par_equipe if e != temoins[0]]
        self.assertTrue(all(debut(1) in par_equipe[e] for e in autres), "les autres équipes ont toutes une ligne au trimestre du milieu")

    def test_aucune_ligne_du_temoin_n_est_masquee_ni_d_echantillon_insuffisant(self):
        lignes = self.lire_lignes()
        debut = lambda k: lecture.t1.debut_trimestre(datetime.now(timezone.utc), k + 1).date()
        equipes_au_milieu = {e for e, _, depart, *_ in lignes if depart == debut(1)}
        temoins = {e for e, *_ in lignes} - equipes_au_milieu
        self.assertEqual(len(temoins), 1, temoins)
        for equipe, periode, depart, items_lt, items_ct, lead, cycle in lignes:
            if equipe in temoins:
                self.assertIsNotNone(lead, f"{equipe} {periode} {depart} : médiane du lead time masquée")
                self.assertIsNotNone(cycle, f"{equipe} {periode} {depart} : médiane du cycle time masquée")
                self.assertGreaterEqual(items_lt, lecture.FIABLE_P85, f"{equipe} {periode} {depart} : échantillon insuffisant")
                self.assertGreaterEqual(items_ct, lecture.FIABLE_P85, f"{equipe} {periode} {depart} : échantillon insuffisant")



if __name__ == "__main__":
    unittest.main()
