"""
Lecture statique de la migration de la vue de l'attente de gouvernance des epics (conviction 2, tranche 0, tâche 3.1 ; conceptions D3, D5, D6, D19, D21 et D22).

    bash tests/run_all.sh flow_views

N'importe aucun module de base : lit seulement le texte de db/migrations/*_flow_epic_governance_wait.sql, de tests/db/matrice_droits.json et de contrats/vues.json. Les tests
avec base (la fonction des séjours et la vue sur un jeu inventé, les droits sous SET ROLE) sont dans tests/db/test_flow_epic_governance_wait.py, lancé par la CI locale
et par le dbtest de l'auteur.

Ce qui est tenu ici :
  - D3 : la vue lit la colonne et le drapeau de gouvernance d'un statut dans flow.ref_dw_statuses, l'ordre et le drapeau d'engagement des epics dans flow.ref_dw_columns, la date
    dans flow.ref_state, et aucune autre correspondance ; sans date de validation ou sans exactement une colonne d'engagement, aucun point d'engagement n'est calculé ;
  - D21 : une fonction SQL du schéma flow, qui ne lit aucune table et ne porte aucun nom de statut ; la vue l'appelle et ne calcule aucun séjour ;
  - D6 : les colonnes exactes, aucune colonne de statut, aucun nom, aucune clé, aucune équipe ; le masquage complémentaire est celui de flow.d2_a1n (aucune copie du premier D2) ;
    les trois comptes sont déclarés à la règle a1n comme une seule relation, jamais masqués colonne par colonne ; aucune sentinelle, aucun littéral de statut ;
  - D22 : EXECUTE et SELECT accordés aux seuls rôles de lecture des vues, déclarés dans la matrice des droits, rien d'autre au rôle des vues de Mothra.
Remplace : rien. Retrait : permanent tant que la vue existe.
"""
import json
import re
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
from test_contrat_vues import colonnes_du_select  # noqa: E402

DOSSIER = RACINE / "db" / "migrations"
VUE = "v_epic_governance_wait"
FONCTION = "flow.status_stays"
COLONNES = ["period", "epics_n", "skipped_governance_n", "truncated_history_n", "median_days", "p85_days", "median_share_pct", "p85_share_pct"]
COMPTES = ("epics_n", "skipped_governance_n", "truncated_history_n")
LITTERAUX_ADMIS = {"Epic", "quarter", "UTC", "pooled_year", 'YYYY"-Q"Q', *COMPTES}      # type, unité, fuseau, formats et noms des trois comptes : jamais un statut, une colonne ou un code
MATRICE = RACINE / "tests" / "db" / "matrice_droits.json"
CONTRAT = RACINE / "contrats" / "vues.json"


def migration() -> Path:
    candidats = sorted(DOSSIER.glob("*_flow_epic_governance_wait.sql"))
    assert len(candidats) == 1, "une migration *_flow_epic_governance_wait.sql est attendue (tâche 3.1)"
    return candidats[0]


def brut() -> str:
    return migration().read_text(encoding="utf-8")


def code() -> str:
    return re.sub(r"--[^\n]*", "", brut())


def definition_de_la_vue() -> str:
    trouve = re.search(rf"(?is)CREATE\s+VIEW\s+flow\.{VUE}\s+AS(.*?);\s*(?:\n|$)", code())
    assert trouve is not None, f"flow.{VUE} est créée par la migration"
    return trouve.group(1)


def definition_de_la_fonction():
    """(arguments, caractéristiques, corps) de `CREATE FUNCTION flow.status_stays(...) RETURNS TABLE (...) ... AS $$ corps $$`."""
    trouve = re.search(r"(?is)CREATE\s+FUNCTION\s+flow\.status_stays\s*\((.*?)\)\s*RETURNS\s+TABLE\s*\(.*?\)\s*(.*?)\bAS\s+\$\$(.*?)\$\$", brut())
    assert trouve is not None, "flow.status_stays est définie dans la migration"
    return trouve.group(1), trouve.group(2), trouve.group(3)


def tables_lues(texte: str) -> set:
    """Les noms qui suivent FROM ou JOIN, hors fonctions (nom suivi d'une parenthèse) et hors expressions de table (CTE) définies dans le texte."""
    ctes = set(re.findall(r"(?i)(?:\bWITH\s+(?:RECURSIVE\s+)?|,\s*)(\w+)\s*(?:\([^)]*\)\s*)?AS\s*\(", texte))
    trouves = re.findall(r"(?i)\b(?:FROM|JOIN)\s+((?:\w+\.)?\w+)(?!\s*\()(?=\s|$|;|\))", texte)
    return {t for t in trouves if t not in ctes}


class LaLectureDuReferentielDuCycle(unittest.TestCase):
    """D3 : la correspondance vient du référentiel du cycle, et d'aucune autre source."""

    def test_la_vue_lit_les_colonnes_et_les_drapeaux_dans_les_trois_tables_du_referentiel(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"flow\.ref_dw_statuses")
        self.assertRegex(v, r"\.column_name\b")
        self.assertRegex(v, r"\.is_governance\b")
        self.assertRegex(v, r"flow\.ref_dw_columns")
        # l'ordre des colonnes (`.position`) sert au point d'engagement seulement (D4) ; le tronquage ne se déduit plus de la première colonne (R-20261126-15 (3), R-20261126-19) ; un test ci-dessous le refuse
        self.assertRegex(v, r"\.is_epic_commitment\b")
        self.assertRegex(v, r"flow\.ref_state")
        self.assertRegex(v, r"\.mapping_validated_on\b")

    def test_aucune_autre_correspondance_aucun_autre_drapeau_aucun_reglage(self):
        v = definition_de_la_vue()
        lues = tables_lues(v)
        self.assertEqual({t for t in lues if t.startswith("flow.ref_")} | {t for t in lues if "epic_" in t},
                         {"flow.ref_dw_statuses", "flow.ref_dw_columns", "flow.ref_state", "flow.ref_not_done_resolutions"},   # + la liste des résolutions « non faites » (R-20261126-15 (2))
                         f"tables lues : {sorted(lues)}")
        for interdit in ("ref_flow_statuses", "ref_labels", "ref_cycles", "epic_status_roles", "epic_conviction_settings", "epic_nature_codes"):
            self.assertNotIn(interdit, v)
        for drapeau in ("is_ready", "is_start", "is_review_passed", "is_active", "commitment_flag", "column_role"):
            self.assertNotRegex(v, rf"\b{drapeau}\b", f"le point d'engagement ne se déduit d'aucun autre drapeau : {drapeau}")

    def test_sans_date_de_validation_ou_sans_une_seule_colonne_d_engagement_aucun_point_n_est_calcule(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"mapping_validated_on\s+IS\s+NOT\s+NULL")
        self.assertRegex(v, r"n_engagement\s*=\s*1\b")
        self.assertRegex(v, r"(?i)count\(\*\)[^;]*is_epic_commitment|is_epic_commitment[^;]*count\(\*\)")


class LaLimiteDeLHistoriqueEtLesResolutionsNonFaites(unittest.TestCase):
    """R-20261126-15 (2) et (3), précisé par R-20261126-19 : le tronquage vient de la date de début réelle de l'historique en base, les résolutions « non faites »
    d'une table du référentiel ; jamais une durée d'un an, jamais la première colonne, jamais une liste en dur."""

    def test_la_limite_est_la_plus_ancienne_transition_de_la_base(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"(?is)min\(\s*\w+\.transitioned_at\s*\)[^()]*FROM\s+flow\.transitions\b")
        self.assertRegex(v, r"(?is)\.created_at\s*>=\s*\(\s*SELECT\s+\w+\.debut\s+FROM\s+limite\b", "un epic complet est créé au plus tôt à la limite : sa création n'est pas antérieure")

    def test_aucune_duree_d_un_an_en_dur_pour_ce_calcul(self):
        v = definition_de_la_vue()
        for motif in (r"(?i)\binterval\b", r"(?i)\byears?\b", r"(?i)\b12\s+months?\b", r"\b365\b", r"\b366\b", r"(?i)\bmake_interval\b"):
            self.assertNotRegex(v, motif)

    def test_la_premiere_colonne_du_referentiel_ne_sert_plus_a_juger_le_tronquage(self):
        v = definition_de_la_vue()
        self.assertNotRegex(v, r"(?i)\bmin\(\s*\w+\.position\s*\)")
        self.assertNotRegex(v, r"(?i)\bpremiere\b")
        tronquage = v[v.index("limite AS"):v.index("points AS")]       # le seul calcul du tronquage : la position ne doit pas y servir (le point d'engagement la lit, D4)
        self.assertNotRegex(tronquage, r"(?i)\.position\b")
        self.assertRegex(v, r"(?i)\.position\b", "le point d'engagement lit l'ordre des colonnes : la colonne d'engagement ou toute colonne postérieure (D4)")

    def test_la_vue_ecarte_les_epics_resolus_non_faits_par_la_table_du_referentiel(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"flow\.ref_not_done_resolutions")
        self.assertRegex(v, r"(?is)NOT\s+EXISTS\s*\(\s*SELECT\s+1\s+FROM\s+flow\.ref_not_done_resolutions\b.*?\.resolution\b")
        self.assertRegex(v, r"(?i)lower\(\s*btrim\(\s*\w+\.resolution\s*\)\s*\)")

    def test_la_migration_cree_la_table_avec_les_droits_du_referentiel_et_aucune_resolution_n_est_ecrite(self):
        c = code()
        self.assertRegex(c, r"(?is)CREATE\s+TABLE\s+flow\.ref_not_done_resolutions\s*\(\s*resolution\s+text\s+PRIMARY\s+KEY\s+CHECK\s*\(\s*btrim\(resolution\)\s*<>\s*''\s*\)\s*\)")
        self.assertRegex(c, r"(?is)CREATE\s+UNIQUE\s+INDEX\s+\w+\s+ON\s+flow\.ref_not_done_resolutions\s*\(\s*lower\(btrim\(resolution\)\)\s*\)")
        self.assertRegex(c, r"(?is)REVOKE\s+ALL\s+ON\s+flow\.ref_not_done_resolutions\s+FROM\s+PUBLIC,\s*pmzilla_flow,\s*pmzilla_flow_ro,\s*pmzilla_flow_views,\s*pmzilla_quality_views,\s*pmzilla_mothra_views")
        self.assertRegex(c, r"(?is)GRANT\s+SELECT,\s*INSERT,\s*DELETE\s+ON\s+flow\.ref_not_done_resolutions\s+TO\s+pmzilla_flow\s*;")
        self.assertRegex(c, r"(?is)GRANT\s+SELECT\s+ON\s+flow\.ref_not_done_resolutions\s+TO\s+pmzilla_flow_ro\s*;")
        self.assertNotRegex(c, r"(?is)INSERT\s+INTO\s+flow\.ref_not_done_resolutions", "la migration n'écrit aucune résolution : le chargeur seul l'écrit")

    def test_aucun_droit_sur_la_table_pour_les_roles_des_vues(self):
        c = code()
        for role in ("pmzilla_flow_views", "pmzilla_mothra_views"):
            self.assertNotRegex(c, rf"(?is)GRANT\b[^;]*\bON\s+flow\.ref_not_done_resolutions\b[^;]*\bTO\b[^;]*\b{role}\b")


class LaFonctionDesSejours(unittest.TestCase):
    """D21 : une fonction pure du schéma flow, appelée par la vue, qui ne calcule aucun séjour à sa place."""

    def test_pure_immutable_parallel_safe_chemin_ferme_sans_definer(self):
        _, caracteristiques, _ = definition_de_la_fonction()
        c = re.sub(r"\s+", " ", caracteristiques)
        self.assertRegex(c, r"(?i)IMMUTABLE PARALLEL SAFE SET search_path = pg_catalog, pg_temp")
        self.assertRegex(c, r"(?i)LANGUAGE (sql|plpgsql)")
        self.assertNotRegex(c, r"(?i)SECURITY\s+DEFINER")

    def test_elle_ne_lit_aucune_table_et_ne_porte_aucun_nom_de_statut(self):
        _, _, corps = definition_de_la_fonction()
        self.assertEqual(tables_lues(corps), set(), "aucune lecture de table dans le corps")
        self.assertNotRegex(corps, r"\b(?:flow|quality|public|mothra)\.\w+")
        self.assertEqual(re.findall(r"'[^']*'", corps), [], "aucun littéral : un statut lui arrive en entrée, jamais par son nom")
        self.assertNotRegex(corps, r"(?i)\b(INSERT\s+INTO|UPDATE\s+\w|DELETE\s+FROM|TRUNCATE|EXECUTE|CREATE\s)")

    def test_la_vue_l_appelle_et_ne_calcule_aucun_sejour(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"flow\.status_stays\s*\(")
        self.assertNotRegex(v, r"(?i)\b(lead|lag)\s*\(", "aucune fenêtre d'entrée et de sortie dans la vue")
        self.assertNotRegex(v, r"\bentered_at\b", "la vue ne lit pas l'entrée d'un séjour : elle n'en calcule aucune durée")
        self.assertNotRegex(v, r"\bleft_at\s*-|-\s*\w+\.left_at\b", "aucune différence de dates de séjour dans la vue")

    def test_la_fonction_est_la_seule_a_etre_creee_avec_la_vue(self):
        creees = re.findall(r"(?i)CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+(flow\.\w+)", code())
        self.assertEqual(creees, [FONCTION])
        vues = re.findall(r"(?i)CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+(flow\.\w+)", code())
        self.assertEqual(vues, [f"flow.{VUE}"])


class LesColonnesEtLeMasquage(unittest.TestCase):
    """D6 : les colonnes de la vue, le masquage complémentaire de la règle a1n et la relation des trois comptes."""

    def test_les_colonnes_sont_exactement_celles_de_d6_et_aucune_ne_nomme_un_statut_une_cle_ou_une_equipe(self):
        noms = []
        for element in colonnes_du_select(definition_de_la_vue()):
            alias = re.search(r"(?is)\bAS\s+(\w+)\s*$", element)
            noms.append(alias.group(1) if alias else element.split(".")[-1].strip())
        self.assertEqual(noms, COLONNES)
        for nom in noms:
            for mot in ("status", "team", "key", "title", "person", "name", "code", "column"):
                self.assertNotIn(mot, nom, nom)

    def test_la_vue_n_a_aucun_litteral_de_statut_aucune_sentinelle(self):
        trouves = set(re.findall(r"'([^']*)'", definition_de_la_vue()))
        self.assertLessEqual(trouves, LITTERAUX_ADMIS, f"littéraux hors de la liste admise : {sorted(trouves - LITTERAUX_ADMIS)}")
        self.assertNotRegex(brut(), r"SYN-|SENTINELLE")

    def test_le_masquage_complementaire_est_celui_de_d2_a1n_sans_copie_du_premier_d2(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"flow\.d2_a1n\s*\(")
        for ancien in ("retard_d2", "photo_masque", "cycle_masque", "propager_bornes"):
            self.assertNotIn(ancien, code(), f"la règle du premier D2 ou celle d'un autre sujet : {ancien}")
        self.assertNotRegex(code(), r"(?i)haut_infini|\bbas\s*:=")                  # le contrôle de A1 est celui de flow.d2_a1n, jamais une copie

    def test_les_trois_comptes_sont_declares_a_la_regle_a1n_comme_une_seule_relation(self):
        ligne = re.search(r"(?m)^--\s*RELATION-A1N\s+(.+)$", brut())
        self.assertIsNotNone(ligne, "une ligne `-- RELATION-A1N …` dans l'en-tête de la migration")
        self.assertEqual(re.findall(r"\w+", ligne.group(1).split("=")[0]), list(COMPTES))
        v = definition_de_la_vue()
        tableau = re.search(r"(?is)ARRAY\s*\[\s*'epics_n'\s*,\s*'skipped_governance_n'\s*,\s*'truncated_history_n'\s*\]", v)
        self.assertIsNotNone(tableau, "les trois comptes dans un seul tableau de la relation")
        self.assertRegex(v, r"(?i)\bunnest\s*\(\s*ARRAY\s*\[\s*'epics_n'")

    def test_aucun_compte_n_est_masque_colonne_par_colonne(self):
        v = definition_de_la_vue()
        for compte in COMPTES:
            self.assertNotRegex(v, rf"(?i)mask_count\w*\(\s*{compte}\b")
            self.assertNotRegex(v, rf"(?i)CASE\s+WHEN\s+{compte}\s*(>=|<)")
        for appel in re.findall(r"(?is)\bmask_count\w*\s*\(\s*(.{0,20})", v):                 # le gabarit du contrat : mask_count(CASE WHEN <visibilité> THEN … END)
            self.assertRegex(appel, r"(?i)^CASE\s+WHEN")

    def test_les_comptes_du_contrat_sont_masques_dans_la_forme_que_lit_le_test_du_contrat(self):
        elements = colonnes_du_select(definition_de_la_vue())
        for compte in COMPTES:
            self.assertTrue(any(re.match(r"(?is)flow\.mask_count\(\s*CASE\s+WHEN\b.*\bEND\s*\)\s+AS\s+" + compte + r"$", e) for e in elements), compte)
        for stat in COLONNES[4:]:
            self.assertTrue(any(re.match(r"(?is)CASE\s+WHEN\b(?:(?!\bELSE\b).)*\bEND\s+AS\s+" + stat + r"$", e) for e in elements), stat)

    def test_la_population_de_d5_le_trimestre_du_point_d_engagement_et_l_annee_groupee(self):
        v = definition_de_la_vue()
        self.assertRegex(v, r"(?i)date_trunc\(\s*'quarter'")
        self.assertIn("'pooled_year'", v)
        self.assertRegex(v, r"(?i)\btruncated_history_n\b")
        self.assertRegex(v, r"(?i)\bskipped_governance_n\b")


class LesDroits(unittest.TestCase):
    """D22 : les rôles de lecture reçoivent la vue et les fonctions, rien d'autre ; la matrice des droits le déclare."""

    def test_la_migration_n_accorde_que_la_vue_et_la_fonction_aux_deux_roles_des_vues(self):
        c = code()
        accords = re.findall(r"(?is)GRANT\s+(\w+)\s+ON\s+(.*?)\s+TO\s+([^;]+);", c)
        decrits = sorted((droit, re.sub(r"\s+", " ", objet).strip(), tuple(sorted(r.strip() for r in roles.split(",")))) for droit, objet, roles in accords)
        voulus = sorted([
            ("SELECT", "flow.ref_not_done_resolutions", ("pmzilla_flow_ro",)),     # la table des résolutions « non faites » : lecture seule, jamais un rôle des vues (R-20261126-15 (2))
            ("SELECT", f"flow.{VUE}", ("pmzilla_flow_views", "pmzilla_mothra_views")),
            ("EXECUTE", "FUNCTION flow.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer)", ("pmzilla_mothra_views",)),
            ("EXECUTE", "FUNCTION flow.status_stays(timestamp with time zone, text, timestamp with time zone[], text[], text[])", ("pmzilla_flow_views", "pmzilla_mothra_views")),
        ])
        self.assertEqual(decrits, voulus)
        self.assertNotRegex(c, r"(?i)GRANT\s+(?!SELECT|EXECUTE)\w+")
        self.assertNotRegex(c, r"(?i)\bTO\s+PUBLIC\b")
        for table in ("ref_dw_statuses", "ref_dw_columns", "ref_state"):
            self.assertNotRegex(c, rf"(?i)GRANT[^;]*flow\.{table}")

    def test_la_matrice_declare_la_vue_et_les_deux_fonctions_pour_le_role_des_vues_de_mothra_et_rien_d_autre(self):
        matrice = json.loads(MATRICE.read_text(encoding="utf-8"))
        flow = matrice["relations"]["flow"]["objets"]
        self.assertEqual(flow[VUE], {"pmzilla_flow_views": ["SELECT"], "pmzilla_mothra_views": ["SELECT"]})
        fonctions = matrice["fonctions"]
        self.assertEqual(fonctions[FONCTION], {"pmzilla_flow_views": ["EXECUTE"], "pmzilla_mothra_views": ["EXECUTE"]})
        self.assertEqual(fonctions["flow.d2_a1n"].get("pmzilla_mothra_views"), ["EXECUTE"])
        for table in ("ref_dw_statuses", "ref_dw_columns", "ref_state", "epic_conviction_settings", "epic_nature_codes"):
            self.assertNotIn("pmzilla_mothra_views", flow.get(table, {}), table)
        lues = {nom for nom, droits in flow.items() if "pmzilla_mothra_views" in droits}
        self.assertEqual(lues & {n for n in flow if n.startswith("ref_")}, set(), "aucune table du référentiel pour le rôle des vues de Mothra")

    def test_le_contrat_porte_la_vue_dans_le_genre_flow_sans_colonne_de_statut(self):
        contrat = {v["name"]: v for v in json.loads(CONTRAT.read_text(encoding="utf-8"))["views"]}
        vue = contrat[VUE]
        self.assertEqual((vue["schema"], vue["roleKind"]), ("flow", "flow"))
        self.assertEqual(vue["countColumns"], list(COMPTES))
        self.assertEqual(vue["plainColumns"], ["period"])
        self.assertEqual(vue["maskableColumns"], COLONNES[4:])


if __name__ == "__main__":
    unittest.main()
