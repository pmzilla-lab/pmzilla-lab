"""
Tests du lecteur de blocs, du nom de base et de l'empreinte de tools/spec_drift.py (tâche 1.1, design D2).

    python3 -I -m unittest discover -s tests/spec_drift -t . -q

Arbres jetables faits dans les tests ; aucun fichier du dépôt n'est lu.
"""
import hashlib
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


SPEC = (
    "# Titre\n\n## Requirements\n\n"
    "### Requirement: Alpha\nLe système DOIT faire alpha.\n\n#### Scenario: un\n- **WHEN** a\n- **THEN** b\n\n\n"
    "### Requirement: Beta\nTexte beta.\n"
)


class TestLecteurDeBlocs(unittest.TestCase):
    def test_deux_blocs_dans_l_ordre(self):
        blocs = spec_drift.lire_blocs(SPEC)
        self.assertEqual([b[0] for b in blocs], ["Alpha", "Beta"])

    def test_le_bloc_va_de_l_entete_a_la_ligne_avant_la_suivante(self):
        blocs = dict(spec_drift.lire_blocs(SPEC))
        self.assertEqual(
            blocs["Alpha"],
            "### Requirement: Alpha\nLe système DOIT faire alpha.\n\n#### Scenario: un\n- **WHEN** a\n- **THEN** b",
        )

    def test_les_lignes_blanches_finales_sont_retirees(self):
        blocs = dict(spec_drift.lire_blocs(SPEC))
        self.assertFalse(blocs["Alpha"].endswith("\n"))
        self.assertEqual(blocs["Beta"], "### Requirement: Beta\nTexte beta.")

    def test_un_titre_de_niveau_2_termine_le_bloc(self):
        texte = "### Requirement: A\nun\n## REMOVED Requirements\nnon\n"
        self.assertEqual(dict(spec_drift.lire_blocs(texte))["A"], "### Requirement: A\nun")

    def test_un_titre_de_niveau_3_termine_le_bloc(self):
        texte = "### Requirement: A\nun\n### Autre titre\nnon\n"
        self.assertEqual(dict(spec_drift.lire_blocs(texte))["A"], "### Requirement: A\nun")

    def test_un_titre_de_niveau_4_ne_termine_pas_le_bloc(self):
        texte = "### Requirement: A\nun\n#### Scenario: s\nsuite\n"
        self.assertIn("#### Scenario: s", dict(spec_drift.lire_blocs(texte))["A"])

    def test_fins_de_ligne_crlf_lues_comme_lf(self):
        lf = "### Requirement: A\nun\ndeux\n"
        crlf = lf.replace("\n", "\r\n")
        self.assertEqual(spec_drift.lire_blocs(crlf), spec_drift.lire_blocs(lf))

    def test_nom_rogne(self):
        blocs = spec_drift.lire_blocs("### Requirement:   Alpha  \ntexte\n")
        self.assertEqual(blocs[0][0], "Alpha")

    def test_fin_de_fichier_termine_le_bloc(self):
        blocs = spec_drift.lire_blocs("### Requirement: A\nun")
        self.assertEqual(blocs, [("A", "### Requirement: A\nun")])

    def test_sans_bloc(self):
        self.assertEqual(spec_drift.lire_blocs("# Titre\n\ntexte\n"), [])

    def test_noms_egaux_seulement(self):
        blocs = dict(spec_drift.lire_blocs("### Requirement: Alpha\nx\n### Requirement: alpha\ny\n"))
        self.assertEqual(set(blocs), {"Alpha", "alpha"})
        self.assertIsNone(spec_drift.bloc_de(spec_drift.lire_blocs("### Requirement: Alpha\nx\n"), "Alph"))
        self.assertIsNone(spec_drift.bloc_de(spec_drift.lire_blocs("### Requirement: Alpha\nx\n"), "alpha"))
        self.assertEqual(
            spec_drift.bloc_de(spec_drift.lire_blocs("### Requirement: Alpha\nx\n"), "Alpha"),
            "### Requirement: Alpha\nx",
        )


class TestSectionsDuDelta(unittest.TestCase):
    DELTA = (
        "## ADDED Requirements\n\n### Requirement: Neuf\nun\n\n"
        "## MODIFIED Requirements\n\n### Requirement: Mod1\ndeux\n\n#### Scenario: s\nz\n\n### Requirement: Mod2\ntrois\n\n"
        "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien`\n- TO: `### Requirement: Mod2`\n"
    )

    def test_blocs_par_section(self):
        sections = spec_drift.lire_delta(self.DELTA)
        self.assertEqual([n for n, _ in sections["ADDED"]], ["Neuf"])
        self.assertEqual([n for n, _ in sections["MODIFIED"]], ["Mod1", "Mod2"])

    def test_section_absente_est_vide(self):
        sections = spec_drift.lire_delta("## ADDED Requirements\n\n### Requirement: A\nx\n")
        self.assertEqual(sections["MODIFIED"], [])
        self.assertEqual(sections["RENAMED"], {})

    def test_renommages_to_vers_from(self):
        self.assertEqual(spec_drift.lire_delta(self.DELTA)["RENAMED"], {"Mod2": "Ancien"})

    def test_le_bloc_modifie_garde_son_texte_complet(self):
        mods = dict(spec_drift.lire_delta(self.DELTA)["MODIFIED"])
        self.assertEqual(mods["Mod1"], "### Requirement: Mod1\ndeux\n\n#### Scenario: s\nz")


class TestNomDeBase(unittest.TestCase):
    def test_nom_propre_sans_renommage(self):
        self.assertEqual(spec_drift.nom_de_base("Alpha", {}), "Alpha")

    def test_nom_cible_d_un_renommage_donne_le_nom_from(self):
        self.assertEqual(spec_drift.nom_de_base("Neuf nom", {"Neuf nom": "Ancien nom"}), "Ancien nom")

    def test_renommage_d_un_autre_bloc_ne_joue_pas(self):
        self.assertEqual(spec_drift.nom_de_base("Alpha", {"Neuf nom": "Ancien nom"}), "Alpha")

    def test_renommage_du_meme_delta_suivi_sur_arbre_jetable(self):
        with tempfile.TemporaryDirectory() as d:
            racine = Path(d)
            ecrire(
                racine / "openspec/specs/cap/spec.md",
                "## Requirements\n\n### Requirement: Ancien nom\nTexte de base.\n",
            )
            ecrire(
                racine / "openspec/changes/chg/specs/cap/spec.md",
                "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
                "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
            )
            delta = spec_drift.lire_delta((racine / "openspec/changes/chg/specs/cap/spec.md").read_text(encoding="utf-8"))
            nom, _ = delta["MODIFIED"][0]
            base = spec_drift.nom_de_base(nom, delta["RENAMED"])
            self.assertEqual(base, "Ancien nom")
            bloc = spec_drift.bloc_de_base(racine, "cap", base)
            self.assertEqual(bloc, "### Requirement: Ancien nom\nTexte de base.")

    def test_bloc_de_base_absent(self):
        with tempfile.TemporaryDirectory() as d:
            racine = Path(d)
            ecrire(racine / "openspec/specs/cap/spec.md", "### Requirement: A\nx\n")
            self.assertIsNone(spec_drift.bloc_de_base(racine, "cap", "B"))
            self.assertIsNone(spec_drift.bloc_de_base(racine, "autre", "A"))


class TestEmpreinte(unittest.TestCase):
    def test_sha256_hexadecimal_des_octets_utf8_du_bloc(self):
        bloc = "### Requirement: É\nLe système DOIT é.\n"
        attendu = hashlib.sha256(bloc.encode("utf-8")).hexdigest()
        self.assertEqual(spec_drift.empreinte(bloc), attendu)
        self.assertEqual(len(spec_drift.empreinte(bloc)), 64)

    def test_empreinte_du_bloc_lu_ignore_fins_de_ligne_et_blancs_finaux(self):
        a = dict(spec_drift.lire_blocs("### Requirement: A\r\nun\r\n\r\n\r\n"))["A"]
        b = dict(spec_drift.lire_blocs("### Requirement: A\nun\n"))["A"]
        self.assertEqual(spec_drift.empreinte(a), spec_drift.empreinte(b))

    def test_un_caractere_change_l_empreinte(self):
        self.assertNotEqual(spec_drift.empreinte("### Requirement: A\nun"), spec_drift.empreinte("### Requirement: A\nUn"))

    def test_empreinte_du_bloc_de_base_sur_arbre_jetable(self):
        with tempfile.TemporaryDirectory() as d:
            racine = Path(d)
            ecrire(racine / "openspec/specs/cap/spec.md", "### Requirement: A\nun\n\n### Requirement: B\ndeux\n")
            bloc = spec_drift.bloc_de_base(racine, "cap", "A")
            self.assertEqual(spec_drift.empreinte(bloc), hashlib.sha256(b"### Requirement: A\nun").hexdigest())


if __name__ == "__main__":
    unittest.main()
