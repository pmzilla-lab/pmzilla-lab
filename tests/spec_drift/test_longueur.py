"""
Tests de la longueur des exigences de tools/spec_drift.py (tâche 1.4, design D6, niveau U).

    python3 -I -m unittest discover -s tests/spec_drift -t . -q

Arbres jetables faits dans les tests ; aucun fichier du dépôt n'est lu ni écrit. L'oracle (niveau C) est dans test_oracle.py.
"""
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import spec_drift  # noqa: E402


def ecrire(chemin, texte):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(texte.encode("utf-8"))


def lancer(racine):
    lignes = []
    code = spec_drift.main(["check"], racine=racine, sortie=lignes.append)
    return code, lignes


def exigence(nom, corps, scenario=True):
    """Bloc d'exigence : titre, corps, puis (par défaut) un scénario qui ne compte pas dans la longueur."""
    bloc = f"### Requirement: {nom}\n{corps}\n"
    if scenario:
        bloc += "\n#### Scenario: Cas\n- **WHEN** a\n- **THEN** b\n"
    return bloc


def phrase_trop_longue(change, capacite, nom, n):
    return f"spec_drift : signalement : trop longue : {change} : {capacite} : « {nom} » : {n} caractères (plus de 500)"


class Arbre:
    def __init__(self, testcase):
        self._d = tempfile.TemporaryDirectory()
        testcase.addCleanup(self._d.cleanup)
        self.racine = Path(self._d.name)
        (self.racine / "openspec/changes").mkdir(parents=True)

    def delta(self, change, capacite, texte):
        ecrire(self.racine / "openspec/changes" / change / "specs" / capacite / "spec.md", texte)

    def base(self, capacite, texte):
        ecrire(self.racine / "openspec/specs" / capacite / "spec.md", "## Requirements\n\n" + texte)

    def instantane(self):
        return {str(p.relative_to(self.racine)): p.read_bytes() for p in sorted(self.racine.rglob("*")) if p.is_file()}


class TestMesure(unittest.TestCase):
    """La fonction de mesure : texte de l'exigence comme OpenSpec le lit une fois le delta fusionné."""

    def test_500_caracteres(self):
        self.assertEqual(spec_drift.longueur(exigence("N", "x" * 500)), 500)

    def test_501_caracteres(self):
        self.assertEqual(spec_drift.longueur(exigence("N", "x" * 501)), 501)

    def test_le_titre_ne_compte_pas(self):
        self.assertEqual(spec_drift.longueur(exigence("N" * 300, "x" * 10)), 10)

    def test_le_scenario_ne_compte_pas(self):
        bloc = exigence("N", "x" * 10) + "- " + "y" * 800 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 10)

    def test_lignes_rognees_jointes_par_un_retour_a_la_ligne_et_lignes_blanches_sautees(self):
        bloc = "### Requirement: N\n  " + "a" * 250 + "  \n\n\n" + "b" * 250 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 501)

    def test_fins_de_ligne_crlf(self):
        bloc = "### Requirement: N\r\n" + "a" * 10 + "\r\n" + "b" * 10 + "\r\n"
        self.assertEqual(spec_drift.longueur(bloc), 21)

    def test_bloc_de_code_clos_saute(self):
        bloc = "### Requirement: N\n" + "a" * 10 + "\n```\n" + "z" * 900 + "\n```\n" + "b" * 10 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 21)

    def test_titre_dans_un_bloc_de_code_ne_termine_pas_le_texte(self):
        bloc = "### Requirement: N\n" + "a" * 10 + "\n~~~\n#### Scenario: dans le code\n~~~\n" + "b" * 10 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 21)

    def test_bloc_de_code_jamais_clos_saute_jusqu_a_la_fin(self):
        bloc = "### Requirement: N\n" + "a" * 10 + "\n```\n" + "z" * 900 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 10)

    def test_ligne_de_metadonnees_sautee_quand_du_texte_reste(self):
        bloc = "### Requirement: N\n**ID**: R-1\n" + "a" * 10 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 10)

    def test_texte_fait_seulement_de_metadonnees_les_garde(self):
        bloc = "### Requirement: N\n**Constraint**: The system MUST x\n**ID**: R-1\n"
        self.assertEqual(spec_drift.longueur(bloc), len("**Constraint**: The system MUST x\n**ID**: R-1"))

    def test_corps_vide_le_titre_fait_le_texte(self):
        # OpenSpec lit le titre de la section, « Requirement: » compris.
        self.assertEqual(spec_drift.longueur("### Requirement:  Nom court \n"), len("Requirement:  Nom court"))

    def test_un_titre_de_niveau_quelconque_termine_le_texte(self):
        bloc = "### Requirement: N\n" + "a" * 10 + "\n##### Autre\n" + "b" * 900 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), 10)

    def test_une_ligne_commencant_par_diese_sans_espace_n_est_pas_un_titre(self):
        bloc = "### Requirement: N\n#hashtag " + "a" * 10 + "\n"
        self.assertEqual(spec_drift.longueur(bloc), len("#hashtag ") + 10)

    def test_unites_utf16_comme_openspec(self):
        # JavaScript compte les points de code hors plan de base pour deux unités.
        self.assertEqual(spec_drift.longueur(exigence("N", "é" * 10 + "\U0001F600" * 3)), 16)


class TestCheckLongueur(unittest.TestCase):
    def test_500_caracteres_acceptes(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n" + exigence("Vue", "x" * 500))
        self.assertEqual(lancer(arbre.racine), (0, ["spec_drift : aucun écart"]))

    def test_501_caracteres_signales_sans_changer_le_code(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n" + exigence("Vue", "x" * 501))
        self.assertEqual(
            lancer(arbre.racine),
            (0, [phrase_trop_longue("chg", "cap", "Vue", 501), "spec_drift : aucun écart"]),
        )

    def test_bloc_modified_mesure_comme_un_bloc_added(self):
        arbre = Arbre(self)
        arbre.base("cap", exigence("Vue", "court", scenario=False))
        arbre.delta("chg", "cap", "## MODIFIED Requirements\n\n" + exigence("Vue", "x" * 600))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertIn(phrase_trop_longue("chg", "cap", "Vue", 600), lignes)

    def test_bloc_modified_renomme_signale_sous_son_nouveau_nom(self):
        arbre = Arbre(self)
        arbre.base("cap", exigence("Ancien", "court", scenario=False))
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n- FROM: `### Requirement: Ancien`\n- TO: `### Requirement: Nouveau`\n\n"
            "## MODIFIED Requirements\n\n" + exigence("Nouveau", "x" * 501),
        )
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertIn(phrase_trop_longue("chg", "cap", "Nouveau (renommé depuis Ancien)", 501), lignes)

    def test_bloc_removed_et_bloc_renamed_non_mesures(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## REMOVED Requirements\n\n" + exigence("Vue", "x" * 900))
        self.assertEqual(lancer(arbre.racine), (0, ["spec_drift : aucun écart"]))

    def test_base_non_mesuree(self):
        arbre = Arbre(self)
        arbre.base("cap", exigence("Vue", "x" * 900))
        arbre.delta("chg", "autre", "## ADDED Requirements\n\n" + exigence("Ailleurs", "court"))
        self.assertEqual(lancer(arbre.racine), (0, ["spec_drift : aucun écart"]))

    def test_base_non_mesuree_meme_quand_un_change_modifie_une_autre_exigence(self):
        arbre = Arbre(self)
        arbre.base("cap", exigence("Longue", "x" * 900, scenario=False) + "\n" + exigence("Vue", "court", scenario=False))
        arbre.delta("chg", "cap", "## MODIFIED Requirements\n\n" + exigence("Vue", "court aussi"))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertFalse([ligne for ligne in lignes if "trop longue" in ligne], lignes)

    def test_chaque_change_chaque_capacite_chaque_exigence_triees(self):
        arbre = Arbre(self)
        arbre.delta("b-chg", "cap", "## ADDED Requirements\n\n" + exigence("Z", "x" * 501))
        arbre.delta(
            "a-chg",
            "cap-b",
            "## ADDED Requirements\n\n" + exigence("Y", "x" * 502) + "\n" + exigence("X", "x" * 503),
        )
        arbre.delta("a-chg", "cap-a", "## ADDED Requirements\n\n" + exigence("W", "x" * 504))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(
            lignes,
            [
                phrase_trop_longue("a-chg", "cap-a", "W", 504),
                phrase_trop_longue("a-chg", "cap-b", "X", 503),
                phrase_trop_longue("a-chg", "cap-b", "Y", 502),
                phrase_trop_longue("b-chg", "cap", "Z", 501),
                "spec_drift : aucun écart",
            ],
        )

    def test_signalement_apres_les_rouges_et_avant_la_ligne_de_fin_sans_etre_compte(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## MODIFIED Requirements\n\n" + exigence("Vue", "x" * 501))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            [
                "spec_drift : absente de main : chg : cap : « Vue »",
                "spec_drift : signalement : sans base : chg : cap : « Vue »",
                phrase_trop_longue("chg", "cap", "Vue", 501),
                "spec_drift : 1 écart(s)",
            ],
        )

    def test_rouge_et_signalement_de_longueur_gardent_le_code_1(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## MODIFIED Requirements\n\n" + exigence("Vue", "x" * 501))
        code, _ = lancer(arbre.racine)
        self.assertEqual(code, 1)

    def test_delta_illisible_code_3(self):
        arbre = Arbre(self)
        chemin = arbre.racine / "openspec/changes/chg/specs/cap/spec.md"
        chemin.parent.mkdir(parents=True)
        chemin.write_bytes(b"\xff\xfe\x00bad")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 3)
        self.assertEqual(len(lignes), 1)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible"), lignes)

    def test_check_n_ecrit_rien(self):
        arbre = Arbre(self)
        arbre.base("cap", exigence("Longue", "x" * 900))
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n" + exigence("Vue", "x" * 501))
        avant = arbre.instantane()
        lancer(arbre.racine)
        self.assertEqual(arbre.instantane(), avant)

    def test_la_mesure_de_check_est_la_fonction_publique(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n" + exigence("Vue", "x" * 500))
        original = spec_drift.longueur
        spec_drift.longueur = lambda bloc: 501
        self.addCleanup(setattr, spec_drift, "longueur", original)
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertIn(phrase_trop_longue("chg", "cap", "Vue", 501), lignes)


if __name__ == "__main__":
    unittest.main()
