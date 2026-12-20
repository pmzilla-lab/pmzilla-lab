"""
Garde d'unicité d'A1q, côté lecteur (tâche 30.1 ; conception D19, « Uniqueness guard of A1q » ; décisions de l'auteur R-20261123-05 (1) et R-20261123-09).

    bash tests/run_all.sh flow_views

Migration lue (texte seul) : 0046_quality_garde_unicite_a1q.sql, nommée en entier pour que le sélecteur de suites la rattache à cette suite ; renumérotée au rebase, ce nom suit.

Quand un (genre d'élément, code de critère) porte plus d'un couple (origin, link) distinct dans les lignes lues d'une des deux vues de résultats de la qualité, le lecteur
refuse la vue : `MasquageNonGaranti`, `show` au code 5 avec la phrase du catalogue et aucune cellule, `masked-cells` avec la ligne de refus de la vue (les autres vues comptées,
code 5), la vue déduite des colonnes quand `vue` est None. Les lignes sont celles du scénario S5 du rejeu du 2026-11-23 (graine 3, genre story, règle « hasard2 » : c1 éclaté sur
K1 = (core, ticket_template) et K2 = (core, definition_of_ready), c2 = (core, refinement)), les comptes bruts de `deux-couples/` du rejeu, équipes synthétiques Zz…
Les listes de refus ne sont vidées que DANS le test (comme les tests de la garde des migrations appliquées) ; la connexion est simulée, aucune base.
Rouge contre main : aucune garde d'unicité, la vue levée est servie. Tant que les deux vues restent dans les listes de refus, la garde est inerte (test dédié).
Remplace : rien (les vues servaient plusieurs couples par critère sans contrôle). Retrait : quand une règle couvre les relations entre les couples d'un même critère (option (b)
de R-20261123-05 (1)), prouvée par une énumération de la forme du rejeu du 2026-11-23 et relue par Opus ; ou quand le schéma interdit lui-même plus d'un couple par (paire de
grille, genre, critère) ; sur décision de l'auteur.
"""
import contextlib
import io
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_masquage_d2_a1n import FausseConnexion, T, hors_des_listes, toutes_les_vues  # noqa: E402  (aides seules : aucune classe de test importée)

DOSSIER = RACINE / "db" / "migrations"
VUES = ("quality_by_team", "quality_by_product")
NOMS_EQUIPE = ["team", "item_kind", "criterion_code", "origin", "link", "audited", "met", "not_met", "not_applicable", "undetermined", "core_grid_version", "overlay_version"]
NOMS_PRODUIT = NOMS_EQUIPE[1:]
K1 = ("core", "ticket_template")
K2 = ("core", "definition_of_ready")
C2 = ("core", "refinement")
# Scénario S5 : (équipe, code, origine, lien, audités, satisfaits, non satisfaits, sans objet, indéterminés), les comptes bruts du rejeu (aucune cellule masquée ici : la vue masque ensuite)
S5_EQUIPES = [
    ("Equipe Zzalpha", "c1", *K1, 10, 0, 4, 6, 0),
    ("Equipe Zzbeta", "c1", *K1, 3, 3, 0, 0, 0),
    ("Equipe Zzdelta", "c1", *K1, 2, 2, 0, 0, 0),
    ("Equipe Zzalpha", "c1", *K2, 3, 0, 2, 1, 0),
    ("Equipe Zzdelta", "c1", *K2, 2, 2, 0, 0, 0),
    ("Equipe Zzalpha", "c2", *C2, 13, 0, 3, 10, 0),
    ("Equipe Zzbeta", "c2", *C2, 3, 3, 0, 0, 0),
    ("Equipe Zzdelta", "c2", *C2, 4, 4, 0, 0, 0),
]
S5_PRODUIT = [
    ("c1", *K1, 15, 5, 4, 6, 0),
    ("c1", *K2, 5, 2, 2, 1, 0),
    ("c2", *C2, 20, 7, 3, 10, 0),
]
VERSIONS = (3, 1)       # core_grid_version, overlay_version


def lignes_s5(genre_k2="story", origine_k2=None, lien_k2=None, un_seul_couple=False):
    """Les lignes des deux vues de résultats. `genre_k2` : le genre des lignes de K2 ; `origine_k2` et `lien_k2` : le couple de K2 ; `un_seul_couple` : K2 retiré."""
    equipes, produit = [], []
    for equipe, code, origine, lien, *comptes in S5_EQUIPES:
        if (origine, lien) == K2:
            if un_seul_couple:
                continue
            equipes.append((equipe, genre_k2, code, origine_k2 or origine, lien_k2 or lien, *comptes, *VERSIONS))
        else:
            equipes.append((equipe, "story", code, origine, lien, *comptes, *VERSIONS))
    for code, origine, lien, *comptes in S5_PRODUIT:
        if (origine, lien) == K2:
            if un_seul_couple:
                continue
            produit.append((genre_k2, code, origine_k2 or origine, lien_k2 or lien, *comptes, *VERSIONS))
        else:
            produit.append(("story", code, origine, lien, *comptes, *VERSIONS))
    return {"quality_by_team": (NOMS_EQUIPE, equipes), "quality_by_product": (NOMS_PRODUIT, produit)}


EMPREINTES = dict(fv.EMPREINTES_D2_A1N)       # la garde des migrations appliquées satisfaite : seule la garde d'unicité est en jeu


def phrase(vue, langue="fr"):
    return CATALOGS[langue]["masking_not_guaranteed"].format(view=vue)


def lancer(argv, vues_servies, levees=VUES):
    """`main(argv)` sur une connexion simulée qui sert `vues_servies` (les autres vues : les lignes ordinaires) ; les vues `levees` hors des listes de refus."""
    journal: list = []
    vues = toutes_les_vues()
    vues.update(vues_servies)
    sortie, erreur = io.StringIO(), io.StringIO()
    liste, signatures = hors_des_listes(*levees)
    with liste, signatures, mock.patch.object(fv, "seuil_configure", return_value=T), \
            mock.patch.object(fv.db, "connect", side_effect=lambda *a, role=None, **o: FausseConnexion(journal, EMPREINTES, vues)), \
            contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(argv)
    return code, sortie.getvalue(), erreur.getvalue()


class ReaderRefuse(unittest.TestCase):
    def test_show_refuse_chaque_vue_de_resultats_sur_les_lignes_de_s5_au_code_5_sans_cellule(self):
        for vue in VUES:
            for langue in ("fr", "en"):
                with self.subTest(vue=vue, langue=langue):
                    code, sortie, erreur = lancer(["--language", langue, "show", vue], lignes_s5())
                    self.assertEqual((code, sortie), (5, ""))
                    self.assertEqual(erreur.splitlines(), [phrase(vue, langue)])

    def test_masked_cells_donne_la_ligne_de_refus_de_chaque_vue_compte_les_autres_et_sort_au_code_5(self):
        code, sortie, erreur = lancer(["masked-cells"], lignes_s5())
        lignes = sortie.splitlines()
        self.assertEqual(code, 5)
        for vue in VUES:
            self.assertIn(CATALOGS["fr"]["masked_cells_not_guaranteed"].format(view=vue), lignes)
        self.assertTrue(any(l.startswith("vue quality_coverage_by_team") for l in lignes), "la vue de couverture est comptée, jamais refusée")
        self.assertEqual(erreur, "")

    def test_la_meme_origine_et_un_autre_lien_est_refusee(self):
        for vue in VUES:
            with self.subTest(vue=vue):
                code, sortie, erreur = lancer(["show", vue], lignes_s5(lien_k2="refinement"))      # K2 = (core, refinement) à côté de K1 = (core, ticket_template)
                self.assertEqual((code, sortie, erreur.splitlines()), (5, "", [phrase(vue)]))

    def test_une_autre_origine_et_le_meme_lien_est_refusee(self):
        for vue in VUES:
            with self.subTest(vue=vue):
                code, sortie, erreur = lancer(["show", vue], lignes_s5(origine_k2="organisation_rule", lien_k2="ticket_template"))
                self.assertEqual((code, sortie, erreur.splitlines()), (5, "", [phrase(vue)]))

    def test_vue_none_avec_les_colonnes_de_chaque_vue_est_refusee_la_vue_etant_deduite_des_colonnes(self):
        for vue, (noms, lignes) in lignes_s5().items():
            liste, signatures = hors_des_listes(*VUES)
            with self.subTest(vue=vue), liste, signatures:
                with self.assertRaises(fv.MasquageNonGaranti) as refus:
                    fv.refuser_si_non_garanti(None, noms, lignes=lignes)
                self.assertEqual(refus.exception.vue, vue)

    def test_la_decision_passe_par_refuser_si_non_garanti_par_le_nom_aussi(self):
        for vue, (noms, lignes) in lignes_s5().items():
            liste, signatures = hors_des_listes(*VUES)
            with self.subTest(vue=vue), liste, signatures:
                with self.assertRaises(fv.MasquageNonGaranti) as refus:
                    fv.refuser_si_non_garanti(vue, noms, lignes=lignes)
                self.assertEqual(refus.exception.vue, vue)

    def test_masquer_vue_reste_pure_elle_ne_leve_pas_sur_deux_couples(self):
        for vue, (noms, lignes) in lignes_s5().items():
            with self.subTest(vue=vue):
                self.assertEqual(len(fv.masquer_vue(vue, noms, lignes, T)), len(lignes))


class TemoinsServis(unittest.TestCase):
    """Les cas où la garde ne s'applique pas : la vue levée est servie (exit 0, des cellules)."""

    def test_un_seul_couple_par_critere_la_vue_est_servie(self):
        for vue in VUES:
            with self.subTest(vue=vue):
                code, sortie, erreur = lancer(["show", vue], lignes_s5(un_seul_couple=True))
                self.assertEqual((code, erreur), (0, ""))
                self.assertIn("c1", sortie)

    def test_un_code_sur_deux_genres_d_element_est_servi_ce_sont_deux_cles(self):
        for vue in VUES:
            with self.subTest(vue=vue):
                code, sortie, erreur = lancer(["show", vue], lignes_s5(genre_k2="epic"))
                self.assertEqual((code, erreur), (0, ""))
                self.assertIn("epic", sortie)

    def test_la_garde_ne_regarde_que_les_deux_vues_de_resultats(self):
        noms, lignes = lignes_s5()["quality_by_team"]
        self.assertFalse(fv.couples_multiples(["team", "item_kind", "collected", "audited"], [("Equipe Zzalpha", "story", 9, 9)]), "la couverture n'a ni critère ni couple")
        self.assertFalse(fv.couples_multiples(noms, []), "aucune ligne")
        self.assertTrue(fv.couples_multiples(noms, lignes))


class CouplesMultiples(unittest.TestCase):
    """La fonction pure : la condition de D19 sur les lignes lues, par genre d'élément et code de critère."""

    def test_deux_couples_pour_un_critere_sont_multiples_sur_les_deux_formes_de_ligne(self):
        for vue, (noms, lignes) in lignes_s5().items():
            self.assertTrue(fv.couples_multiples(noms, lignes), vue)
            self.assertFalse(fv.couples_multiples(noms, [l for l in lignes if (l[noms.index("origin")], l[noms.index("link")]) != K2]), vue)

    def test_un_meme_couple_dans_plusieurs_equipes_n_est_pas_multiple(self):
        noms, lignes = lignes_s5(un_seul_couple=True)["quality_by_team"]
        self.assertFalse(fv.couples_multiples(noms, lignes))

    def test_la_fonction_ne_lit_que_les_lignes_recues(self):
        noms, lignes = lignes_s5()["quality_by_team"]
        avant = list(lignes)
        fv.couples_multiples(noms, lignes)
        self.assertEqual(lignes, avant)


def sans_comptes(noms, lignes):
    """Les mêmes lignes, cellules de compte à NULL : ce que donne le SQL de la garde pour deux couples par critère ; les clés (genre, critère, origine, lien) restent."""
    indices = [noms.index(c) for c in ("audited", "met", "not_met", "not_applicable", "undetermined")]
    return [tuple(None if k in indices else v for k, v in enumerate(ligne)) for ligne in lignes]


class InerteTantQueLesVuesSontListees(unittest.TestCase):
    """Conception D19, « Inert until the lifting » : une vue encore dans les listes de refus est refusée par le nom avant la garde, qui n'est jamais appelée. Une vue levée
    (quality_by_team : tâche 26.7, R-20261124-48) est refusée PAR la garde d'unicité : elle est appelée, sur les lignes avec leurs comptes (la règle Python) et sur les mêmes
    lignes à comptes NULL (ce que donne le SQL de la garde). La preuve en base est tests/db/test_garde_unicite_a1q_vues.py."""

    VUES = ("quality_by_product",)       # encore listées
    LEVEE = "quality_by_team"

    def test_show_refuse_par_le_nom_sans_appeler_la_garde_d_unicite(self):
        for vue in self.VUES:
            with self.subTest(vue=vue), mock.patch.object(fv, "couples_multiples") as garde:
                code, sortie, erreur = lancer(["show", vue], lignes_s5(), levees=())
                self.assertEqual((code, sortie, erreur.splitlines()), (5, "", [phrase(vue)]))
                garde.assert_not_called()

    def test_show_de_la_vue_levee_est_refuse_par_la_garde_d_unicite_avec_deux_couples(self):
        noms, lignes = lignes_s5()[self.LEVEE]
        for forme, vues in (("comptes", lignes_s5()), ("comptes NULL", {**lignes_s5(), self.LEVEE: (noms, sans_comptes(noms, lignes))})):
            for langue in ("fr", "en"):
                with self.subTest(forme=forme, langue=langue), mock.patch.object(fv, "couples_multiples", wraps=fv.couples_multiples) as garde:
                    code, sortie, erreur = lancer(["--language", langue, "show", self.LEVEE], vues, levees=())
                    self.assertEqual((code, sortie, erreur.splitlines()), (5, "", [phrase(self.LEVEE, langue)]))
                    garde.assert_called()

    def test_refuser_si_non_garanti_refuse_par_le_nom_avant_la_garde(self):
        noms, lignes = lignes_s5()["quality_by_product"]
        with mock.patch.object(fv, "couples_multiples") as garde, self.assertRaises(fv.MasquageNonGaranti) as refus:
            fv.refuser_si_non_garanti("quality_by_product", noms, lignes=lignes)
        self.assertEqual(refus.exception.vue, "quality_by_product")
        garde.assert_not_called()

    def test_refuser_si_non_garanti_de_la_vue_levee_leve_par_la_garde_d_unicite_avec_deux_couples(self):
        noms, lignes = lignes_s5()[self.LEVEE]
        for forme, lues in (("comptes", lignes), ("comptes NULL", sans_comptes(noms, lignes))):
            with self.subTest(forme=forme), mock.patch.object(fv, "couples_multiples", wraps=fv.couples_multiples) as garde, \
                    self.assertRaises(fv.MasquageNonGaranti) as refus:
                fv.refuser_si_non_garanti(self.LEVEE, noms, lignes=lues)
            self.assertEqual(refus.exception.vue, self.LEVEE)
            garde.assert_called()

    def test_les_deux_vues_sont_encore_dans_les_deux_listes(self):
        """Nom d'origine gardé : la vue levée est absente des deux listes, les vues encore listées y sont."""
        for vue in self.VUES:
            self.assertIn(vue, fv.VUES_MASQUAGE_NON_GARANTI)
            self.assertIn(vue, fv.SIGNATURES_REFUSEES)
        self.assertNotIn(self.LEVEE, fv.VUES_MASQUAGE_NON_GARANTI)
        self.assertNotIn(self.LEVEE, fv.SIGNATURES_REFUSEES)


# ---------------------------------------------------------------------------------------------------------------------------------------
# Lecture statique de la migration de la garde (tâche 30.3) : texte seul
# ---------------------------------------------------------------------------------------------------------------------------------------

def migration_de_la_garde() -> Path:
    candidats = sorted(DOSSIER.glob("*_quality_garde_unicite_a1q.sql"))
    assert len(candidats) == 1, f"une migration attendue, trouvée : {[c.name for c in candidats]}"
    return candidats[0]


def sans_commentaires(texte: str) -> str:
    return "\n".join(re.sub(r"--.*$", "", l) for l in texte.splitlines())


def derniere_definition(vue: str, avant: int | None = None) -> str:
    """Le texte de la dernière `CREATE [OR REPLACE] VIEW quality.<vue>` des migrations (numéro inférieur à `avant` quand il est donné), commentaires retirés."""
    derniere = ""
    for chemin in sorted(DOSSIER.glob("*.sql"), key=lambda m: int(m.name.split("_", 1)[0])):
        if avant is not None and int(chemin.name.split("_", 1)[0]) >= avant:
            continue
        for m in re.finditer(rf"(?is)CREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+quality\.{vue}\s+AS(.*?);\s*(?:\n|$)", sans_commentaires(chemin.read_text(encoding="utf-8"))):
            derniere = m.group(1)
    return derniere


def morceaux_de_sortie(definition: str) -> list[tuple[str, str]]:
    """(nom, expression) de chaque colonne du SELECT final (celui qui commence une ligne), dans l'ordre."""
    finale = re.split(r"(?m)^SELECT\s", definition)[-1]
    liste = re.split(r"(?m)^FROM\b", finale)[0]
    morceaux, profondeur, courant = [], 0, ""
    for caractere in liste:
        if caractere == "(":
            profondeur += 1
        elif caractere == ")":
            profondeur -= 1
        if caractere == "," and profondeur == 0:
            morceaux.append(courant)
            courant = ""
        else:
            courant += caractere
    morceaux.append(courant)
    sortie = []
    for morceau in morceaux:
        morceau = " ".join(morceau.split())
        alias = re.search(r"(?i)\bAS\s+(\w+)$", morceau)
        sortie.append((alias.group(1) if alias else re.search(r"(\w+)$", morceau).group(1), morceau))
    return sortie


def colonnes_de_sortie(definition: str) -> list[str]:
    return [nom for nom, _ in morceaux_de_sortie(definition)]


class MigrationStatique(unittest.TestCase):
    def test_le_nom_ne_contient_pas_celui_de_la_correction_de_d2(self):
        self.assertNotIn("masquage_d2_a1n", migration_de_la_garde().name)

    def test_les_deux_vues_sont_recreees_avec_la_cte_doublon(self):
        texte = sans_commentaires(migration_de_la_garde().read_text(encoding="utf-8"))
        for vue in VUES:
            self.assertRegex(texte, rf"(?i)CREATE\s+OR\s+REPLACE\s+VIEW\s+quality\.{vue}\s+AS")
            definition = derniere_definition(vue)
            self.assertRegex(definition, r"(?i)\bdoublon\s+AS\s*\(")
            self.assertRegex(definition, r"(?is)EXISTS\s*\(.*GROUP\s+BY\s+.*HAVING\s+count\(DISTINCT\s*\(\s*\w*\.?origin\s*,\s*\w*\.?link\s*\)\s*\)\s*>\s*1")

    def test_la_vue_de_couverture_n_est_pas_touchee(self):
        self.assertNotIn("quality_coverage_by_team", sans_commentaires(migration_de_la_garde().read_text(encoding="utf-8")))

    def test_les_memes_colonnes_dans_le_meme_ordre(self):
        numero = int(migration_de_la_garde().name.split("_", 1)[0])
        for vue in VUES:
            avant, apres = colonnes_de_sortie(derniere_definition(vue, avant=numero)), colonnes_de_sortie(derniere_definition(vue))
            self.assertEqual(apres, avant, vue)
            self.assertEqual(apres, NOMS_EQUIPE if vue == "quality_by_team" else NOMS_PRODUIT)

    def test_les_comptes_sont_nuls_et_les_cles_visibles_quand_la_condition_tient(self):
        for vue in VUES:
            for nom, expression in morceaux_de_sortie(derniere_definition(vue)):
                if nom in ("audited", "met", "not_met", "not_applicable", "undetermined"):
                    self.assertRegex(expression, r"(?i)\bdoublon\b", f"{vue}.{nom} : la condition de la garde")
                else:
                    self.assertNotRegex(expression, r"(?i)\bdoublon\b", f"{vue}.{nom} : une clé ou une version reste visible")

    def test_aucun_droit_aucune_fonction_aucun_role_aucune_donnee_aucun_marqueur(self):
        texte = sans_commentaires(migration_de_la_garde().read_text(encoding="utf-8"))
        for interdit in (r"\bGRANT\b", r"\bREVOKE\b", r"\bCREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\b", r"\bCREATE\s+ROLE\b", r"\bALTER\s+ROLE\b", r"\bINSERT\b", r"\bUPDATE\b", r"\bDELETE\b",
                         r"\bDROP\b", r"\bmasking_version\b", r"\bPASSWORD\b"):
            self.assertNotRegex(texte, f"(?i){interdit}", interdit)

    def test_l_en_tete_porte_les_deux_lignes_de_d19(self):
        texte = migration_de_la_garde().read_text(encoding="utf-8")
        comment = "\n".join(l for l in texte.splitlines() if l.lstrip().startswith("--"))
        self.assertRegex(comment, r"Replaces\s*:")
        self.assertRegex(comment, r"Removal\s*:")
        self.assertRegex(comment, r"Remplace\s*:")
        self.assertRegex(comment, r"Retrait\s*:")


if __name__ == "__main__":
    unittest.main()
