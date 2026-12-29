"""
Masquage au seuil relevé des vues de la tranche 1 (migration 0026, mothra-slices tâche 15.2) par masquer_vue.

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -v

La base masque sous 5. Ici, le seuil est relevé (10) : une valeur de 5 à 9 ne doit jamais être lisible, ni directement, ni par une part dont la partie, le tout ou le reste (tout moins partie) est masqué.
"""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

SEUIL = 10
T = "2026-01-01"
TACHES = ["quarter_start", "tasks_done", "tasks_without_team", "share_percent"]
BLOQUES = ["team", "quarter_start", "blocked_n", "blocked", "share_percent"]
NON_PLANIFIE = ["quarter_start", "unplanned_n", "unplanned", "share_percent"]
FILE = ["team", "quarter_start", "ready"]


def cellules(vue, noms, ligne, seuil=SEUIL):
    return fv.masquer_vue(vue, noms, [ligne], seuil)[0]


def masquee(cell) -> bool:
    return "masked" in cell and cell["value"] is None


class ColonnesDeCompte(unittest.TestCase):
    def test_les_trois_comptes_en_case_sont_des_colonnes_de_compte_avec_leurs_bornes(self):
        for colonne in ("tasks_without_team", "blocked", "unplanned"):
            self.assertIn(colonne, fv.COLONNES_COMPTE)
        self.assertEqual(fv.BORNES["v_task_without_team_share"]["tasks_without_team"], (0, True))
        self.assertEqual(fv.BORNES["v_team_blocked_share"]["blocked"], (0, True))
        self.assertEqual(fv.BORNES["v_unplanned_share"]["unplanned"], (0, True))

    def test_chaque_colonne_de_compte_de_chaque_vue_a_ses_bornes(self):
        for vue in fv.VUES_TRANCHE_1:
            for colonne in fv.BORNES[vue]:
                self.assertIn(colonne, fv.COLONNES_COMPTE, f"{vue}.{colonne}")


class CasRepris(unittest.TestCase):
    """Cas V1, V2 et V11 à V14 de contrats/cas-vues-tranche1.json sur les vues que les sessions gardent (masking-optional, D9 : le fichier part avec le
    contrat de Mothra ; mêmes lignes, mêmes seuils, mêmes cellules masquées)."""

    CAS = (
        ("V1", "v_team_status", ["team", "type", "status_category", "status", "tickets"], 10, ["tickets"],
         [("A", "Story", "Done", s, n) for s, n in (("Closed", 12), ("Resolved", 9), ("Open", 10), ("Blocked", None), ("Review", 0))],
         [(1, "tickets"), (3, "tickets"), (4, "tickets")]),
        ("V2", "v_team_status", ["team", "type", "status_category", "status", "tickets"], 5, ["tickets"],
         [("A", "Story", "Done", "Closed", 4), ("A", "Story", "Done", "Resolved", 5)], [(0, "tickets")]),
        ("V11", "v_team_blocked_share", BLOQUES, 10, ["blocked_n", "blocked", "share_percent"],
         [("A", "2026-01-01", 30, 12, 40.0), ("A", "2026-04-01", 30, 8, 26.7), ("A", "2026-07-01", 30, 23, 76.7)],
         [(1, "blocked"), (1, "share_percent"), (2, "blocked"), (2, "share_percent")]),
        ("V12", "v_unplanned_share", NON_PLANIFIE, 10, ["unplanned_n", "unplanned", "share_percent"],
         [("2026-01-01", 30, 12, 40.0), ("2026-04-01", 8, None, 50.0), ("2026-07-01", 30, None, 50.0)],
         [(1, "unplanned_n"), (1, "unplanned"), (1, "share_percent"), (2, "unplanned"), (2, "share_percent")]),
        ("V13", "v_task_without_team_share", TACHES, 5, ["tasks_done", "tasks_without_team", "share_percent"],
         [("2026-01-01", 30, 5, 16.7), ("2026-04-01", 30, 4, 13.3)], [(1, "tasks_without_team"), (1, "share_percent")]),
        ("V14", "v_team_ready_queue", FILE, 10, ["team", "ready"], [("A", "2026-01-01", 9), ("A", "2026-04-01", 10)], [(0, "ready")]),
    )

    def test_chaque_cas_masque_exactement_ses_cellules(self):
        for identifiant, vue, noms, seuil, jugees, lignes, attendues in self.CAS:
            with self.subTest(cas=identifiant):
                sorties = fv.masquer_vue(vue, noms, lignes, seuil)
                self.assertEqual([(rang, c) for rang, cellules_ in enumerate(sorties) for c in jugees if "masked" in cellules_[c]], attendues)


class PartsDesVuesDeLaTranche1(unittest.TestCase):
    CAS = (
        ("v_team_blocked_share", BLOQUES, ("A", T, 30, 12, 40.0), 2, 3),
        ("v_unplanned_share", NON_PLANIFIE, (T, 30, 12, 40.0), 1, 2),
        ("v_task_without_team_share", TACHES, (T, 30, 12, 40.0), 1, 2),
    )

    def test_une_part_est_montree_quand_la_partie_et_le_reste_atteignent_le_seuil(self):
        for vue, noms, ligne, i_tout, i_partie in self.CAS:
            c = cellules(vue, noms, ligne)
            self.assertEqual(c["share_percent"], {"value": 40.0}, vue)
            self.assertEqual(c[noms[i_partie]], {"value": 12}, vue)
            self.assertEqual(c[noms[i_tout]], {"value": 30}, vue)

    def test_une_partie_de_5_a_9_est_masquee_avec_sa_part(self):
        for vue, noms, ligne, i_tout, i_partie in self.CAS:
            for partie in range(5, 10):
                ligne_p = list(ligne)
                ligne_p[i_partie] = partie
                c = cellules(vue, noms, tuple(ligne_p))
                self.assertTrue(masquee(c[noms[i_partie]]), f"{vue} partie {partie}")
                self.assertTrue(masquee(c["share_percent"]), f"{vue} partie {partie}")

    def test_un_reste_de_5_a_9_masque_la_part_et_la_partie_qui_le_redonnerait(self):
        for vue, noms, ligne, i_tout, i_partie in self.CAS:
            for reste in range(0, 10):
                ligne_r = list(ligne)
                ligne_r[i_tout] = 30
                ligne_r[i_partie] = 30 - reste
                c = cellules(vue, noms, tuple(ligne_r))
                self.assertTrue(masquee(c["share_percent"]), f"{vue} reste {reste}")
                self.assertTrue(masquee(c[noms[i_partie]]), f"{vue} reste {reste}")

    def test_un_tout_sous_le_seuil_masque_la_part(self):
        for vue, noms, ligne, i_tout, i_partie in self.CAS:
            ligne_t = list(ligne)
            ligne_t[i_tout] = 8
            ligne_t[i_partie] = None
            ligne_t[-1] = None
            c = cellules(vue, noms, tuple(ligne_t))
            self.assertTrue(masquee(c[noms[i_tout]]), vue)
            self.assertTrue(masquee(c["share_percent"]), vue)

    def test_un_nul_de_la_vue_est_une_cellule_masquee(self):
        for vue, noms, ligne, i_tout, i_partie in self.CAS:
            ligne_n = list(ligne)
            ligne_n[i_partie] = None
            ligne_n[-1] = None
            c = cellules(vue, noms, tuple(ligne_n))
            self.assertTrue(masquee(c[noms[i_partie]]) and masquee(c["share_percent"]), vue)

    def test_aucune_valeur_de_5_a_9_n_est_lisible_sur_toute_la_grille(self):
        """Au seuil 10, pour toutes les valeurs de la partie et du tout de 0 à 25 : aucune cellule visible ne vaut de 5 à 9, et une part visible
        n'a ni partie ni reste sous le seuil (la part se lirait sinon par division)."""
        for vue, noms, _, i_tout, i_partie in self.CAS:
            for tout in range(0, 26):
                for partie in range(0, tout + 1):
                    ligne = [None] * len(noms)
                    ligne[0] = T if noms[0] == "quarter_start" else "A"
                    if noms[0] == "team":
                        ligne[1] = T
                    ligne[i_tout], ligne[i_partie] = tout, partie
                    ligne[-1] = round(100.0 * partie / tout, 1) if tout else None
                    c = cellules(vue, noms, tuple(ligne))
                    for colonne in (noms[i_tout], noms[i_partie]):
                        cell = c[colonne]
                        if not masquee(cell):
                            self.assertGreaterEqual(cell["value"], SEUIL, f"{vue} {tout}/{partie} {colonne}")
                    if not masquee(c["share_percent"]):
                        self.assertGreaterEqual(partie, SEUIL, f"{vue} {tout}/{partie}")
                        self.assertGreaterEqual(tout - partie, SEUIL, f"{vue} {tout}/{partie}")
                        self.assertFalse(masquee(c[noms[i_partie]]), f"{vue} {tout}/{partie}")


class FileEtComptesSimples(unittest.TestCase):
    def test_la_file_prete_de_5_a_9_est_masquee_au_seuil_releve(self):
        for n in range(5, 10):
            self.assertTrue(masquee(cellules("v_team_ready_queue", FILE, ("A", T, n))["ready"]), n)
        self.assertEqual(cellules("v_team_ready_queue", FILE, ("A", T, 10))["ready"], {"value": 10})

    def test_les_colonnes_simples_ne_sont_jamais_masquees(self):
        c = cellules("v_team_ready_queue", FILE, ("A", T, 3))
        self.assertEqual((c["team"], c["quarter_start"]), ({"value": "A"}, {"value": T}))


if __name__ == "__main__":
    unittest.main()
