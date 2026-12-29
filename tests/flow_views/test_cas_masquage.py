"""
Cas partagés de contre-exemples du masquage (change masking-sums, R-144, tâches 1.2 et 1.6 ; conception D4 « Shared counter-example cases »).

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -v

Le fichier contrats/cas-masquage.json porte X1 à X12 en données synthétiques. Ce joueur Python rejoue chaque cas contre
flow_views.masquer_vue(vue, noms, lignes, seuil, liees=…) : un test fixe par cas (test_cas_<identifiant>), qui lit ses données dans le fichier.
Le test de consommation échoue en nommant l'identifiant quand un cas du fichier n'est pas joué par un joueur de `players` (test absent, sauté,
sorte inconnue), et quand `players` liste `npm` sans joueur TypeScript. Un cas ignoré est un échec, jamais un saut.
Rouges avant la tâche 3.1 (masquer_vue n'existe pas encore) ; X6a, X7, X9 et X2c sont des régressions : verts dès que la fonction existe.
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

FICHIER = RACINE / "contrats" / "cas-masquage.json"
FICHIER_RELATIONS = RACINE / "contrats" / "cas-masquage-relations.json"      # tâche 25.1 : X22 ; les cas de relations des groupes 7 et 8 y viennent ensuite
SORTES_JOUEES = ("masquer_vue",)
ATTENDUS = [f"X{n}" for n in range(1, 13)]
RE_EQUIPE_SYNTHETIQUE = re.compile(r"^(?:[A-G]|N|\(produit\))$")
RE_IDENTIFIANT = re.compile(r"^id\d$")


def charger(chemin: Path = FICHIER) -> dict:
    return json.loads(chemin.read_text(encoding="utf-8"))


def tableau(vue: dict) -> tuple[list[str], list[tuple]]:
    noms = vue["columns"]
    return noms, [tuple(ligne.get(n) for n in noms) for ligne in vue["rows"]]


def cellules_masquees(cas: dict) -> list[list]:
    """Rejoue un cas contre masquer_vue ; renvoie les paires [rang, colonne] des colonnes jugées dont la cellule est masquée."""
    noms, lignes = tableau(cas)
    liees = {nom: tableau(vue) for nom, vue in cas.get("related", {}).items()} or None
    sorties = fv.masquer_vue(cas["view"], noms, lignes, cas["threshold"], liees=liees)
    masquees = []
    for rang, cellules in enumerate(sorties):
        for colonne in cas["cells"]:
            cellule = cellules[colonne]
            if "masked" in cellule:
                assert cellule == {"value": None, "masked": "under_threshold", "threshold": cas["threshold"]}, (cas["id"], rang, colonne, cellule)
                masquees.append([rang, colonne])
    return masquees


def ordonnees(paires) -> list[list]:
    return sorted([list(p) for p in paires], key=lambda p: (p[0], p[1]))


def cas_non_joues(donnees: dict, classe, racine_mothra: Path | None = None) -> list[str]:
    """Identifiants (ou « npm ») qu'un joueur listé dans `players` ne joue pas : sorte inconnue, test absent ou sauté ; « npm » listé sans
    fichier TypeScript qui nomme cas-masquage sous mothra/."""
    manquants = []
    if "python" in donnees["players"]:
        for cas in donnees["cases"]:
            test = getattr(classe, f"test_cas_{cas['id']}", None)
            if cas.get("kind") not in SORTES_JOUEES or test is None or getattr(test, "__unittest_skip__", False):
                manquants.append(cas["id"])
    if "npm" in donnees["players"]:
        joueur_ts = False
        non_listes: list[str] = []
        if racine_mothra is not None and racine_mothra.is_dir():
            for chemin in racine_mothra.rglob("*.ts"):
                if "node_modules" in chemin.parts:
                    continue
                texte = chemin.read_text(encoding="utf-8", errors="replace")
                if "cas-masquage" not in texte:
                    continue
                # un fichier TypeScript qui nomme le fichier de cas n'est un joueur que s'il liste chaque identifiant de cas (entre guillemets)
                absents = [c["id"] for c in donnees["cases"] if not re.search(rf"""["'`]{re.escape(c['id'])}["'`]""", texte)]
                if not absents:
                    joueur_ts = True
                    break
                non_listes = absents
        if not joueur_ts:
            manquants.extend([f"npm:{i}" for i in non_listes] if non_listes else ["npm"])
    return manquants


class JoueurPython(unittest.TestCase):
    """Un test fixe par contre-exemple, données lues dans contrats/cas-masquage.json (tâche 1.2)."""

    @classmethod
    def setUpClass(cls):
        cls.cas = {c["id"]: c for c in charger()["cases"] + charger(FICHIER_RELATIONS)["cases"]}

    def jouer(self, identifiant: str):
        cas = self.cas[identifiant]
        self.assertEqual(ordonnees(cellules_masquees(cas)), ordonnees(cas["masked"]), f"{identifiant} : {cas['title']}")

    def test_cas_X1(self):
        self.jouer("X1")

    def test_cas_X2(self):
        self.jouer("X2")

    def test_cas_X2b(self):
        self.jouer("X2b")

    def test_cas_X1b(self):
        self.jouer("X1b")                      # m1 : nom masqué par complément, identifiant visible : le plus petit identifiant visible l'est aussi

    def test_cas_X2c(self):
        self.jouer("X2c")                      # régression : une différence nulle n'est pas protégée

    def test_cas_X2d(self):
        self.jouer("X2d")                      # m1 : nom masqué par l'écart avec l'identifiant (D5-b), l'identifiant visible l'est aussi

    def test_cas_X2e(self):
        self.jouer("X2e")                      # M2 (a) : identifiants 4, 4 et 6, nom à 14 : la borne haute est le plus grand de 4 et du plus petit visible

    def test_cas_X2f(self):
        self.jouer("X2f")                      # M2 (a) : identifiants 3 et 5, nom à 8 : le nom est masqué après le complément

    def test_cas_X3(self):
        self.jouer("X3")

    def test_cas_X4(self):
        self.jouer("X4")

    def test_cas_X5(self):
        self.jouer("X5")

    def test_cas_X6a(self):
        self.jouer("X6a")                      # régression : au plancher, corrigé par R-140

    def test_cas_X6b(self):
        self.jouer("X6b")                      # seuil de 10 : rouge avant D5-c

    def test_cas_X7(self):
        self.jouer("X7")                       # régression : intervalle étroit permis, mesuré

    def test_cas_X8(self):
        self.jouer("X8")

    def test_cas_X8c(self):
        self.jouer("X8c")                      # X8 avec des trouvés de 30 et 33 : la chaîne des semaines isolée de la règle de l'excès

    def test_cas_X8b(self):
        self.jouer("X8b")                      # M2 (c) : la chaîne des semaines du produit se lit après D3, sur les cellules publiées

    def test_cas_X9(self):
        self.jouer("X9")                       # régression : règle B de R-140

    def test_cas_X10(self):
        self.jouer("X10")

    def test_cas_X11(self):
        self.jouer("X11")

    def test_cas_X12(self):
        self.jouer("X12")

    def test_cas_X12b(self):
        self.jouer("X12b")                     # B1 : deux trouvés masqués de 4, créés 30 et sans affects 22 : 8 = somme des bornes hautes


    def test_cas_X12c(self):
        self.jouer("X12c")                     # revue 2, B1 : un seul terme masqué publié (une version non retenue ne se voit pas dans les lignes)

    def test_cas_X12d(self):
        self.jouer("X12d")                     # revue 2, B2 : créés 30, sans affects 10, trouvés 18, 4 et 2, excès 4 : somme dérivée 2 sous le seuil

    def test_cas_X18(self):
        self.jouer("X18")                      # fuite du tri Opus : D5-e masque sans affects seul, D2 repasse jusqu'au point fixe et masque les créés

    def test_cas_X21(self):
        self.jouer("X21")                      # revue 4, M1 : un trouvé nul retenu est un terme caché (3 termes cachés, somme 12 = 3 x 4)

    def test_cas_X20(self):
        self.jouer("X20")                      # revue 3 : D5-d dans la boucle, après D2 : 10 et 13 côte à côte sont masqués

    def test_cas_X19(self):
        self.jouer("X19")                      # revue 3, M1 : le retard du produit boucle (b3 puis b4), la vue SQL aussi

    def test_cas_X14(self):
        self.jouer("X14")                      # 5.11 : nom masqué par complément, identifiants visibles 15 et 8 : tous deux masqués

    def test_cas_X15(self):
        self.jouer("X15")                      # revue 2, M4 : nom sous le seuil, un identifiant visible : il est masqué


    def test_cas_X23(self):
        self.jouer("X23")                      # D15, groupe 6 : la chaîne et la ligne croisées, le créé de la semaine deux vaut 24 (rouge avant 6.4)

    def test_cas_X16(self):
        self.jouer("X16")                      # 5.11 : nom 19, identifiants 6, 5, 8 : tous masqués

    def test_cas_X17(self):
        self.jouer("X17")                      # 5.11 : nom 14, identifiants 1, 8, 5 : tous les visibles masqués



    # Correction de D2, variante a1n (conception D19, R-20261122-08, tâche 25.1) : X43 à X46 et X22, rouges contre main sauf X45a et X45b (gardes)
    def test_cas_X43(self):
        self.jouer("X43")                      # ligne du retard, items 21, tranches 4, 4, 4, 4 et 5 : A1 échoue (S = 16 = Σhi), les cinq tranches sont masquées, items reste publié

    def test_cas_X44(self):
        self.jouer("X44")                      # nom 13, identifiants 5, 4 et 4 : A1 échoue (S = 8 = Σhi), les trois identifiants sont masqués

    def test_cas_X45a(self):
        self.jouer("X45a")                     # A1e : cinq identifiants de 1, compte 5 : le compte moins Σlo (0) est sous le seuil, le compte est masqué (garde : vert sur main)

    def test_cas_X45b(self):
        self.jouer("X45b")                     # quatre identifiants de 1, compte 4 : le compte et les identifiants sont masqués par la primaire (garde : vert sur main)

    def test_cas_X46(self):
        self.jouer("X46")                      # qualité, audité 17, verdicts 4, 4, 4 et 5 : A1 échoue (S = 12 = Σhi), les quatre verdicts sont masqués, audité reste publié




    def test_cas_X22(self):
        self.jouer("X22")                      # D10, R9, A1q : équipes A et B à 4 audités, C à 30, produit 38 : somme des masqués 8 = Σhi, la ligne du produit est masquée

    # Argus review of 563d82c51 (mothra-slice-2): unplanned share per team crossed with the blocked share view
    def test_cas_X50a(self):
        self.jouer("X50a")

    def test_cas_X50b(self):
        self.jouer("X50b")

    def test_cas_X50c(self):
        self.jouer("X50c")

    def test_cas_X50d(self):
        self.jouer("X50d")

    def test_cas_X50e(self):
        self.jouer("X50e")

    # Argus review of ce7429179 (mothra-slice-2): a single hidden team and few items without a team
    def test_cas_X50f(self):
        self.jouer("X50f")

    def test_cas_X50g(self):
        self.jouer("X50g")

    # Argus review of 77d47e991 (mothra-slice-2): a team with no planned item is not a hidden term of the planned relation
    def test_cas_X50h(self):
        self.jouer("X50h")

class Consommation(unittest.TestCase):
    def test_le_fichier_est_bien_forme_et_couvre_x1_a_x12(self):
        donnees = charger()
        self.assertIn("python", donnees["players"])
        identifiants = [c["id"] for c in donnees["cases"]]
        self.assertEqual(len(identifiants), len(set(identifiants)), "identifiant en double")
        for attendu in ATTENDUS:
            self.assertTrue(any(re.fullmatch(rf"{attendu}[a-z]?", i) for i in identifiants), f"contre-exemple absent : {attendu}")
        for cas in donnees["cases"]:
            for champ in ("id", "kind", "title", "regression", "view", "threshold", "cells", "columns", "rows", "masked"):
                self.assertIn(champ, cas, f"{cas.get('id')} : champ {champ}")
            self.assertGreaterEqual(cas["threshold"], fv.PLANCHER, cas["id"])
            for colonne in cas["cells"]:
                self.assertIn(colonne, cas["columns"], f"{cas['id']} : colonne jugée absente des colonnes")

    def test_donnees_synthetiques_seulement(self):
        for cas in charger()["cases"]:
            vues = [cas] + list(cas.get("related", {}).values())
            for vue in vues:
                for ligne in vue["rows"]:
                    equipe = ligne.get("team")
                    if equipe is not None:
                        self.assertRegex(equipe, RE_EQUIPE_SYNTHETIQUE, f"{cas['id']} : nom d'équipe non synthétique")
                    if ligne.get("jira_team_id") is not None:
                        self.assertRegex(ligne["jira_team_id"], RE_IDENTIFIANT, f"{cas['id']} : identifiant non synthétique")

    def test_tous_les_cas_sont_joues_par_le_joueur_python(self):
        manquants = cas_non_joues(charger(), JoueurPython, RACINE / "mothra")
        self.assertEqual([m for m in manquants if not m.startswith("npm")], [], "cas non joués par le joueur Python")

    def test_le_joueur_typescript_n_est_plus_liste(self):
        """masking-optional, tâche 4.1 : la parité avec TypeScript est retirée, le masquage des sessions est celui de Python seul."""
        self.assertEqual(charger()["players"], ["python"])

    def test_un_fichier_typescript_qui_nomme_le_fichier_sans_lister_chaque_identifiant_n_est_pas_un_joueur(self):
        faux = {"players": ["npm"], "cases": [{"id": "X1", "kind": "masquer_vue"}, {"id": "X2", "kind": "masquer_vue"}]}
        with tempfile.TemporaryDirectory() as dossier:
            racine = Path(dossier)
            (racine / "joueur.test.ts").write_text("import cas from '../contrats/cas-masquage.json'\nconst joues = ['X1']\n", encoding="utf-8")
            self.assertEqual(cas_non_joues(faux, JoueurPython, racine), ["npm:X2"])
            (racine / "joueur.test.ts").write_text("import cas from '../contrats/cas-masquage.json'\nconst joues = ['X1', \"X2\"]\n", encoding="utf-8")
            self.assertEqual(cas_non_joues(faux, JoueurPython, racine), [])

    def test_chaque_cas_donne_une_entree_non_masquee_la_ou_une_regle_doit_agir_ou_est_un_temoin_de_format(self):
        """Revue R-144, m2 : une cellule attendue masquée déjà nulle en entrée ne prouve aucune règle. Chaque cas qui attend des cellules masquées
        en donne au moins une dont la valeur d'entrée n'est pas nulle, sinon il porte `witness` (témoin de format, annoncé comme tel)."""
        for cas in charger()["cases"]:
            if not cas["masked"] or cas.get("witness") is True:
                continue
            noms, lignes = tableau(cas)
            agit = any(lignes[rang][noms.index(colonne)] is not None for rang, colonne in cas["masked"])
            self.assertTrue(agit, f"{cas['id']} : toutes les cellules attendues masquées sont déjà nulles en entrée, ni règle ni témoin déclaré")

    def test_un_cas_ignore_par_le_joueur_fait_echouer_la_consommation(self):
        faux = {"players": ["python"], "cases": [
            {"id": "Z99", "kind": "masquer_vue"},                       # aucun test_cas_Z99
            {"id": "X1", "kind": "inconnue"},                           # sorte inconnue
            {"id": "X2", "kind": "masquer_vue"},
        ]}
        self.assertEqual(cas_non_joues(faux, JoueurPython), ["Z99", "X1"])

    def test_un_cas_saute_fait_echouer_la_consommation(self):
        class Saute(unittest.TestCase):
            @unittest.skip("sauté")
            def test_cas_S1(self):
                pass

        faux = {"players": ["python"], "cases": [{"id": "S1", "kind": "masquer_vue"}]}
        self.assertEqual(cas_non_joues(faux, Saute), ["S1"])

    def test_npm_liste_sans_joueur_typescript_fait_echouer_la_consommation(self):
        faux = {"players": ["python", "npm"], "cases": []}
        with tempfile.TemporaryDirectory() as dossier:
            vide = Path(dossier)
            self.assertEqual(cas_non_joues(faux, JoueurPython, vide), ["npm"])
            (vide / "contrat.test.ts").write_text("import cas from '../contrats/cas-masquage.json'\n", encoding="utf-8")
            self.assertEqual(cas_non_joues(faux, JoueurPython, vide), [])


class ConsommationRelations(unittest.TestCase):
    """Le fichier des cas de relations (contrats/cas-masquage-relations.json, tâche 25.1) : joueur Python seul, identifiants uniques sur les deux fichiers
    (conception D8, réponse M15 (b)), même forme et mêmes données synthétiques que le fichier principal."""

    def test_le_fichier_est_bien_forme_et_n_a_que_le_joueur_python(self):
        donnees = charger(FICHIER_RELATIONS)
        self.assertEqual(donnees["players"], ["python"])
        self.assertIn("X22", [c["id"] for c in donnees["cases"]])
        for cas in donnees["cases"]:
            for champ in ("id", "kind", "title", "regression", "view", "threshold", "cells", "columns", "rows", "masked"):
                self.assertIn(champ, cas, f"{cas.get('id')} : champ {champ}")
            self.assertGreaterEqual(cas["threshold"], fv.PLANCHER, cas["id"])
            for colonne in cas["cells"]:
                self.assertIn(colonne, cas["columns"], f"{cas['id']} : colonne jugée absente des colonnes")

    def test_un_identifiant_est_unique_sur_les_deux_fichiers(self):
        identifiants = [c["id"] for c in charger()["cases"] + charger(FICHIER_RELATIONS)["cases"]]
        self.assertEqual(len(identifiants), len(set(identifiants)), "identifiant en double entre les deux fichiers")
        for attendu in ("X43", "X44", "X45a", "X45b", "X46", "X22"):
            self.assertIn(attendu, identifiants)

    def test_donnees_synthetiques_seulement(self):
        for cas in charger(FICHIER_RELATIONS)["cases"]:
            for vue in [cas] + list(cas.get("related", {}).values()):
                for ligne in vue["rows"]:
                    if ligne.get("team") is not None:
                        self.assertRegex(ligne["team"], RE_EQUIPE_SYNTHETIQUE, f"{cas['id']} : nom d'équipe non synthétique")

    def test_tous_les_cas_sont_joues_par_le_joueur_python(self):
        self.assertEqual(cas_non_joues(charger(FICHIER_RELATIONS), JoueurPython), [], "cas de relations non joués par le joueur Python")

    def test_chaque_cas_donne_une_entree_non_masquee_la_ou_une_regle_doit_agir(self):
        for cas in charger(FICHIER_RELATIONS)["cases"]:
            if not cas["masked"] or cas.get("witness") is True:
                continue
            noms, lignes = tableau(cas)
            self.assertTrue(any(lignes[rang][noms.index(colonne)] is not None for rang, colonne in cas["masked"]),
                            f"{cas['id']} : toutes les cellules attendues masquées sont déjà nulles en entrée, ni règle ni témoin déclaré")


if __name__ == "__main__":
    unittest.main()
