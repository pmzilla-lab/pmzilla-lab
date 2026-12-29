"""
Sous-commande masked-cell-keys de tools/flow_views.py (change masking-cross-measure, tâche 1.1 ; spec jira-flow-views, exigence « The key command prints the cells on the test
database only » ; design D1, D2 ; R-20261216-44).

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -v

Sans base : la lecture des vues est simulée (comme tests/flow_views/test_masked_cells.py), le test de la garde pose l'environnement. Écrit depuis la spécification seule, rouge avant le code
(la sous-commande n'existe pas : argparse sort en 2).

Formes supposées (à confirmer par la revue) :
  - ligne imprimée, forme fixe quelle que soit la langue : `cle <vue> <colonne> <empreinte 64 hexadécimaux minuscules> masquee|publiee` ;
  - les colonnes de regroupement par vue sont le dictionnaire `COLONNES_GROUPEMENT` (vue -> tuple) de tools/flow_views.py, une liste unique ;
  - un refus de la garde : code 9, phrase sur l'erreur standard, `lire` jamais appelée (aucune connexion) ;
  - la garde lit l'environnement du processus (`os.environ`), dedans comme dehors d'une session.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from test_masked_cells import COLONNES, GROS, IDENTIFIANTS, NOM_DISTINCTIF, PETIT, lecture, lignes_de  # noqa: E402

# Les trois vues du cycle, retirées avec la page de préparation d'un cycle (hydra#37, R38 a du 17/12 : la garde 38.3 et les trois vues partent ensemble ; comme CHEMINS_MASQUAGE_RETIRES).
VUES_CYCLE_RETIREES = ("v_cycle_keys", "v_cycle_summary", "v_cycle_columns")
# Les seize vues qui restent, nommées : aucune ne doit sortir de la liste (la couverture n'est pas affaiblie).
VUES_RESTANTES = {
    "v_team_status", "v_team_open_age", "v_team_dependencies", "v_teams", "v_team_jira_ids", "v_team_fix_version_share",
    "v_version_quality_photo", "v_team_fix_version_lag", "quality_by_team", "quality_coverage_by_team", "quality_by_product",
    "v_task_without_team_share", "v_team_ready_queue", "v_team_blocked_share", "v_unplanned_share", "v_team_delivery_fields_coverage",
    "v_team_backlog_age", "v_team_unplanned_share",
}
LIGNE_CLE = re.compile(r"^cle (\w+) (\w+) ([0-9a-f]{64}) (masquee|publiee)$")
VARIABLES = ("CLAUDECODE", "DBTEST_PORT", "PMZILLA_LAB_DB_PORT", "PMZILLA_LAB_DB_URL")
BASE_JETABLE = {"DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432"}
REFUS = {"fr": "flow_views : clés des cellules refusées hors de la base de test (garde des données réelles)",
         "en": "flow_views: cell keys refused outside the test database (real-data guard)"}


def lancer(argv, env=None, lire=None, marque=True):
    """Lance fv.main avec l'environnement donné (les variables de la base sont retirées d'abord) ; rend (code, sortie, erreur, lire simulée)."""
    sortie, erreur = io.StringIO(), io.StringIO()
    propre = {k: v for k, v in os.environ.items() if k not in VARIABLES}
    propre.update(env or {})
    simulee = mock.Mock(side_effect=lire or lecture())
    # la lecture de la marque dans la base (tools/db.py, marque_jetable_lue ; change test-strategy-test-database-mark) est une doublure : aucune connexion
    with mock.patch.dict(os.environ, propre, clear=True), mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), \
            mock.patch.object(fv.db, "marque_jetable_lue", create=True, return_value=marque), mock.patch.object(fv, "lire", simulee), contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(argv)
    return code, sortie.getvalue(), erreur.getvalue(), simulee


def cles(env=None, lire=None, langue="fr"):
    code, sortie, erreur, _ = lancer(["--language", langue, "masked-cell-keys"], env=env or BASE_JETABLE, lire=lire)
    return code, sortie, erreur


class ClesDUneVue(unittest.TestCase):
    def test_chaque_ligne_a_la_forme_fixe_et_la_vue_servie_a_ses_cles(self):
        """Scénario « Keys of a view » : chaque ligne a la forme `cle <vue> <colonne> <64 hexadécimaux> masquee|publiee` ; v_team_status, servie, a une ligne par cellule comptée."""
        code, sortie, erreur = cles()
        self.assertEqual(code, 5, erreur)      # 5 tant que des vues sont refusées ; passe à 0 quand la liste est vidée (levée du refus), jamais 6 (masking-code-six-remnants, D3)
        lignes = [l for l in sortie.splitlines() if l.startswith("cle ")]
        self.assertTrue(lignes, sortie)
        for ligne in lignes:
            self.assertRegex(ligne, LIGNE_CLE)
        etat = [l for l in lignes if l.split()[1] == "v_team_status"]
        self.assertEqual(len(etat), 2, etat)          # une colonne comptée (tickets) x deux lignes de la vue
        self.assertEqual({l.split()[2] for l in etat}, {"tickets"})

    def test_la_cellule_a_deux_unites_est_masquee_la_grosse_est_publiee(self):
        """Une cellule sous le seuil porte `masquee`, une grosse `publiee` (même règle que masked-cells : `masquer_vue` est appelée, aucune règle copiée)."""
        _, sortie, _ = cles()
        etats = sorted(l.split()[4] for l in sortie.splitlines() if l.startswith("cle v_team_status "))
        self.assertEqual(etats, ["masquee", "publiee"])

    def test_la_forme_ne_depend_pas_de_la_langue(self):
        """D2 : « fixed form independent of --language »."""
        self.assertEqual([l for l in cles(langue="fr")[1].splitlines() if l.startswith("cle ")], [l for l in cles(langue="en")[1].splitlines() if l.startswith("cle ")])

    def test_l_empreinte_ne_porte_que_le_regroupement_jamais_un_compte(self):
        """D1 : « A count or a statistic never enters a digest » : les mêmes lignes de regroupement avec d'autres comptes donnent les mêmes empreintes."""
        a = sorted(l.split()[3] for l in cles(lire=lecture(gros=913, petit=2))[1].splitlines() if l.startswith("cle v_team_status "))
        b = sorted(l.split()[3] for l in cles(lire=lecture(gros=777, petit=3))[1].splitlines() if l.startswith("cle v_team_status "))
        self.assertEqual(a, b)

    def test_deux_lignes_de_regroupement_distinctes_ont_deux_empreintes(self):
        _, sortie, _ = cles()
        empreintes = [l.split()[3] for l in sortie.splitlines() if l.startswith("cle v_team_status ")]
        self.assertEqual(len(set(empreintes)), 2)

    def test_l_empreinte_est_un_sha256_du_tableau_json_des_valeurs_de_regroupement(self):
        """D1 : SHA-256 hexadécimal du tableau JSON des valeurs de regroupement, dans l'ordre des colonnes de regroupement, chaque valeur écrite en texte. La mise en forme exacte du JSON
        (séparateurs) n'est pas figée par la spec : on accepte les deux formes usuelles de json.dumps."""
        valeurs = [NOM_DISTINCTIF, "Story", "Done", "Closed"]
        admises = {hashlib.sha256(json.dumps(valeurs, ensure_ascii=ea, separators=sep).encode("utf-8")).hexdigest()
                   for ea in (False, True) for sep in (None, (",", ":"))}
        empreintes = {l.split()[3] for l in cles()[1].splitlines() if l.startswith("cle v_team_status ")}
        self.assertTrue(empreintes & admises, "aucune empreinte ne correspond au SHA-256 du tableau JSON des valeurs de regroupement")


class SansValeur(unittest.TestCase):
    def test_aucun_nom_aucun_identifiant_aucune_valeur_n_est_imprime(self):
        """Scénario « No value printed » : ni le nom d'équipe distinctif, ni les identifiants, ni les valeurs de compte du jeu."""
        for langue in ("fr", "en"):
            _, sortie, erreur = cles(langue=langue)
            for interdit in (NOM_DISTINCTIF, *IDENTIFIANTS, str(GROS), "Closed", "Story"):
                self.assertNotIn(interdit, sortie + erreur, interdit)


class MemeCompteQueMaskedCells(unittest.TestCase):
    def test_par_vue_et_colonne_les_lignes_masquees_egalent_les_cellules_masquees(self):
        """Scénario « Same count as masked-cells » : pour chaque vue et chaque colonne, le nombre de lignes `masquee` égale le compte de masked-cells, et le total des lignes celui des cellules."""
        _, sortie_mc, _, _ = lancer(["--language", "en", "masked-cells"], env=BASE_JETABLE)
        attendu = {}
        for m in re.finditer(r"^view (\w+), column (\w+): (\d+) masked cells out of (\d+)$", sortie_mc, re.M):
            attendu[(m.group(1), m.group(2))] = (int(m.group(3)), int(m.group(4)))
        self.assertTrue(attendu)
        # Une ligne par cellule comptée (spec) : une colonne sans cellule (0 sur 0) n'a aucune ligne, donc aucune entrée.
        attendu = {k: v for k, v in attendu.items() if v[1] > 0}
        self.assertTrue(attendu)
        _, sortie, _ = cles()
        vus = {}
        for ligne in sortie.splitlines():
            m = LIGNE_CLE.match(ligne)
            if m:
                masquees, total = vus.get((m.group(1), m.group(2)), (0, 0))
                vus[(m.group(1), m.group(2))] = (masquees + (m.group(4) == "masquee"), total + 1)
        self.assertEqual(vus, attendu)

    def test_les_codes_de_sortie_sont_ceux_de_masked_cells(self):
        code_cles = lancer(["masked-cell-keys"], env=BASE_JETABLE)[0]
        code_mc = lancer(["masked-cells"], env=BASE_JETABLE)[0]
        self.assertEqual(code_cles, code_mc)


class GardeBaseDeTest(unittest.TestCase):
    """Scénarios « Real database refused » et « Standard port refused » (D2 : la règle de session_sans_base_jetable, dedans et dehors d'une session)."""

    def refuse(self, env, langue="fr"):
        code, sortie, erreur, simulee = lancer(["--language", langue, "masked-cell-keys"], env=env)
        self.assertEqual(code, 9, (sortie, erreur))
        self.assertEqual(sortie, "", "aucune clé imprimée")
        self.assertIn(REFUS[langue], erreur)
        simulee.assert_not_called()      # aucune connexion, aucune lecture

    def test_sans_repere_hors_session_le_code_9_sans_connexion(self):
        self.refuse({})
        self.refuse({}, langue="en")

    def test_port_standard_refuse(self):
        self.refuse({"DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432"})

    def test_port_de_connexion_different_du_repere_refuse(self):
        self.refuse({"DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55433"})

    def test_repere_mal_forme_refuse(self):
        self.refuse({"DBTEST_PORT": "055432", "PMZILLA_LAB_DB_PORT": "055432"})
        self.refuse({"DBTEST_PORT": "55432x", "PMZILLA_LAB_DB_PORT": "55432x"})

    def test_adresse_sur_un_autre_port_refusee(self):
        self.refuse({**BASE_JETABLE, "PMZILLA_LAB_DB_URL": "postgresql://u@127.0.0.1:5432/pmzilla"})

    def test_dans_une_session_sans_repere_refuse_aussi(self):
        self.refuse({"CLAUDECODE": "1"})

    def test_base_jetable_dehors_ou_dedans_d_une_session_est_servie(self):
        """Contre-épreuve : repère et port égaux hors 5432 : la commande sert, dehors comme dedans une session."""
        for env in (BASE_JETABLE, {**BASE_JETABLE, "CLAUDECODE": "1"}, {**BASE_JETABLE, "PMZILLA_LAB_DB_URL": "postgresql://u@127.0.0.1:55432/pmzilla"}):
            code, sortie, erreur, simulee = lancer(["masked-cell-keys"], env=env)
            self.assertEqual(code, 5, (env, erreur))      # 5 tant que des vues sont refusées ; passe à 0 quand la liste est vidée (levée du refus), jamais 6 (masking-code-six-remnants, D3)
            self.assertTrue(simulee.called)

    def test_base_sur_le_bon_port_sans_la_marque_refusee_sans_lecture_de_vue(self):
        # scénario « Cell keys without the mark » : code 9, aucune clé imprimée, aucune vue lue
        code, sortie, erreur, simulee = lancer(["masked-cell-keys"], env=BASE_JETABLE, marque=False)
        self.assertEqual(code, 9, (sortie, erreur))
        self.assertEqual(sortie, "")
        self.assertIn(REFUS["fr"], erreur)
        simulee.assert_not_called()

    def test_la_garde_precede_les_autres_sous_commandes_sans_les_changer(self):
        """`masked-cells` n'est pas soumise à la garde (non-régression) : sans repère elle sert encore."""
        code, _, erreur, _ = lancer(["masked-cells"], env={})
        self.assertNotEqual(code, 9, erreur)


class ColonnesDeRegroupement(unittest.TestCase):
    def test_une_liste_unique_couvre_les_vingt_vues(self):
        """D1 : « The grouping columns of each of the views are one tuple per view in tools/flow_views.py (one list, never copied) ». Les 23 vues d'avant le retrait
        devenues 20 : les trois vues du cycle sont retirées (hydra#37, R38 a, décision de l'auteur du 17/12) ; aucune des 20 autres ne sort de la liste."""
        groupement = getattr(fv, "COLONNES_GROUPEMENT", None)
        self.assertIsInstance(groupement, dict)
        self.assertEqual(set(groupement), set(fv.VUES))
        self.assertEqual(len(fv.VUES), 18)      # masking-optional, D9 : cinq vues sans lecteur retirées
        self.assertEqual(len(set(fv.VUES)), 18)
        self.assertFalse(set(fv.VUES) & set(VUES_CYCLE_RETIREES), "une vue du cycle retirée est revenue dans la liste")
        self.assertEqual(set(fv.VUES), VUES_RESTANTES, "une des seize vues restantes est sortie de la liste, ou une vue y est entrée")
        for vue, colonnes in groupement.items():
            self.assertIsInstance(colonnes, tuple, vue)

    def test_pour_une_vue_du_contrat_les_colonnes_egalent_plain_columns(self):
        """Scénario « Grouping columns of a contract view » : le tuple de la vue égale ses `plainColumns` de contrats/vues.json."""
        contrat = json.loads((RACINE / "contrats" / "vues.json").read_text(encoding="utf-8"))["views"]
        groupement = getattr(fv, "COLONNES_GROUPEMENT", {})
        self.assertTrue(contrat)
        # masking-optional D9 : le contrat nomme les vues de flow_app ; quatre d'entre elles ont quitté le lecteur des sessions (tâches 5.1 et 5.3), liste fermée.
        self.assertEqual({v["name"] for v in contrat} - set(fv.VUES),
                         {"v_team_lead_time_throughput", "v_team_flow_inout", "v_epic_governance_wait", "v_wip_flow_weekly",
                          "v_wip_age_monthly", "v_wip_cycle_time_reference", "v_wip_cycle_time_monthly"})   # mothra-conviction-wip-age, tranche 1, task 9.2: in flow_app only (closed list aligned, R-20261116-09)
        for vue in [v for v in contrat if v["name"] in fv.VUES]:
            with self.subTest(vue["name"]):
                self.assertEqual(tuple(groupement[vue["name"]]), tuple(vue["plainColumns"]))

    def test_le_regroupement_ne_contient_aucune_colonne_de_compte(self):
        groupement = getattr(fv, "COLONNES_GROUPEMENT", {})
        self.assertTrue(groupement)
        for vue, colonnes in groupement.items():
            self.assertFalse(set(colonnes) & set(fv.COLONNES_COMPTE), vue)


if __name__ == "__main__":
    unittest.main()
