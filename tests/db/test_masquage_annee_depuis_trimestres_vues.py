"""La ligne « pooled_year » de flow.v_team_lead_time_throughput lue directement en SQL : un trimestre masqué d'une série masque l'année de cette série (correction de la
fuite L8 ; décision R-20261126-111, Q1 et Q2 ; conception D1, D7 et « Tests »). Appuis : R-20261126-125 (aucune valeur de 1 à 4 ne devient visible), R-20261106-39.

    bash tools/dbtest.sh db        (preuve en conteneur de la session et dbtest de l'auteur : aucune de ces classes ne tourne sans la base jetable)

Règle : un compte de l'année (débit, items_lt, items_ct, items_without_commitment) n'est montré que si aucune cellule trimestrielle de sa série n'est masquée, comme le lecteur
(`_masque_debit` de tools/flow_views.py), source de la règle ; la vue la suit. Un zéro lisible de items_without_commitment dans un trimestre (débit et items_ct visibles) n'est pas
une cellule masquée. Les attendus sont calculés à la main, jamais lus dans la vue ; les trimestres des cas sont résolus en un seul jour (une seule semaine), pour que la relation T3
ne retienne aucun trimestre : seules les règles de la vue sont en jeu. Les « avant » sont ceux de la vue de 0040 (création d'une vue temporaire de son texte).

Cas rouges sur la vue de 0040 (la valeur de l'ancienne règle est dans le commentaire du cas) : (4, 4, 10) donnait 18, (4, 4, 4) donnait 12, (6, 3, 3) donnait 12, items_lt de
(9, 9, 10) sur un débit de (10, 10, 20) donnait 28, items_ct (3, 3, 20) donnait 26, items_without_commitment (3, 3, 5) donnait 11, et les comptes de l'exemple de D1 (« Effect »)
restaient masqués. Données inventées. Remplace : rien (tests). Retrait : permanents tant que la vue publie une ligne « pooled_year ».
"""
import re
import sys
import unittest
from pathlib import Path

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402
import test_flow_slice1_views as s1   # noqa: E402
from test_flow_slice1_views import VUE_LT, sans_commentaires  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import flow_views as fv  # noqa: E402

SUFFIXE_0040 = "_flow_trois_trimestres_clos.sql"
COLONNES = ("throughput", "items_lt", "items_ct", "items_without_commitment", "items_old")
LISTE = ", ".join(COLONNES)
DECALAGES = (-9, -6, -3)          # du plus ancien au plus récent : l'ordre de quarter_start


def corps_0040():
    """Le texte de la vue de 0040, sans commentaire : la vue « avant » (aucune migration appliquée n'est réécrite)."""
    candidats = [m for m in db.lister_migrations() if m.nom.endswith(SUFFIXE_0040)]
    assert len(candidats) == 1, f"une migration *{SUFFIXE_0040} est attendue"
    code = sans_commentaires(candidats[0].chemin.read_text(encoding="utf-8"))
    trouve = re.search(r"(?is)CREATE\s+OR\s+REPLACE\s+VIEW\s+flow\.v_team_lead_time_throughput\s+AS\s+(WITH.*?)\s*;\s*CREATE", code)
    assert trouve, "la vue de 0040 est introuvable"
    return trouve.group(1)


def plancher(v):
    """Un compte brut au plancher de la base : mask_count."""
    return v if v >= 5 else None


def plancher_zero(v):
    """mask_count_zero : le zéro reste montré."""
    return v if v == 0 or v >= 5 else None


class AvecBase(unittest.TestCase):
    """Même base jetable que SchemaFlow, avec les aides de tests/db/test_flow_slice1_views.py sans ses tests."""
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie
    ticket = s1.AvecBase.ticket
    lignes = s1.AvecBase.lignes
    quarter = s1.AvecBase.quarter
    definitions = s1.AvecBase.definitions
    passage = s1.AvecBase.passage
    STATUT_PRET = s1.AvecBase.STATUT_PRET

    def preparer(self, c, nombre_equipes):
        """`nombre_equipes` équipes inventées (identifiants 1 à N) et le statut engagé du référentiel."""
        c.execute("SET ROLE pmzilla_flow")
        for i in range(1, nombre_equipes + 1):
            c.execute("INSERT INTO flow.teams (name) VALUES (%s)", (f"Equipe{i:02d}",))
        c.execute("RESET ROLE")
        self.definitions(c, statuts=[self.STATUT_PRET])

    def cas(self, c, equipe, trimestres):
        """Trois trimestres (du plus ancien au plus récent) de tuples (n, m, ct) : n tickets résolus le même jour dont `ct` engagés (cycle time) et `n - m` sans lead time
        (résolus avant leur création, choisis d'abord parmi les non engagés). g = n - ct. Aucun ancien (items_old vaut 0)."""
        for decalage, (n, m, ct) in zip(DECALAGES, trimestres):
            sans_lead = n - m
            for i in range(n):
                cle = f"E{equipe}-{decalage}-{i}"
                self.ticket(c, cle, equipe, decalage=decalage, jours=-3 if i >= n - sans_lead else 20)
                if i < ct:
                    self.passage(c, cle, 5, "SYN-pret")

    def vue(self, c, equipe, source=VUE_LT):
        """(lignes des trois trimestres du plus ancien au plus récent, ligne de l'année) de l'équipe, en dictionnaires de colonnes de comptage."""
        c.commit()
        lues = c.execute(f"SELECT team, period, quarter_start, {LISTE} FROM {source} WHERE team = %s ORDER BY quarter_start NULLS LAST", (f"Equipe{equipe:02d}",)).fetchall()
        trimestres = [dict(zip(COLONNES, l[3:])) for l in lues if l[1] == "quarter"]
        annee = [dict(zip(COLONNES, l[3:])) for l in lues if l[1] == "pooled_year"]
        self.assertEqual(len(trimestres), 3)
        self.assertEqual(len(annee), 1)
        return trimestres, annee[0]

    def cellules(self, trimestres, colonne):
        return [t[colonne] for t in trimestres]


class CasDeLaFuite(AvecBase):
    """Tâche 2.1 et 2.2 : les cas de la spécification, rouges sur la vue de 0040."""

    def test_4_4_10_le_debit_de_l_annee_est_masque_jamais_18(self):
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(4, 4, 0), (4, 4, 0), (10, 10, 0)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "throughput"), [None, None, 10])
        self.assertIsNone(annee["throughput"])                    # sur 0040 : 18, d'où 10 - 18 = 8 = 4 + 4 (les deux masqués sont lisibles)

    def test_4_4_4_le_debit_de_l_annee_est_masque_jamais_12(self):
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(4, 4, 0), (4, 4, 0), (4, 4, 0)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "throughput"), [None, None, None])
        self.assertIsNone(annee["throughput"])                    # sur 0040 : 12

    def test_6_3_3_le_debit_de_l_annee_est_masque(self):
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(3, 3, 0), (3, 3, 0), (6, 6, 0)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "throughput"), [None, None, 6])
        self.assertIsNone(annee["throughput"])                    # sur 0040 : 12 (les deux masqués font 6, au moins cinq)

    def test_items_lt_le_lead_time_de_l_annee_est_masque_le_debit_reste_montre(self):
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(10, 9, 0), (10, 9, 0), (20, 10, 0)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "throughput"), [10, 10, 20])
        self.assertEqual(self.cellules(trimestres, "items_lt"), [None, None, 10])      # 10 - 9 = 1 : masqués par la règle des paires
        self.assertEqual(annee["throughput"], 40)                 # aucune cellule de débit masquée : la somme est publiée
        self.assertIsNone(annee["items_lt"])                      # sur 0040 : 28, d'où 28 - 10 = 18 = 9 + 9

    def test_les_comptes_qui_apparaissent_quand_items_lt_est_masque(self):
        """D1, « Effect » : n (10, 10, 20), m (9, 9, 10), c (5, 5, 15), g (5, 5, 5), o (0, 0, 0). Sur 0040, l'année m = 28 et le terme de paire masquaient c, g et o."""
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(10, 9, 5), (10, 9, 5), (20, 10, 15)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "items_ct"), [5, 5, 15])
        self.assertEqual(self.cellules(trimestres, "items_without_commitment"), [5, 5, 5])
        self.assertEqual(self.cellules(trimestres, "items_old"), [0, 0, 0])
        self.assertEqual((annee["throughput"], annee["items_lt"]), (40, None))
        self.assertEqual((annee["items_ct"], annee["items_without_commitment"], annee["items_old"]), (25, 15, 0))      # sur 0040 : NULL, NULL, NULL

    def test_items_ct_deux_cellules_masquees_qui_font_au_moins_cinq_masquent_l_annee(self):
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(10, 10, 3), (10, 10, 3), (25, 25, 20)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "throughput"), [10, 10, 25])
        self.assertEqual(self.cellules(trimestres, "items_ct"), [None, None, 20])
        self.assertEqual(annee["throughput"], 45)
        self.assertIsNone(annee["items_ct"])                      # sur 0040 : 26 (3 + 3 = 6, au moins cinq : aucune fuite vue)

    def test_items_without_commitment_deux_cellules_masquees_qui_font_au_moins_cinq_masquent_l_annee(self):
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(11, 11, 8), (11, 11, 8), (25, 25, 20)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "items_ct"), [None, None, 20])      # g = 3 : ni zéro, ni cinq
        self.assertEqual(self.cellules(trimestres, "items_without_commitment"), [None, None, 5])
        self.assertIsNone(annee["items_without_commitment"])      # sur 0040 : 11 (3 + 3 = 6, au moins cinq)
        self.assertIsNone(annee["items_ct"])                      # sur 0040 : 36

    def test_commentaire_de_la_vue_inchange(self):
        c = self.conn()
        lu = c.execute("SELECT obj_description('flow.v_team_lead_time_throughput'::regclass, 'pg_class')").fetchone()[0]
        self.assertTrue(lu.startswith("Trois derniers trimestres clos, et la ligne pooled_year, somme des trois."), lu)

    def test_un_zero_lisible_de_items_without_commitment_n_est_pas_une_cellule_masquee(self):
        """Tout engagé dans un trimestre (g = 0, déduit du débit et d'items_ct visibles) : le zéro est montré et ne masque pas l'année."""
        c = self.conn()
        self.preparer(c, 1)
        self.cas(c, 1, [(10, 10, 10), (10, 10, 5), (10, 10, 5)])
        trimestres, annee = self.vue(c, 1)
        self.assertEqual(self.cellules(trimestres, "items_without_commitment"), [0, 5, 5])
        self.assertEqual((annee["throughput"], annee["items_ct"], annee["items_without_commitment"]), (30, 20, 10))


# Tâche 2.3 : la grille de parité. Chaque cas : trois trimestres (n, m, ct) du plus ancien au plus récent.
GRILLE = {
    1: ("4-4-10", [(4, 4, 0), (4, 4, 0), (10, 10, 0)]),
    2: ("4-4-4", [(4, 4, 0), (4, 4, 0), (4, 4, 0)]),
    3: ("6-3-3", [(3, 3, 0), (3, 3, 0), (6, 6, 0)]),
    4: ("comptes qui apparaissent", [(10, 9, 5), (10, 9, 5), (20, 10, 15)]),
    5: ("items_ct masqués", [(10, 10, 3), (10, 10, 3), (25, 25, 20)]),
    6: ("items_without_commitment masqués", [(11, 11, 8), (11, 11, 8), (25, 25, 20)]),
    7: ("c = 0, g = n", [(6, 6, 0), (7, 7, 0), (8, 8, 0)]),
    8: ("un zéro trimestriel de g, l'année à g >= 5", [(10, 10, 10), (10, 10, 5), (10, 10, 5)]),
    9: ("g = 0 sur l'année", [(6, 6, 6), (6, 6, 6), (6, 6, 6)]),
    10: ("tout visible", [(20, 20, 7), (20, 20, 7), (20, 20, 7)]),
}
NOMS_LECTEUR = ["team", "period", "quarter_start", "throughput", "items_lt", "items_ct", "items_without_commitment", "items_old"]


class Grille(AvecBase):
    """La grille de la tâche 2.3 posée dans la base, et la visibilité du lecteur sur ses lignes (aucun test ici : les classes qui la lisent les portent). La visibilité de chaque compte de l'année dans la vue contre celle de `_masque_debit` (le lecteur) appliqué aux lignes trimestrielles de la vue et à l'année brute
    au plancher de la base (n, m, c par mask_count ; g et o par mask_count_zero), comme « masquer_vue appliquée aux comptes bruts au plancher redonne la vue »."""

    def lire_toutes(self, c, source):
        c.commit()
        return c.execute(f"SELECT team, period, quarter_start, {LISTE} FROM {source} ORDER BY team, period, quarter_start").fetchall()

    def jeu(self, c):
        self.preparer(c, len(GRILLE))
        for equipe, (_, trimestres) in GRILLE.items():
            self.cas(c, equipe, trimestres)

    def annee_brute(self, equipe):
        """Les comptes bruts de l'année de l'équipe, au plancher (calcul à la main sur la grille) : (n, m, c, g, o) tels que la base les publierait seuls."""
        n = sum(t[0] for t in GRILLE[equipe][1])
        m = sum(t[1] for t in GRILLE[equipe][1])
        ct = sum(t[2] for t in GRILLE[equipe][1])
        return plancher(n), plancher(m), plancher(ct), plancher_zero(n - ct), plancher_zero(0)

    def visibilites_lecteur(self, lignes):
        """Pour chaque équipe, les cinq drapeaux de l'année du lecteur, d'après les lignes trimestrielles de la vue et l'année brute au plancher."""
        rangees = []
        for l in lignes:
            if l[1] == "pooled_year":
                numero = int(l[0][6:])
                rangees.append((l[0], l[1], l[2]) + self.annee_brute(numero))
            else:
                rangees.append(l)
        vis = [{} for _ in rangees]
        fv._masque_debit(NOMS_LECTEUR, [dict(zip(NOMS_LECTEUR, r)) for r in rangees], fv.PLANCHER, vis)
        return {int(r[0][6:]): vis[i] for i, r in enumerate(rangees) if r[1] == "pooled_year"}

class Parite(Grille):
    """Tâche 2.3 : la parité de la vue avec le lecteur sur la grille."""

    def test_parite_de_chaque_compte_de_l_annee_avec_le_lecteur_sauf_g_a_zero_sur_l_annee(self):
        c = self.conn()
        self.jeu(c)
        lignes = self.lire_toutes(c, VUE_LT)
        lecteur = self.visibilites_lecteur(lignes)
        ecarts = []
        for l in lignes:
            if l[1] != "pooled_year":
                continue
            numero = int(l[0][6:])
            n, _, ct = (sum(t[k] for t in GRILLE[numero][1]) for k in (0, 1, 2))
            for colonne, valeur in zip(COLONNES, l[3:]):
                if colonne == "items_without_commitment" and n - ct == 0:
                    continue                                     # l'écart connu de D1 : l'année à g = 0 est montrée par la vue et masquée par le lecteur (test à part)
                if (valeur is not None) != lecteur[numero][colonne]:
                    ecarts.append((GRILLE[numero][0], colonne, valeur, lecteur[numero][colonne]))
        self.assertEqual(ecarts, [])

    def test_la_grille_contient_les_cas_exiges(self):
        """Un zéro trimestriel de g avec l'année à g >= 5 (cas 8), c = 0 avec g = n (cas 7), les comptes qui apparaissent (cas 4)."""
        c = self.conn()
        self.jeu(c)
        lignes = {(l[0], l[1], l[2]): l for l in self.lire_toutes(c, VUE_LT)}
        cas8 = [l for l in lignes.values() if l[0] == "Equipe08" and l[1] == "quarter"]
        self.assertIn(0, [l[6] for l in cas8])                   # un zéro trimestriel de g, montré
        annee8 = [l for l in lignes.values() if l[0] == "Equipe08" and l[1] == "pooled_year"][0]
        self.assertEqual(annee8[6], 10)                          # g >= 5 sur l'année, montré
        annee7 = [l for l in lignes.values() if l[0] == "Equipe07" and l[1] == "pooled_year"][0]
        self.assertEqual((annee7[5], annee7[6]), (None, 21))     # c = 0 : items_ct masqué par le plancher, g = n visible
        annee4 = [l for l in lignes.values() if l[0] == "Equipe04" and l[1] == "pooled_year"][0]
        self.assertEqual(annee4[3:], (40, None, 25, 15, 0))

    def test_g_a_zero_sur_l_annee_la_vue_le_montre_et_le_lecteur_le_masque(self):
        """Écart connu de D1 (« Known divergence »), antérieur à ce correctif et du côté sûr : une seule direction, la vue montre, le lecteur masque."""
        c = self.conn()
        self.jeu(c)
        lignes = self.lire_toutes(c, VUE_LT)
        lecteur = self.visibilites_lecteur(lignes)
        annee9 = [l for l in lignes if l[0] == "Equipe09" and l[1] == "pooled_year"][0]
        self.assertEqual(annee9[6], 0)                           # la vue montre le zéro de l'année
        self.assertFalse(lecteur[9]["items_without_commitment"])  # le lecteur le masque (atteint(0) est faux)
        self.assertEqual((annee9[3], annee9[5]), (18, 18))       # les autres comptes de l'année : montrés par les deux


class Mesure(Grille):
    """Tâche 2.5 : la mesure synthétique de D7, avant (vue de 0040) et après (vue en service), et la non-régression de `masked-cells`. Les lignes « MESURE » sont écrites sur
    la sortie d'erreur pour le fichier de la session ; la prédiction est la règle de D1 (le lecteur) appliquée aux lignes de la vue d'avant."""

    def annees(self, c, source):
        return {int(l[0][6:]): dict(zip(COLONNES, l[3:])) for l in self.lire_toutes(c, source) if l[1] == "pooled_year"}

    def test_nulls_de_l_annee_par_colonne_avant_apres_et_prediction(self):
        c = self.conn()
        self.jeu(c)
        c.execute(f"CREATE TEMP VIEW v_avant_0040 AS {corps_0040()}")
        avant = self.annees(c, "pg_temp.v_avant_0040")
        apres = self.annees(c, VUE_LT)
        lecteur = self.visibilites_lecteur(self.lire_toutes(c, VUE_LT))
        nouvellement_visibles = []
        for colonne in COLONNES:
            nulls_avant = sum(1 for e in avant if avant[e][colonne] is None)
            nulls_apres = sum(1 for e in apres if apres[e][colonne] is None)
            masquees_en_plus, montrees_en_plus = 0, 0
            for e in avant:
                n, _, ct = (sum(t[k] for t in GRILLE[e][1]) for k in (0, 1, 2))
                predite = avant[e][colonne] is not None if (colonne == "items_without_commitment" and n - ct == 0) else lecteur[e][colonne]
                montree_avant = avant[e][colonne] is not None
                masquees_en_plus += montree_avant and not predite
                montrees_en_plus += predite and not montree_avant
                self.assertEqual(apres[e][colonne] is not None, predite, (GRILLE[e][0], colonne))
                if apres[e][colonne] is not None and not montree_avant:
                    nouvellement_visibles.append((GRILLE[e][0], colonne, apres[e][colonne]))
            sys.stderr.write(f"MESURE annee {colonne} : NULL avant {nulls_avant}, apres {nulls_apres}, masquees en plus {masquees_en_plus}, montrees en plus {montrees_en_plus}\n")
            self.assertEqual(nulls_apres, nulls_avant + masquees_en_plus - montrees_en_plus, colonne)
            if colonne in ("throughput", "items_lt"):
                self.assertEqual(montrees_en_plus, 0, colonne)        # le débit et le lead time ne gagnent aucune cellule
                self.assertGreaterEqual(nulls_apres, nulls_avant, colonne)
        for cas, colonne, valeur in nouvellement_visibles:
            sys.stderr.write(f"MESURE nouvellement visible : {cas} / {colonne} = {valeur}\n")
            self.assertTrue(valeur == 0 or valeur >= 5, (cas, colonne, valeur))      # R-20261126-125 : aucune valeur de 1 à 4 ne devient visible
        self.assertTrue(nouvellement_visibles)                    # le cas de D1 « Effect » : c, g et o du cas 4
    def test_masked_cells_non_regression_sur_le_jeu_synthetique(self):
        """`masked-cells` compte après `masquer_vue`, qui masque déjà l'année : la différence avant/après est nulle. Le refus de la vue est posé par la couche de service
        (refuser_si_non_garanti), jamais par `masquer_vue` : appeler `masquer_vue` revient à retirer la vue de la liste refusée, dans ce test seulement."""
        c = self.conn()
        self.jeu(c)
        c.execute(f"CREATE TEMP VIEW v_avant_0040 AS {corps_0040()}")

        def masquees(source, equipe4):
            c.commit()
            curseur = c.execute(f"SELECT * FROM {source} ORDER BY team, period, quarter_start")
            noms = [d.name for d in curseur.description]
            # L'équipe 4 est le cas de D1 « Effect » : trois comptes de l'année y apparaissent (items_ct, items_without_commitment, items_old), donc une cellule masquée de moins
            # pour ces trois colonnes, voulue et mesurée par la classe voisine. Les autres équipes : différence nulle ; l'équipe 4 seule : écart exact attendu.
            lignes = [l for l in curseur.fetchall() if (l[noms.index("team")] == "Equipe04") == equipe4]
            cellules = fv.masquer_vue(fv.VUE_DEBIT, noms, lignes, fv.PLANCHER)
            return {col: sum(1 for cell in cellules if "masked" in cell[col]) for col in COLONNES}

        self.assertEqual(masquees(VUE_LT, False), masquees("pg_temp.v_avant_0040", False))
        avant4 = masquees("pg_temp.v_avant_0040", True)
        attendu4 = dict(avant4, items_ct=avant4["items_ct"] - 1, items_without_commitment=avant4["items_without_commitment"] - 1, items_old=avant4["items_old"] - 1)
        self.assertEqual(masquees(VUE_LT, True), attendu4)


if __name__ == "__main__":
    unittest.main()
