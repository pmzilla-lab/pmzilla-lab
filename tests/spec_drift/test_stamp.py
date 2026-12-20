"""
Tests de la sous-commande stamp de tools/spec_drift.py (tâche 1.2, design D3).

    python3 -I -m unittest discover -s tests/spec_drift -t . -q

Arbres jetables faits dans les tests ; aucun fichier du dépôt n'est lu ni écrit.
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


def empreinte_de(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def lancer(racine, argv):
    """Lance main sur l'arbre jetable ; rend (code, lignes imprimées)."""
    lignes = []
    code = spec_drift.main(argv, racine=racine, sortie=lignes.append)
    return code, lignes


def delta_modifie(*blocs, avant=""):
    return avant + "## MODIFIED Requirements\n\n" + "\n".join(blocs)


VUES_BASE = (
    "### Requirement: Known views\n"
    "Le système DOIT connaître les vues.\n"
    "- vue_a\n- vue_b\n- vue_c\n"
)
VUES_CHANGE = (
    "### Requirement: Known views\n"
    "Le système DOIT connaître les vues.\n"
)


class Arbre:
    """Arbre jetable : openspec/specs et openspec/changes."""

    def __init__(self, testcase):
        self._d = tempfile.TemporaryDirectory()
        testcase.addCleanup(self._d.cleanup)
        self.racine = Path(self._d.name)

    def base(self, capacite, texte):
        ecrire(self.racine / "openspec/specs" / capacite / "spec.md", "## Requirements\n\n" + texte)

    def delta(self, change, capacite, texte):
        ecrire(self.racine / "openspec/changes" / change / "specs" / capacite / "spec.md", texte)

    def bases(self, change):
        return self.racine / "openspec/changes" / change / "bases.txt"

    def instantane(self):
        return {str(p.relative_to(self.racine)): p.read_bytes() for p in sorted(self.racine.rglob("*")) if p.is_file()}


class TestStampEcrit(unittest.TestCase):
    def test_rejeu_known_views_trois_lignes_retirees(self):
        arbre = Arbre(self)
        arbre.base("cap", VUES_BASE)
        arbre.delta("chg", "cap", delta_modifie(VUES_CHANGE))
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        sortie = "\n".join(lignes)
        self.assertIn("--- main", sortie)
        self.assertIn("+++ chg", sortie)
        for vue in ("- vue_a", "- vue_b", "- vue_c"):
            self.assertIn("-" + vue, [l for l in sortie.split("\n")])
        retirees = [l for l in sortie.split("\n") if l.startswith("-") and not l.startswith("---")]
        self.assertEqual(len(retirees), 3)
        self.assertEqual(lignes[-1], "spec_drift : base notée : chg : 1 exigence(s)")

    def test_ligne_de_bases_au_format(self):
        arbre = Arbre(self)
        arbre.base("cap", VUES_BASE)
        arbre.delta("chg", "cap", delta_modifie(VUES_CHANGE))
        lancer(arbre.racine, ["stamp", "chg"])
        contenu = arbre.bases("chg").read_text(encoding="utf-8")
        lignes = contenu.split("\n")
        self.assertEqual(lignes[-1], "")
        self.assertTrue(lignes[0].startswith("#"))
        self.assertIn("spec_drift.py", lignes[0])
        empreinte_attendue = empreinte_de(VUES_BASE.rstrip("\n"))
        self.assertEqual(lignes[1], "cap\tKnown views\t" + empreinte_attendue)
        self.assertEqual(len(lignes), 3)

    def test_trie_par_capacite_puis_nom_et_une_ligne_par_bloc(self):
        arbre = Arbre(self)
        arbre.base("zeta", "### Requirement: B\nb\n\n### Requirement: A\na\n")
        arbre.base("alpha", "### Requirement: Z\nz\n")
        arbre.delta("chg", "zeta", delta_modifie("### Requirement: B\nb2\n", "### Requirement: A\na2\n"))
        arbre.delta("chg", "alpha", delta_modifie("### Requirement: Z\nz2\n"))
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        donnees = [l.split("\t")[:2] for l in arbre.bases("chg").read_text(encoding="utf-8").split("\n") if l and not l.startswith("#")]
        self.assertEqual(donnees, [["alpha", "Z"], ["zeta", "A"], ["zeta", "B"]])
        self.assertEqual(lignes[-1], "spec_drift : base notée : chg : 3 exigence(s)")

    def test_bloc_renomme_estampille_sous_son_nom_from(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Ancien nom\nTexte de base.\n")
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
        )
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        donnees = [l for l in arbre.bases("chg").read_text(encoding="utf-8").split("\n") if l and not l.startswith("#")]
        self.assertEqual(donnees, ["cap\tAncien nom\t" + empreinte_de("### Requirement: Ancien nom\nTexte de base.")])
        self.assertIn("-Texte de base.", lignes)
        self.assertIn("+Texte changé.", lignes)

    def test_fichier_reecrit_en_entier_a_chaque_stamp(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta("chg", "cap", delta_modifie("### Requirement: A\na2\n"))
        ecrire(arbre.bases("chg"), "# ancien\ncap\tVieux\t" + "0" * 64 + "\n")
        lancer(arbre.racine, ["stamp", "chg"])
        contenu = arbre.bases("chg").read_text(encoding="utf-8")
        self.assertNotIn("Vieux", contenu)
        self.assertNotIn("# ancien", contenu)

    def test_les_blocs_added_ne_sont_pas_estampilles(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta(
            "chg",
            "cap",
            "## ADDED Requirements\n\n### Requirement: Neuf\nn\n\n## MODIFIED Requirements\n\n### Requirement: A\na2\n",
        )
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(lignes[-1], "spec_drift : base notée : chg : 1 exigence(s)")


class TestStampBlocAbsent(unittest.TestCase):
    def test_bloc_absent_de_main_rien_n_est_ecrit(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta("chg", "cap", delta_modifie("### Requirement: Inconnu\nx\n"))
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : rien n'est écrit : chg : cap : « Inconnu » absente de main", lignes)
        self.assertEqual(arbre.instantane(), avant)

    def test_le_fichier_precedent_reste_tel_quel(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta("chg", "cap", delta_modifie("### Requirement: A\na2\n", "### Requirement: B\nb\n"))
        ecrire(arbre.bases("chg"), "# precedent\ncap\tA\t" + "1" * 64 + "\n")
        avant = arbre.bases("chg").read_bytes()
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        self.assertEqual(arbre.bases("chg").read_bytes(), avant)
        self.assertEqual(
            [l for l in lignes if l.startswith("spec_drift : rien n'est écrit")],
            ["spec_drift : rien n'est écrit : chg : cap : « B » absente de main"],
        )

    def test_chaque_bloc_absent_est_nomme_sous_son_nom_de_base(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Autre\na\n")
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien`\n- TO: `### Requirement: Neuf`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf\nx\n\n### Requirement: Seul\ny\n",
        )
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        absentes = [l for l in lignes if l.startswith("spec_drift : rien n'est écrit")]
        self.assertEqual(
            absentes,
            [
                "spec_drift : rien n'est écrit : chg : cap : « Ancien » absente de main",
                "spec_drift : rien n'est écrit : chg : cap : « Seul » absente de main",
            ],
        )

    def test_capacite_sans_spec_de_base_est_absente(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", delta_modifie("### Requirement: A\na\n"))
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : rien n'est écrit : chg : cap : « A » absente de main", lignes)
        self.assertFalse(arbre.bases("chg").exists())


class TestStampSansBlocModified(unittest.TestCase):
    def test_fichier_perime_retire_avec_sa_phrase(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n### Requirement: Neuf\nn\n")
        ecrire(arbre.bases("chg"), "# x\ncap\tA\t" + "2" * 64 + "\n")
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertFalse(arbre.bases("chg").exists())
        self.assertEqual(lignes[-1], "spec_drift : aucun bloc MODIFIED : chg : fichier de bases retiré")

    def test_sans_fichier_rien_n_est_ecrit(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n### Requirement: Neuf\nn\n")
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(lignes, ["spec_drift : aucun bloc MODIFIED : chg"])
        self.assertEqual(arbre.instantane(), avant)

    def test_change_sans_aucun_delta(self):
        arbre = Arbre(self)
        (arbre.racine / "openspec/changes/chg").mkdir(parents=True)
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(lignes, ["spec_drift : aucun bloc MODIFIED : chg"])


class TestStampNeTouchePasLeReste(unittest.TestCase):
    def test_seul_le_bases_du_change_nomme_est_ecrit(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        arbre.delta("chg", "cap", delta_modifie("### Requirement: A\na2\n"))
        arbre.delta("autre", "cap", delta_modifie("### Requirement: A\na3\n"))
        ecrire(arbre.bases("autre"), "# autre\n")
        avant = arbre.instantane()
        code, _ = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        apres = arbre.instantane()
        changes = {k for k in apres if apres.get(k) != avant.get(k)} | {k for k in avant if k not in apres}
        self.assertEqual(changes, {"openspec/changes/chg/bases.txt"})

    def test_retrait_ne_touche_que_le_bases_du_change_nomme(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n### Requirement: N\nn\n")
        ecrire(arbre.bases("chg"), "# x\n")
        ecrire(arbre.bases("autre"), "# autre\n")
        avant = arbre.instantane()
        lancer(arbre.racine, ["stamp", "chg"])
        apres = arbre.instantane()
        disparus = {k for k in avant if k not in apres}
        self.assertEqual(disparus, {"openspec/changes/chg/bases.txt"})
        self.assertEqual({k for k in apres if apres[k] != avant[k]}, set())


class TestCodesEtPhrases(unittest.TestCase):
    USAGE = "spec_drift : usage : spec_drift.py check | stamp <change>"

    def test_sans_argument_de_change(self):
        arbre = Arbre(self)
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp"])
        self.assertEqual(code, 2)
        self.assertEqual(lignes, [self.USAGE])
        self.assertEqual(arbre.instantane(), avant)

    def test_change_inconnu(self):
        arbre = Arbre(self)
        (arbre.racine / "openspec/changes").mkdir(parents=True)
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp", "fantome"])
        self.assertEqual(code, 2)
        self.assertEqual(lignes, ["spec_drift : change inconnu ou archivé : fantome"])
        self.assertEqual(arbre.instantane(), avant)

    def test_change_archive(self):
        arbre = Arbre(self)
        ecrire(arbre.racine / "openspec/changes/archive/2026-01-01-vieux/proposal.md", "x\n")
        for nom in ("archive", "2026-01-01-vieux"):
            code, lignes = lancer(arbre.racine, ["stamp", nom])
            self.assertEqual(code, 2)
            self.assertEqual(lignes, ["spec_drift : change inconnu ou archivé : " + nom])

    def test_trop_d_arguments(self):
        arbre = Arbre(self)
        code, lignes = lancer(arbre.racine, ["stamp", "a", "b"])
        self.assertEqual(code, 2)
        self.assertEqual(lignes, [self.USAGE])

    def test_nom_de_change_avec_separateur_est_inconnu(self):
        arbre = Arbre(self)
        (arbre.racine / "openspec/changes/chg").mkdir(parents=True)
        code, lignes = lancer(arbre.racine, ["stamp", "../chg"])
        self.assertEqual(code, 2)
        self.assertEqual(lignes, ["spec_drift : change inconnu ou archivé : ../chg"])

    def test_sans_sous_commande_ou_inconnue(self):
        arbre = Arbre(self)
        for argv in ([], ["autre"]):
            code, lignes = lancer(arbre.racine, argv)
            self.assertEqual(code, 2)
            self.assertEqual(lignes, [self.USAGE])

    def test_delta_illisible_code_3(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: A\na\n")
        chemin = arbre.racine / "openspec/changes/chg/specs/cap/spec.md"
        chemin.parent.mkdir(parents=True)
        chemin.write_bytes(b"## MODIFIED Requirements\n\n### Requirement: A\n\xff\xfe\n")
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 3)
        self.assertEqual(len(lignes), 1)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible ("))
        self.assertTrue(lignes[0].endswith(")"))
        self.assertEqual(arbre.instantane(), avant)

    def test_spec_de_base_illisible_code_3(self):
        arbre = Arbre(self)
        ecrire(arbre.racine / "openspec/changes/chg/specs/cap/spec.md", delta_modifie("### Requirement: A\na\n"))
        base = arbre.racine / "openspec/specs/cap/spec.md"
        base.parent.mkdir(parents=True)
        base.write_bytes(b"### Requirement: A\n\xff\n")
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 3)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible ("))
        self.assertFalse(arbre.bases("chg").exists())

    def test_sans_dossier_openspec_code_3(self):
        with tempfile.TemporaryDirectory() as d:
            code, lignes = lancer(Path(d), ["stamp", "chg"])
        self.assertEqual(code, 3)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible ("))


if __name__ == "__main__":
    unittest.main()
