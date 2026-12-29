"""
Tests du jeu de démo complet de Mothra (besoin 370, change mothra-public-demo-complete-dataset, tranche 1, tâche 1.1 ; design DD1 à DD6 ; lignes U et B de « Tests »).
Écrits avant le code par la testeuse, sans lire le code à écrire. Aucune donnée réelle : noms inventés préfixés « Démo », clés SYN-.

Hypothèses de la testeuse, à confirmer et jamais à affaiblir (l'interface que le design ne nomme pas) :
  - le fichier d'organisation est tests/mothra_donnees/demo_organisation.json : {"produit": <nom>, "value_streams": [{"nom": <nom>, "equipes": [<nom>, <nom>, <nom>]}, ...]} ;
  - le module tests/mothra_donnees/demo.py expose charger_organisation() (lit ce fichier, chemin fixe), EQUIPES (frozenset des douze noms),
    construire(maintenant) (liste de tickets du même gabarit que jeu_synthetique.construire : cle, type, categorie, statut, cree, resolu, equipe,
    equipes, parent, transitions...) ; la marque « Démo » est contrôlée avant toute écriture ;
  - jeu_synthetique.main(["--profil", "demo"], env, connecter) charge le jeu de démo seul ; le refus de la marque sort avec le code 2 et
    « jeu de démo : nom sans marque de fiction : <nom> » sur la sortie d'erreur ; la ligne de sortie est
    « jeu de démo : <n> tickets chargés, 12 équipes, 4 value streams (base jetable, port <p>) » ;
  - les seuils de lecture sont ceux de test_tranche1.py (importés, jamais recopiés).

    bash tests/run_all.sh mothra_donnees
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

DOSSIER = Path(__file__).resolve().parent
RACINE = DOSSIER.parents[1]
sys.path.insert(0, str(DOSSIER))
sys.path.insert(0, str(RACINE / "tests" / "flow_store"))
import jeu_synthetique as jeu  # noqa: E402
import test_tranche1 as lecture  # noqa: E402  (verdict_h1, trimestre, termines : les seuils et les définitions de lecture, jamais recopiés)
import aide_base  # noqa: E402

FICHIER_ORGANISATION = DOSSIER / "demo_organisation.json"
MARQUE = "Démo "
SCRIPT = DOSSIER / "jeu_synthetique.py"
# Deux instants du même trimestre civil (quatrième trimestre 2026) : les trois trimestres clos sont les trois premiers de 2026.
INSTANT_A = datetime(2026, 11, 10, 9, 30, tzinfo=timezone.utc)
INSTANT_B = datetime(2026, 12, 14, 17, 5, tzinfo=timezone.utc)


def demo():
    try:
        import demo as module  # noqa: E402
    except ModuleNotFoundError as erreur:
        raise AssertionError("tests/mothra_donnees/demo.py est absent (le jeu de démo n'est pas écrit) : " + str(erreur)) from erreur
    return module


def organisation() -> dict:
    assert FICHIER_ORGANISATION.is_file(), "tests/mothra_donnees/demo_organisation.json est absent"
    return json.loads(FICHIER_ORGANISATION.read_text(encoding="utf-8"))


def equipes_de(org: dict) -> list[str]:
    return [e for vs in org["value_streams"] for e in vs["equipes"]]


class OrganisationDeDemo(unittest.TestCase):
    """Scénario « Demo organisation » : un produit, quatre value streams (trois de trois équipes, un de quatre), treize noms distincts dont le témoin sans donnée, tous avec la marque."""

    def test_un_produit_quatre_value_streams_de_trois_equipes(self):
        # Témoin sans donnée (mothra-curve-gaps, R-20261116-09) : un seul value stream a quatre équipes, les trois autres en ont trois.
        org = organisation()
        self.assertIsInstance(org["produit"], str)
        self.assertEqual(len(org["value_streams"]), 4)
        tailles = sorted(len(vs["equipes"]) for vs in org["value_streams"])
        self.assertEqual(tailles, [3, 3, 3, 4], "trois équipes par value stream, sauf celui qui reçoit le témoin sans donnée (quatre)")

    def test_douze_noms_distincts_une_equipe_dans_un_seul_value_stream(self):
        noms = equipes_de(organisation())
        self.assertEqual(len(noms), 13)   # douze équipes plus le témoin sans donnée (mothra-curve-gaps)
        self.assertEqual(len(set(noms)), 13)

    def test_chaque_nom_porte_la_marque_de_fiction(self):
        org = organisation()
        for nom in [org["produit"], *[vs["nom"] for vs in org["value_streams"]], *equipes_de(org)]:
            self.assertTrue(nom.startswith(MARQUE) and len(nom) > len(MARQUE), nom)

    def test_les_equipes_du_module_sont_celles_du_fichier(self):
        self.assertEqual(set(demo().EQUIPES), set(equipes_de(organisation())))

    def test_les_equipes_du_jeu_sont_exactement_les_douze(self):   # treize depuis le témoin sans donnée (mothra-curve-gaps)
        equipes = {t["equipe"] for t in demo().construire(INSTANT_B) if t["equipe"]}
        self.assertEqual(equipes, set(equipes_de(organisation())))

    def test_cles_inventees_et_uniques(self):
        cles = [t["cle"] for t in demo().construire(INSTANT_B)]
        self.assertEqual(len(cles), len(set(cles)))
        for cle in cles:
            self.assertRegex(cle, r"^SYN-[1-9][0-9]*$")

    def test_les_cles_du_jeu_de_demo_ne_recoupent_pas_celles_du_jeu_temoin(self):
        import tranche1 as t1
        temoin = {t["cle"] for t in jeu.construire(INSTANT_B)} | {t["cle"] for t in t1.construire_tranche1(INSTANT_B)}
        self.assertFalse(temoin & {t["cle"] for t in demo().construire(INSTANT_B)})


class FausseConnexionSansEcriture:
    """Enregistre tout ; le test du refus exige qu'aucune écriture n'ait lieu."""

    def __init__(self):
        self.instructions: list[str] = []
        self.autocommit = False

    def transaction(self):
        return contextlib.nullcontext()

    def execute(self, sql, params=None):
        self.instructions.append(" ".join(sql.split()))
        return self

    def fetchone(self):
        return ("pmzilla_flow",)

    def fetchall(self):
        return []

    def close(self):
        pass

    def ecritures(self):
        return [s for s in self.instructions if re.match(r"(INSERT|DELETE|UPDATE|CREATE|DROP)\b", s)]


class NomSansMarqueRefuse(unittest.TestCase):
    """Scénario « Name without fiction mark » : sortie 2, le message nomme le nom, rien n'est écrit."""

    def lancer(self, org: dict):
        sys.path.insert(0, str(RACINE / "tests" / "db"))
        import garde_base_jetable as garde  # noqa: E402
        connexion = FausseConnexionSansEcriture()
        erreur = io.StringIO()
        env = {"DBTEST_PORT": "55432"}
        module = demo()
        with mock.patch.object(garde, "base_jetable_disponible", return_value=True), \
                mock.patch.object(module, "charger_organisation", return_value=org), \
                contextlib.redirect_stderr(erreur):
            code = jeu.main(["--profil", "demo"], env=env, connecter=lambda *a, **k: connexion)
        return code, erreur.getvalue(), connexion

    def test_un_nom_d_equipe_sans_la_marque_sort_2_et_n_ecrit_rien(self):
        org = organisation()
        org["value_streams"][0]["equipes"][0] = "Grumolin sans marque"
        code, erreur, connexion = self.lancer(org)
        self.assertEqual(code, 2)
        self.assertIn("jeu de démo : nom sans marque de fiction : Grumolin sans marque", erreur)
        self.assertEqual(connexion.ecritures(), [])

    def test_un_nom_de_value_stream_sans_la_marque_est_refuse_aussi(self):
        org = organisation()
        org["value_streams"][1]["nom"] = "Ferlune seule"
        code, erreur, connexion = self.lancer(org)
        self.assertEqual(code, 2)
        self.assertIn("jeu de démo : nom sans marque de fiction : Ferlune seule", erreur)
        self.assertEqual(connexion.ecritures(), [])


def finis(tickets, equipe, k, maintenant):
    return [t for t in lecture.termines(tickets, equipe) if lecture.trimestre(t, maintenant) == k]


class QuatreTrimestres(unittest.TestCase):
    """Scénario « Four quarters at any load day » (DD4) : trois trimestres civils clos et le courant, mêmes éléments terminés quel que soit le jour."""

    def test_deux_instants_du_meme_trimestre_donnent_les_memes_elements_termines(self):
        a, b = demo().construire(INSTANT_A), demo().construire(INSTANT_B)
        def termines(tickets):
            return sorted((t["equipe"], t["cle"], t["resolu"], t["cree"]) for t in tickets if t["resolu"])
        self.assertTrue(termines(a))
        self.assertEqual(termines(a), termines(b))

    def test_chaque_equipe_a_des_termines_dans_chacun_des_trois_trimestres_clos(self):
        # Sauf le trimestre du milieu du témoin sans donnée, désigné par sa forme (fini au plus ancien et au plus récent, aucun au milieu) ; un seul.
        tickets = demo().construire(INSTANT_B)
        sans_milieu = [e for e in equipes_de(organisation())
                       if finis(tickets, e, 0, INSTANT_B) and finis(tickets, e, 2, INSTANT_B) and not finis(tickets, e, 1, INSTANT_B)]
        self.assertEqual(len(sans_milieu), 1, f"un seul témoin sans donnée : {sans_milieu}")
        for equipe in equipes_de(organisation()):
            for k in (0, 1, 2):
                if equipe in sans_milieu and k == 1:
                    continue
                self.assertGreaterEqual(len(finis(tickets, equipe, k, INSTANT_B)), 1, f"{equipe} : trimestre clos {k}")

    def test_chaque_equipe_a_des_ouverts_dans_le_trimestre_courant(self):
        tickets = demo().construire(INSTANT_B)
        debut = datetime(INSTANT_B.year, 3 * ((INSTANT_B.month - 1) // 3) + 1, 1, tzinfo=timezone.utc)
        for equipe in equipes_de(organisation()):
            ouverts = [t for t in tickets if t["equipe"] == equipe and t["resolu"] is None and t["type"] != "Epic"]
            self.assertTrue(ouverts, equipe)
            self.assertTrue(any(t["cree"] >= debut - timedelta(days=1) or t["maj"] >= debut for t in ouverts), f"{equipe} : aucun ouvert du trimestre courant")
            for t in ouverts:
                self.assertLessEqual(t["cree"], INSTANT_B)

    def test_aucun_termine_a_moins_de_cinq_jours_d_un_bord_de_trimestre(self):
        # DD4 : les éléments terminés des trois trimestres clos sont à au moins cinq jours de chaque bord, quel que soit le jour du chargement.
        for t in demo().construire(INSTANT_B):
            if not t["resolu"]:
                continue
            k = lecture.trimestre(t, INSTANT_B)
            if k not in (0, 1, 2):
                continue
            debut = lecture.t1.debut_trimestre(INSTANT_B, k + 1)
            fin = lecture.t1.debut_trimestre(INSTANT_B, k)
            self.assertGreaterEqual(t["resolu"] - debut, timedelta(days=5), t["cle"])
            self.assertGreaterEqual(fin - t["resolu"], timedelta(days=5), t["cle"])

    def test_dates_coherentes_et_jamais_dans_le_futur(self):
        for t in demo().construire(INSTANT_B):
            self.assertLessEqual(t["cree"], INSTANT_B, t["cle"])
            if t["resolu"]:
                self.assertGreaterEqual(t["resolu"], t["cree"], t["cle"])
                self.assertLessEqual(t["resolu"], INSTANT_B, t["cle"])


class EtatsDeLecture(unittest.TestCase):
    """DD5, scénario « Reading states shown on the demo profile » : une cellule masquée, un échantillon insuffisant, un verdict, d'après les définitions
    de lecture de test_tranche1.py ; les seuils ne sont jamais écrits dans le jeu."""

    def setUp(self):
        self.tickets = demo().construire(INSTANT_B)
        self.equipes = equipes_de(organisation())

    def test_les_transitions_d_engagement_entrent_dans_le_statut_pret_du_referentiel(self):
        import referentiel_synthetique as referentiel
        for t in self.tickets:
            if t["resolu"] and t["type"] in ("Story", "Task"):
                self.assertTrue(any(vers == referentiel.STATUT_PRET for _, _, vers in t["transitions"]), t["cle"])

    def test_au_moins_vingt_termines_par_equipe_et_trimestre_sauf_deux_cellules_temoins(self):
        petites = {}
        # Le trimestre du milieu du témoin sans donnée (mothra-curve-gaps) n'entre pas dans le compte : désigné par sa forme, jamais par son nom.
        sans_milieu = {e for e in self.equipes
                       if finis(self.tickets, e, 0, INSTANT_B) and finis(self.tickets, e, 2, INSTANT_B) and not finis(self.tickets, e, 1, INSTANT_B)}
        self.assertEqual(len(sans_milieu), 1, f"un seul témoin sans donnée : {sans_milieu}")
        for equipe in self.equipes:
            for k in (0, 1, 2):
                if equipe in sans_milieu and k == 1:
                    continue
                n = len(finis(self.tickets, equipe, k, INSTANT_B))
                if n < 20:
                    petites[(equipe, k)] = n
        self.assertEqual(sum(1 for n in petites.values() if n == 4), 1, f"une seule cellule équipe-trimestre de 4 termines : {petites}")
        equipes_petites = {equipe for equipe, _ in petites}
        self.assertLessEqual(len(equipes_petites), 2, f"au plus deux équipes sous 20 : {petites}")

    def test_une_cellule_masquee_une_equipe_d_echantillon_insuffisant_et_un_verdict(self):
        masquee = [(e, k) for e in self.equipes for k in (0, 1, 2) if 1 <= len(finis(self.tickets, e, k, INSTANT_B)) < lecture.SEUIL_MASQUAGE]
        self.assertTrue(masquee, "aucune cellule masquée (1 à 4 termines) sur les équipes de démo")
        verdicts = {e: lecture.verdict_h1(self.tickets, e) for e in self.equipes}
        self.assertIn("échantillon insuffisant", verdicts.values(), verdicts)
        self.assertTrue({"confirmé", "réfuté", "non tranché"} & set(verdicts.values()), verdicts)

    def test_aucun_titre_ni_description_dans_les_tickets(self):
        for t in self.tickets:
            self.assertFalse({"titre", "title", "description", "summary"} & set(t), t["cle"])


class EpicsRepartis(unittest.TestCase):
    """DD6, scénario « Epics distributed » : trois catégories par équipe, chacune avec des stories de la même équipe en enfant."""

    def test_chaque_equipe_a_une_epic_dans_chacune_des_trois_categories_avec_ses_stories(self):
        tickets = demo().construire(INSTANT_B)
        par_cle = {t["cle"]: t for t in tickets}
        enfants = defaultdict(list)
        for t in tickets:
            if t.get("parent") in par_cle:
                enfants[t["parent"]].append(t)
        # Sauf les stories de l'epic Done du témoin sans donnée (mothra-curve-gaps), désigné par sa forme : la story de l'epic finie est terminée au trimestre du milieu, où il n'a rien ; un seul.
        sans_milieu = [e for e in equipes_de(organisation())
                       if finis(tickets, e, 0, INSTANT_B) and finis(tickets, e, 2, INSTANT_B) and not finis(tickets, e, 1, INSTANT_B)]
        self.assertEqual(len(sans_milieu), 1, f"un seul témoin sans donnée : {sans_milieu}")
        for equipe in equipes_de(organisation()):
            for categorie in ("To Do", "In Progress", "Done"):
                epics = [t for t in tickets if t["type"] == "Epic" and t["equipe"] == equipe and t["categorie"] == categorie]
                self.assertTrue(epics, f"{equipe} : aucune epic {categorie}")
                if equipe in sans_milieu and categorie == "Done":
                    continue
                self.assertTrue(any(any(e["type"] == "Story" and e["equipe"] == equipe for e in enfants[epic["cle"]]) for epic in epics),
                                f"{equipe} : aucune story de l'équipe sous une epic {categorie}")

    def test_les_epics_ont_des_cles_syn_et_aucun_titre(self):
        for t in demo().construire(INSTANT_B):
            if t["type"] == "Epic":
                self.assertRegex(t["cle"], r"^SYN-[1-9][0-9]*$")
                self.assertFalse({"titre", "title", "description", "summary"} & set(t))


class ProfilDemoAvecBase(aide_base.AvecBase):
    """Lignes B : le profil de démo seul chargé dans la base jetable du test (sautées sans DBTEST_PORT, comme les autres tests avec base)."""

    def lancer(self):
        return subprocess.run([sys.executable, "-B", "-I", str(SCRIPT), "--profil", "demo"], capture_output=True, text=True,
                              env=dict(os.environ), stdin=subprocess.DEVNULL, timeout=300)

    def lire(self, requete):
        self.conn.rollback()
        self.conn.execute("SET ROLE pmzilla_mothra_views" if "FROM flow_app." in requete else "SET ROLE pmzilla_flow_views")
        try:
            return self.conn.execute(requete).fetchall()
        finally:
            self.conn.execute("RESET ROLE")

    def test_sortie_0_ligne_de_sortie_et_les_douze_equipes_seulement(self):
        fait = self.lancer()
        self.assertEqual(fait.returncode, 0, fait.stderr)
        self.assertRegex(fait.stdout, r"jeu de démo : [0-9]+ tickets chargés, 13 équipes, 4 value streams \(base jetable, port [0-9]+\)")
        self.conn.rollback()
        noms = {ligne[0] for ligne in self.conn.execute("SELECT name FROM flow.teams").fetchall()}
        self.assertEqual(noms, set(equipes_de(organisation())), "le mode démo charge les douze équipes et le témoin sans donnée (treize), aucune autre")

    def test_les_vues_montrent_une_cellule_masquee_et_aucune_cle(self):
        self.assertEqual(self.lancer().returncode, 0)
        lignes = self.lire("SELECT team, tickets FROM flow.v_team_status")
        self.assertTrue(lignes)
        self.assertTrue(any(ligne[1] is None for ligne in lignes), "au moins une cellule masquée (valeur absente) sur une équipe de démo")
        for vue in ("flow.v_team_status", "flow_app.v_team_status", "flow_app.v_team_lead_time_throughput", "flow_app.v_team_flow_inout"):
            self.assertNotIn("SYN-", repr(self.lire(f"SELECT * FROM {vue}")), vue)

    def test_les_epics_et_leurs_stories_sont_chargees_sans_cle_dans_les_vues(self):
        self.assertEqual(self.lancer().returncode, 0)
        self.conn.rollback()
        par_equipe = self.conn.execute(
            "SELECT t.name, i.status_category, count(*) FROM flow.issues i JOIN flow.teams t ON t.id = i.team_id "
            "WHERE i.type = 'Epic' GROUP BY 1, 2").fetchall()
        categories = defaultdict(set)
        for nom, categorie, n in par_equipe:
            categories[nom].add(categorie)
        for equipe in equipes_de(organisation()):
            self.assertEqual(categories[equipe], {"To Do", "In Progress", "Done"}, equipe)
        # Sauf l'epic Done du témoin sans donnée (mothra-curve-gaps), désigné par sa forme (fini au plus ancien et au plus récent trimestre clos, aucun au milieu) ; un seul.
        tickets = demo().construire(INSTANT_B)
        sans_milieu = [e for e in equipes_de(organisation())
                       if finis(tickets, e, 0, INSTANT_B) and finis(tickets, e, 2, INSTANT_B) and not finis(tickets, e, 1, INSTANT_B)]
        self.assertEqual(len(sans_milieu), 1, f"un seul témoin sans donnée : {sans_milieu}")
        orphelines = self.conn.execute(
            "SELECT t.name, e.status_category FROM flow.issues e LEFT JOIN flow.teams t ON t.id = e.team_id WHERE e.type = 'Epic' "
            "AND NOT EXISTS (SELECT 1 FROM flow.issues s WHERE s.parent_key = e.key)").fetchall()
        self.assertEqual([tuple(o) for o in orphelines], [(sans_milieu[0], "Done")],
                         "chaque epic a au moins une story en enfant, sauf une seule : l'epic Done du témoin sans donnée")


if __name__ == "__main__":
    unittest.main()
