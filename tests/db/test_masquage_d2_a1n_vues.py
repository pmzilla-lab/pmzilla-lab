"""Les deux migrations de la correction de D2 contre une base jetable (change masking-sums, groupe 25, tâche 25.4 ; conception D19, « SQL: one function, one copy in the
quality schema », « Who executes the two functions », « Reserved name », « Marker », « Refusals kept » condition 1 (b)).

    bash tools/dbtest.sh db        (passe de l'auteur : les modules de tests/db ne sont pas lancés par une session)

La lecture statique des deux migrations est dans tests/flow_views/test_masquage_d2_a1n_statique.py. Ici, sur la base jetable migrée (toutes les migrations du dépôt) :
  - les cas X43 à X46 et X22 de contrats/ contre les vues (parité avec masquer_vue pour le retard) ;
  - le marqueur flow.masking_version() à 3 ;
  - le nom '(produit)' refusé par le CHECK sur les lignes de la photo et sur flow.teams (R-20261122-16) ;
  - EXECUTE de chaque fonction : accordé aux seuls lecteurs déclarés, refusé à PUBLIC et à tout autre rôle (aucun droit entre schémas) ;
  - chaque lecteur déclaré lit ses vues après les deux migrations (SET ROLE, aucune erreur de droit insuffisant) ;
  - la lecture du catalogue de la garde donne l'empreinte du lecteur, sous le rôle des vues de chaque schéma ;
  - les deux fonctions donnent les mêmes résultats sur une grille de relations ;
  - la parité exhaustive de la fonction du retard avec `_regle_ligne` sur les 142 505 lignes de F1.
Rouge tant que les migrations des tâches 27.1 et 27.2 n'existent pas. Données inventées. Remplace : rien. Retrait : la parité et les droits sont permanents tant que
les fonctions existent.

Signature de la fonction (tâche 27.1) : `d2_a1n(total bigint, termes bigint[], visibles boolean[], bas bigint[], haut bigint[], seuil integer) RETURNS boolean[]`, une valeur par
terme, vraie quand le terme est publié après la règle (haut NULL : aucune borne haute) ; le total n'est jamais masqué par la règle. Une seule fonction d'adaptation, `appeler`,
porte cette signature (le profil supposé à la tâche 25.4 n'avait pas les visibilités d'avant la règle, que D3 et D5-c rendent nécessaires).
"""
import json
import unittest
from pathlib import Path

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402
import test_flow_version_photo_views as photo   # noqa: E402
import test_masquage_somme_vues as somme   # noqa: E402
import test_quality_masking as qm   # noqa: E402
import flow_views as fv         # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SEUIL = fv.PLANCHER
LECTEURS = {"flow.d2_a1n": {"pmzilla_flow_views", "pmzilla_mothra_views"},      # + pmzilla_mothra_views : migration du lot A2 du cycle, R-20261124-50 A1 (élément ajouté, R-20261116-09)
            "quality.d2_a1n": {"pmzilla_quality", "pmzilla_quality_ro", "pmzilla_quality_views"}}
ROLES = ("pmzilla_flow", "pmzilla_flow_ro", "pmzilla_flow_views", "pmzilla_mothra", "pmzilla_mothra_views", "pmzilla_quality", "pmzilla_quality_ro",
         "pmzilla_quality_views", "pmzilla_knowledge", "pmzilla_knowledge_ro", "pmzilla_cases", "pmzilla_cases_ro")      # tous les rôles de la matrice sauf le propriétaire
VUES_FLOW = ("v_team_fix_version_lag", "v_teams", "v_team_jira_ids", "v_version_quality_photo")
VUES_QUALITE = ("quality_by_team", "quality_coverage_by_team", "quality_by_product")


def cas(identifiant: str) -> dict:
    for fichier in ("cas-masquage.json", "cas-masquage-relations.json"):
        for c in json.loads((RACINE / "contrats" / fichier).read_text(encoding="utf-8"))["cases"]:
            if c["id"] == identifiant:
                return c
    raise KeyError(identifiant)


def appeler(c, schema: str, total: int, termes: list, bas: list, haut: list, seuil: int = SEUIL) -> list:
    """L'adaptation à la signature de `<schema>.d2_a1n` (voir l'en-tête) : la liste des termes publiés après la règle."""
    # Signature de la tâche 27.1 : d2_a1n(total, termes, visibles avant la règle, bas, haut, seuil) ; avant la règle, un terme est publié quand il atteint le seuil (la primaire).
    avant = [t >= seuil for t in termes]
    return c.execute(f"SELECT {schema}.d2_a1n(%s::bigint, %s::bigint[], %s::boolean[], %s::bigint[], %s::bigint[], %s::integer)",
                     (total, termes, avant, bas, haut, seuil)).fetchone()[0]


class CasDuRetardContreLaVue(somme.AvecBase):
    """X43 contre la vue du retard recréée de la tâche 27.1 : parité avec masquer_vue (a1n) sur les cellules, puis l'attendu du cas partagé."""
    ticket = photo.AvecBase.ticket
    remplir = photo.AvecBase.remplir
    lire_photo = photo.AvecBase.lire
    debut_trimestre = somme.part.AvecBase.debut_trimestre
    comparer = somme.PariteRetard.comparer

    def test_x43_le_retard_masque_les_cinq_tranches_et_publie_items(self):
        publiees = self.comparer("X43", {"A": (4, 4, 4, 4, 5)})
        attendu = cas("X43")
        self.assertEqual(publiees["A"]["items"], attendu["rows"][0]["items"])
        for _, colonne in attendu["masked"]:
            self.assertIsNone(publiees["A"][colonne], colonne)


class CasDesIdentifiantsContreLesVues(somme.AvecBase):
    """X44, X45a et X45b contre les vues des noms et des identifiants recréées de la tâche 27.1, et le marqueur 3."""
    ticket = somme.ContreExemplesEquipes.ticket
    passage = somme.ContreExemplesEquipes.passage
    instantane = somme.ContreExemplesEquipes.instantane
    NOM = somme.ContreExemplesEquipes.NOM
    nom_avec_identifiants = somme.ContreExemplesEquipes.nom_avec_identifiants
    tickets_de_la_vue = somme.ContreExemplesEquipes.tickets_de_la_vue

    def test_x44_le_compte_reste_publie_et_les_trois_identifiants_sont_masques(self):
        c = self.conn()
        self.nom_avec_identifiants(c, [("id1", 5), ("id2", 4), ("id3", 4)])
        self.assertEqual(self.tickets_de_la_vue(c), {"N": 13})
        self.assertEqual(self.tickets_de_la_vue(c, "v_team_jira_ids"), {("N", "id1"): None, ("N", "id2"): None, ("N", "id3"): None})

    def test_x45a_cinq_identifiants_de_un_le_compte_cinq_est_masque(self):
        c = self.conn()
        self.nom_avec_identifiants(c, [(f"id{j}", 1) for j in range(1, 6)])
        self.assertEqual(self.tickets_de_la_vue(c), {"N": None})

    def test_x45b_quatre_identifiants_de_un_le_compte_quatre_et_les_identifiants_sont_masques(self):
        c = self.conn()
        self.nom_avec_identifiants(c, [(f"id{j}", 1) for j in range(1, 5)])
        self.assertEqual(self.tickets_de_la_vue(c), {"N": None})
        self.assertEqual(set(self.tickets_de_la_vue(c, "v_team_jira_ids").values()), {None})

    def test_le_marqueur_vaut_trois_pour_le_role_d_import_seulement(self):
        c = self.conn()
        c.execute("SET ROLE pmzilla_flow")
        self.assertEqual(c.execute("SELECT flow.masking_version()").fetchone()[0], 3)
        c.execute("RESET ROLE")
        c.commit()
        for role in ("pmzilla_flow_views", "pmzilla_flow_ro", "pmzilla_quality_views", "pmzilla_cases", "pmzilla_knowledge_ro"):
            self.assertFalse(self.essaie(c, role, "SELECT flow.masking_version()"), role)


class ContraintesDuNomReserve(somme.AvecBase):
    """R-20261122-16 : '(produit)' ne peut être ni une équipe d'une ligne de photo ni un nom de flow.teams ; rien n'est écrit."""
    semaine = photo.AvecBase.semaine
    ligne_libre = photo.AvecBase.ligne_libre

    def test_une_ligne_de_photo_d_une_equipe_nommee_produit_est_refusee(self):
        c = self.conn()
        self.semaine(c, "2026-11-02")
        with self.assertRaises(db.psycopg.errors.CheckViolation):
            self.ligne_libre(c, "2026-11-02", "(produit)", 10)
        c.rollback()

    def test_une_equipe_nommee_produit_est_refusee_dans_flow_teams(self):
        c = self.conn()
        c.execute("SET ROLE pmzilla_flow")
        with self.assertRaises(db.psycopg.errors.CheckViolation):
            c.execute("INSERT INTO flow.teams (name) VALUES ('(produit)')")
        c.rollback()
        c.execute("SET ROLE pmzilla_flow")
        self.assertEqual(c.execute("SELECT count(*) FROM flow.teams WHERE name = '(produit)'").fetchone()[0], 0)
        c.rollback()

    def test_les_noms_voisins_restent_permis(self):
        c = self.conn()
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.teams (name) VALUES ('produit'), ('(produits)'), ('Alpha')")
        c.execute("RESET ROLE")
        c.rollback()


class CasContreLesVuesDeQualite(unittest.TestCase):
    """X46 et X22 contre les vues recréées de la tâche 27.2, sous le rôle des vues de qualité (jeu de test_quality_masking.py)."""
    setUp = qm.AvecBase.setUp
    _supprimer = qm.AvecBase._supprimer
    charger = qm.AvecBase.charger
    lire = qm.AvecBase.lire

    @staticmethod
    def elements(equipe, verdicts, depart=0):
        """Un élément audité par verdict, tous au critère c1 : `verdicts` = (met, not_met, not_applicable, undetermined)."""
        noms = ("met", "not_met", "not_applicable", "undetermined")
        liste = [noms[i] for i, n in enumerate(verdicts) for _ in range(n)]
        return [(f"ZZM-{equipe}-{depart + k}", "story", (equipe,), False, {"c1": v}) for k, v in enumerate(liste)]

    def test_x46_audite_17_et_verdicts_4_4_4_5_les_quatre_verdicts_sont_masques(self):
        self.charger(self.elements("Zzalpha", (4, 4, 4, 5)))
        ligne = self.lire("quality_by_team", "audited, met, not_met, not_applicable, undetermined")
        self.assertEqual(ligne, [(17, None, None, None, None)])

    def test_x22_la_ligne_du_produit_est_masquee_quand_deux_equipes_a_4_audites_font_8(self):
        elements = (self.elements("Zzalpha", (4, 0, 0, 0)) + self.elements("Zzbeta", (4, 0, 0, 0)) + self.elements("Zzgamma", (10, 10, 5, 5)))
        self.charger(elements)
        produit = self.lire("quality_by_product", "audited, met, not_met, not_applicable, undetermined")
        self.assertEqual(produit, [(None, None, None, None, None)])


class DroitsEtEmpreintes(somme.AvecBase):
    """EXECUTE de chaque fonction, lecture des vues par les lecteurs déclarés, lecture du catalogue de la garde (D19)."""

    def execute_permis(self, c, role: str, fonction: str) -> bool:
        return c.execute("SELECT has_function_privilege(%s, to_regproc(%s), 'EXECUTE')", (role, fonction)).fetchone()[0]

    def public_a_execute(self, c, fonction: str) -> bool:
        return c.execute("SELECT EXISTS (SELECT 1 FROM pg_proc p, aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a "
                         "WHERE p.oid = to_regproc(%s) AND a.grantee = 0 AND a.privilege_type = 'EXECUTE')", (fonction,)).fetchone()[0]

    def test_execute_accorde_aux_lecteurs_declares_et_a_aucun_autre_role_ni_a_public(self):
        c = self.conn()
        for fonction, lecteurs in LECTEURS.items():
            self.assertIsNotNone(c.execute("SELECT to_regproc(%s)", (fonction,)).fetchone()[0], f"{fonction} existe")
            self.assertFalse(self.public_a_execute(c, fonction), f"{fonction} : PUBLIC n'a pas EXECUTE")
            for role in ROLES:
                self.assertEqual(self.execute_permis(c, role, fonction), role in lecteurs, f"{fonction} pour {role}")

    def test_un_role_de_qualite_n_a_aucun_droit_sur_flow_d2_a1n_et_inversement(self):
        c = self.conn()
        for role in LECTEURS["quality.d2_a1n"]:
            self.assertFalse(self.execute_permis(c, role, "flow.d2_a1n"), role)
        for role in LECTEURS["flow.d2_a1n"]:
            self.assertFalse(self.execute_permis(c, role, "quality.d2_a1n"), role)

    def test_chaque_lecteur_declare_lit_ses_vues_apres_les_deux_migrations(self):
        c = self.conn()
        for vue in VUES_FLOW:
            c.execute("SET ROLE pmzilla_flow_views")
            try:
                c.execute(f"SELECT count(*) FROM flow.{vue}").fetchone()
            finally:
                c.execute("RESET ROLE")
        for role in sorted(LECTEURS["quality.d2_a1n"]):
            for vue in VUES_QUALITE:
                c.execute(f"SET ROLE {role}")
                try:
                    c.execute(f"SELECT count(*) FROM quality.{vue}").fetchone()          # aucune erreur de droit insuffisant : EXECUTE est vérifié pour le lecteur
                finally:
                    c.execute("RESET ROLE")

    def test_la_lecture_du_catalogue_de_la_garde_donne_l_empreinte_du_lecteur(self):
        c = self.conn()
        for schema, role in (("flow", "pmzilla_flow_views"), ("quality", "pmzilla_quality_views")):
            c.execute(f"SET ROLE {role}")
            try:
                ligne = c.execute("SELECT md5(prosrc) FROM pg_catalog.pg_proc WHERE oid = to_regproc(%s)", (f"{schema}.d2_a1n",)).fetchone()
            finally:
                c.execute("RESET ROLE")
            self.assertEqual(ligne, (fv.EMPREINTES_D2_A1N[schema],), schema)


class ParitesDesFonctions(somme.AvecBase):
    """Les deux copies donnent les mêmes résultats ; la fonction du retard suit `_regle_ligne` sur tous les mondes de F1."""

    GRILLE = [(total, termes) for total in (0, 5, 9, 10, 17, 21, 26, 40)
              for termes in ([4, 4, 4, 4, 5], [4, 5, 5, 5, 5], [1, 2, 5, 5, 5], [0, 0, 6, 6, 6], [4, 4, 6, 6, 6], [3, 4, 5, 5, 6], [2, 3, 4, 8, 10], [9, 3, 12, 8, 8])]

    @staticmethod
    def bornes(termes):
        return [0] * len(termes), [SEUIL - 1 if t < SEUIL else None for t in termes]

    def test_les_deux_fonctions_donnent_les_memes_resultats_sur_une_grille_de_relations(self):
        c = self.conn()
        for total, termes in self.GRILLE:
            bas, haut = self.bornes(termes)
            self.assertEqual(appeler(c, "flow", total, termes, bas, haut), appeler(c, "quality", total, termes, bas, haut), (total, termes))

    def test_parite_exhaustive_de_la_fonction_du_retard_avec_regle_ligne_sur_les_142505_lignes_de_f1(self):
        c = self.conn()
        lignes = 0
        for n in range(1, 26):
            for s in somme_compositions(n, 5):
                termes = dict(zip(fv.SEAUX_RETARD, s))
                visibles = {k: fv._visible(v, SEUIL) for k, v in termes.items()}
                python, total_masque = fv._regle_ligne(fv.VUE_RETARD, n, termes, visibles, SEUIL)
                self.assertFalse(total_masque, "D2 ne masque jamais le total")
                bas, haut = self.bornes(list(s))
                sql = appeler(c, "flow", n, list(s), bas, haut)
                self.assertEqual(list(sql), [python[k] for k in fv.SEAUX_RETARD], (n, s))
                lignes += 1
        self.assertEqual(lignes, 142505)


def somme_compositions(total, k):
    if k == 1:
        yield (total,)
        return
    for a in range(total + 1):
        for reste in somme_compositions(total - a, k - 1):
            yield (a, *reste)


if __name__ == "__main__":
    unittest.main()
