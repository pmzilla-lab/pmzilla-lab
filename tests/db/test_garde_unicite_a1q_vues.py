"""Garde d'unicité d'A1q contre une base jetable (tâche 30.1 ; conception D19, « Uniqueness guard of A1q » ; décisions de l'auteur R-20261123-05 (1) et R-20261123-09).

    La suite tests/db tourne dans la phase base du conteneur du lanceur de CI local, sur la base jetable de ce passage (fait établi par la session le 2026-11-24) ;
    elle tourne aussi au dbtest de l'auteur.

Migration contrôlée : 0046_quality_garde_unicite_a1q.sql, nommée en entier pour que le sélecteur de suites la rattache à tests/db ; renumérotée au rebase, ce nom suit.
La lecture statique de la migration est dans tests/flow_views/test_garde_unicite_a1q.py. Ici, sur la base jetable migrée (toutes les migrations du dépôt), avec les lignes du
scénario S5 du rejeu du 2026-11-23 (graine 3, genre story, c1 éclaté sur K1 = (core, ticket_template) et K2 = (core, definition_of_ready), c2 = (core, refinement) ; équipes
synthétiques Zz…, comptes bruts de `deux-couples/` du rejeu, un élément par verdict) :
  - avec deux couples, chaque cellule de compte (audited, met, not_met, not_applicable, undetermined) des deux vues de résultats vaut NULL, les clés et les versions sont
    présentes, et la vue de couverture rend les mêmes lignes que sur les mêmes éléments à un seul couple ;
  - avec un seul couple, les deux vues rendent exactement ce que rendait leur définition d'avant la migration (recréée ici à côté, sous un autre nom) ;
  - la condition donne la même réponse en SQL (tous les comptes NULL alors qu'une cellule publiable existe) et dans `flow_views.couples_multiples` sur les mêmes lignes lues.
Rouge tant que la migration de la tâche 30.3 n'existe pas. `tests/db/test_quality_masking.py`, la matrice des droits et les cas partagés ne changent pas. Remplace : rien (les vues
servaient plusieurs couples par critère sans contrôle). Retrait : quand une règle couvre les relations entre les couples d'un même critère (option (b) de R-20261123-05 (1)),
prouvée par une énumération de la forme du rejeu du 2026-11-23 et relue par Opus ; ou quand le schéma interdit lui-même plus d'un couple par (paire de grille, genre, critère) ;
sur décision de l'auteur.
"""
import re
import unittest
from pathlib import Path

import test_db as base          # noqa: E402,F401
import test_quality_masking as qm   # noqa: E402
import flow_views as fv         # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "db" / "migrations"
COLONNES_COMPTE = ("audited", "met", "not_met", "not_applicable", "undetermined")
CLES_EQUIPE = "team, item_kind, criterion_code, origin, link"
CLES_PRODUIT = "item_kind, criterion_code, origin, link"
VERDICTS = ("met", "not_met", "not_applicable", "undetermined")
K1 = ("core", "ticket_template")
K2 = ("core", "definition_of_ready")
C2 = ("core", "refinement")
# Scénario S5 : (équipe, code, couple, satisfaits, non satisfaits, sans objet, indéterminés) ; l'audité d'une ligne est la somme de ses quatre verdicts
S5 = [
    ("Equipe Zzalpha", "c1", K1, 0, 4, 6, 0), ("Equipe Zzbeta", "c1", K1, 3, 0, 0, 0), ("Equipe Zzdelta", "c1", K1, 2, 0, 0, 0),
    ("Equipe Zzalpha", "c1", K2, 0, 2, 1, 0), ("Equipe Zzdelta", "c1", K2, 2, 0, 0, 0),
    ("Equipe Zzalpha", "c2", C2, 0, 3, 10, 0), ("Equipe Zzbeta", "c2", C2, 3, 0, 0, 0), ("Equipe Zzdelta", "c2", C2, 4, 0, 0, 0),
]


def sans_couple_k2(lignes):
    """Les mêmes éléments sur un seul couple par critère : les éléments de K2 portent le couple K1 (ils sont disjoints de ceux de K1 : un verdict par critère)."""
    return [(e, code, K1 if couple == K2 else couple, *v) for e, code, couple, *v in lignes]


def autre_origine(lignes):
    """K2 devient (organisation_rule, ticket_template) : une autre origine et le même lien que K1."""
    return [(e, code, ("organisation_rule", "ticket_template") if couple == K2 else couple, *v) for e, code, couple, *v in lignes]


def definition_avant(vue: str, avant: int) -> str:
    """Le texte de la dernière définition de `quality.<vue>` dans les migrations de numéro inférieur à `avant`, commentaires retirés."""
    derniere = ""
    for chemin in sorted(DOSSIER.glob("*.sql"), key=lambda m: int(m.name.split("_", 1)[0])):
        if int(chemin.name.split("_", 1)[0]) >= avant:
            continue
        texte = "\n".join(re.sub(r"--.*$", "", l) for l in chemin.read_text(encoding="utf-8").splitlines())
        for m in re.finditer(rf"(?is)CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+quality\.{vue}\s+AS(.*?);\s*(?:\n|$)", texte):
            derniere = m.group(1)
    return derniere


def migration_de_la_garde() -> Path:
    candidats = sorted(DOSSIER.glob("*_quality_garde_unicite_a1q.sql"))
    assert len(candidats) == 1, [c.name for c in candidats]
    return candidats[0]


class GardeContreLesVues(unittest.TestCase):
    setUp = qm.AvecBase.setUp
    _supprimer = qm.AvecBase._supprimer

    def charger(self, lignes):
        """Un élément par verdict, au critère de la ligne, avec le couple (origine, lien) de la ligne ; un élément n'a qu'un verdict (index unique par critère)."""
        c = self.c
        c.execute("SET ROLE pmzilla_quality")
        c.execute("DELETE FROM quality.items")
        numero = 0
        for equipe, code, (origine, lien), *comptes in lignes:
            for verdict, n in zip(VERDICTS, comptes):
                for _ in range(n):
                    numero += 1
                    cle = f"ZZM-{numero}"
                    c.execute("INSERT INTO quality.items (key, kind, created_at, updated_at) VALUES (%s, 'story', now(), now())", (cle,))
                    c.execute("INSERT INTO quality.item_teams (item_key, team, position) VALUES (%s, %s, 1)", (cle, equipe))
                    c.execute("INSERT INTO quality.contents (item_key, acceptance_criteria, content_hash) VALUES (%s, 'critère', 'h')", (cle,))
                    c.execute("INSERT INTO quality.assessments (item_key, core_grid_id, core_grid_version, overlay_id, overlay_version, criterion_code, origin, link, verdict, sample) "
                              "VALUES (%s, 'g', '3', '', '', %s, %s, %s, %s, false)", (cle, code, origine, lien, verdict))
        c.execute("RESET ROLE")
        c.commit()

    def lire(self, requete):
        self.c.execute("SET ROLE pmzilla_quality_views")
        try:
            return self.c.execute(requete).fetchall()
        finally:
            self.c.execute("RESET ROLE")

    def lire_vue(self, vue, cles):
        return self.lire(f"SELECT {cles}, {', '.join(COLONNES_COMPTE)}, core_grid_version, overlay_version FROM quality.{vue} ORDER BY {cles}")

    def test_deux_couples_tous_les_comptes_des_deux_vues_sont_nuls_les_cles_et_les_versions_visibles(self):
        self.charger(S5)
        equipes = self.lire_vue("quality_by_team", CLES_EQUIPE)
        produit = self.lire_vue("quality_by_product", CLES_PRODUIT)
        self.assertEqual(len(equipes), 8)
        self.assertEqual(len(produit), 3)
        for vue, lignes, nb_cles in (("quality_by_team", equipes, 5), ("quality_by_product", produit, 4)):
            for ligne in lignes:
                self.assertTrue(all(x is not None for x in ligne[:nb_cles]), (vue, "les clés restent visibles", ligne))
                self.assertEqual(ligne[nb_cles:nb_cles + 5], (None,) * 5, (vue, "chaque compte vaut NULL", ligne))
                self.assertTrue(all(x is not None for x in ligne[nb_cles + 5:]), (vue, "les versions restent visibles", ligne))

    def test_deux_couples_la_vue_de_couverture_est_inchangee(self):
        colonnes = "team, item_kind, collected, audited, empty_acceptance_criteria, single_po, core_grid_version, overlay_version"
        self.charger(S5)
        avec_deux = self.lire(f"SELECT {colonnes} FROM quality.quality_coverage_by_team ORDER BY team, item_kind")
        self.charger(sans_couple_k2(S5))
        avec_un = self.lire(f"SELECT {colonnes} FROM quality.quality_coverage_by_team ORDER BY team, item_kind")
        self.assertEqual(avec_deux, avec_un)
        self.assertTrue(avec_un)

    def test_un_seul_couple_les_deux_vues_rendent_ce_que_rendait_leur_definition_d_avant(self):
        numero = int(migration_de_la_garde().name.split("_", 1)[0])
        self.c.execute("SET ROLE pmzilla_owner")
        for vue in ("quality_by_team", "quality_by_product"):
            self.c.execute(f"CREATE VIEW quality.zz_avant_{vue} AS {definition_avant(vue, numero)}")
            self.c.execute(f"GRANT SELECT ON quality.zz_avant_{vue} TO pmzilla_quality_views")
        self.c.execute("RESET ROLE")
        self.c.commit()
        self.charger(sans_couple_k2(S5))
        for vue, cles in (("quality_by_team", CLES_EQUIPE), ("quality_by_product", CLES_PRODUIT)):
            apres = self.lire_vue(vue, cles)
            avant = self.lire(f"SELECT {cles}, {', '.join(COLONNES_COMPTE)}, core_grid_version, overlay_version FROM quality.zz_avant_{vue} ORDER BY {cles}")
            self.assertEqual(apres, avant, vue)
            self.assertTrue(any(x is not None for ligne in apres for x in ligne[len(cles.split(',')):len(cles.split(',')) + 5]), "des cellules publiées : le témoin n'est pas vide")

    def lignes_lues(self, vue, cles):
        """Les lignes de la vue telles que le lecteur Python les reçoit : noms de colonnes et tuples."""
        self.c.execute("SET ROLE pmzilla_quality_views")
        try:
            curseur = self.c.execute(f"SELECT * FROM quality.{vue}")
            return [d.name for d in curseur.description], curseur.fetchall()
        finally:
            self.c.execute("RESET ROLE")

    def condition_sql(self):
        """La garde est active en SQL quand tous les comptes des deux vues sont NULL alors que les lignes existent."""
        for vue in ("quality_by_team", "quality_by_product"):
            noms, lignes = self.lignes_lues(vue, None)
            if not lignes or any(ligne[noms.index(c)] is not None for ligne in lignes for c in COLONNES_COMPTE):
                return False
        return True

    def test_la_condition_donne_la_meme_reponse_en_sql_et_dans_couples_multiples_sur_les_memes_lignes(self):
        for nom, lignes, attendu in (("deux couples (même origine, autre lien)", S5, True),
                                     ("un seul couple", sans_couple_k2(S5), False),
                                     ("autre origine, même lien", autre_origine(S5), True)):
            with self.subTest(nom):
                self.charger(lignes)
                python = [fv.couples_multiples(*self.lignes_lues(vue, None)) for vue in ("quality_by_team", "quality_by_product")]
                self.assertEqual(python, [attendu, attendu], "Python")
                self.assertEqual(self.condition_sql(), attendu, "SQL")


if __name__ == "__main__":
    unittest.main()
