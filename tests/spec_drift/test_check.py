"""
Tests de la sous-commande check de tools/spec_drift.py (tâche 1.3, design D4 et D5).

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


def lancer(racine, argv=("check",)):
    """Lance main sur l'arbre jetable ; rend (code, lignes imprimées)."""
    lignes = []
    code = spec_drift.main(list(argv), racine=racine, sortie=lignes.append)
    return code, lignes


def modifie(*blocs):
    return "## MODIFIED Requirements\n\n" + "\n".join(blocs)


BLOC_BASE = "### Requirement: Vue\nTexte de base.\n"
BLOC_CHANGE = "### Requirement: Vue\nTexte du change.\n"
EMPREINTE_BASE = empreinte_de("### Requirement: Vue\nTexte de base.")
ZERO = "0" * 64


class Arbre:
    """Arbre jetable : openspec/specs et openspec/changes."""

    def __init__(self, testcase):
        self._d = tempfile.TemporaryDirectory()
        testcase.addCleanup(self._d.cleanup)
        self.racine = Path(self._d.name)
        (self.racine / "openspec/changes").mkdir(parents=True)

    def base(self, capacite, texte):
        ecrire(self.racine / "openspec/specs" / capacite / "spec.md", "## Requirements\n\n" + texte)

    def delta(self, change, capacite, texte):
        ecrire(self.racine / "openspec/changes" / change / "specs" / capacite / "spec.md", texte)

    def bases(self, change, texte=None):
        chemin = self.racine / "openspec/changes" / change / "bases.txt"
        if texte is not None:
            ecrire(chemin, texte)
        return chemin

    def instantane(self):
        return {
            str(p.relative_to(self.racine)): p.read_bytes()
            for p in sorted(self.racine.rglob("*"))
            if p.is_file()
        }

    def change_estampille(self, change="chg", capacite="cap"):
        """Un change dont le bloc « Vue » est estampillé sur la base courante."""
        self.base(capacite, BLOC_BASE)
        self.delta(change, capacite, modifie(BLOC_CHANGE))
        self.bases(change, f"#\n{capacite}\tVue\t{EMPREINTE_BASE}\n")


class TestCheckVert(unittest.TestCase):
    def test_base_notee_et_inchangee_aucun_ecart(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(lignes, ["spec_drift : aucun écart"])

    def test_stamp_puis_check_aucun_ecart(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        self.assertEqual(lancer(arbre.racine, ["stamp", "chg"])[0], 0)
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(lignes, ["spec_drift : aucun écart"])

    def test_aucun_change_ouvert(self):
        arbre = Arbre(self)
        code, lignes = lancer(arbre.racine)
        self.assertEqual((code, lignes), (0, ["spec_drift : aucun écart"]))

    def test_change_archive_et_dossier_cache_ignores(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("archive/ancien", "cap", modifie(BLOC_CHANGE))
        arbre.delta(".cache", "cap", modifie(BLOC_CHANGE))
        ecrire(arbre.racine / "openspec/changes/README.md", "pas un change\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual((code, lignes), (0, ["spec_drift : aucun écart"]))

    def test_bloc_added_seul_sans_base_requise(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n### Requirement: Neuve\nTexte.\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual((code, lignes), (0, ["spec_drift : aucun écart"]))

    def test_bloc_renomme_suivi_par_son_nom_from(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Ancien nom\nTexte de base.\n")
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
        )
        arbre.bases("chg", f"#\ncap\tAncien nom\t{empreinte_de('### Requirement: Ancien nom' + chr(10) + 'Texte de base.')}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual((code, lignes), (0, ["spec_drift : aucun écart"]))

    def test_bloc_renomme_sous_son_nouveau_nom_est_orphelin(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Ancien nom\nTexte de base.\n")
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
        )
        arbre.bases("chg", f"#\ncap\tNeuf nom\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : ligne de base orpheline : chg : cap : « Neuf nom »", lignes)
        self.assertIn("spec_drift : signalement : sans base : chg : cap : « Ancien nom »", lignes)

    def test_change_sans_bloc_modified_mais_avec_fichier_de_bases(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n### Requirement: Neuve\nTexte.\n")
        arbre.bases("chg", f"#\ncap\tVue\t{EMPREINTE_BASE}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            ["spec_drift : ligne de base orpheline : chg : cap : « Vue »", "spec_drift : 1 écart(s)"],
        )


class TestCheckRouge(unittest.TestCase):
    def test_derive(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.base("cap", "### Requirement: Vue\nTexte de base modifié sur main.\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            [
                "spec_drift : dérive : chg : cap : « Vue » : l'exigence de main a changé depuis la base notée",
                "spec_drift : 1 écart(s)",
            ],
        )

    def test_absente_de_main(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Autre\nTexte.\n")
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        arbre.bases("chg", f"#\ncap\tVue\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            ["spec_drift : absente de main : chg : cap : « Vue »", "spec_drift : 1 écart(s)"],
        )

    def test_absente_de_main_quand_la_capacite_n_existe_pas(self):
        arbre = Arbre(self)
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        arbre.bases("chg", f"#\ncap\tVue\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(lignes[0], "spec_drift : absente de main : chg : cap : « Vue »")

    def test_absente_de_main_sous_le_nom_from_d_un_renommage(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Autre\nTexte.\n")
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
        )
        arbre.bases("chg", f"#\ncap\tAncien nom\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(lignes[0], "spec_drift : absente de main : chg : cap : « Ancien nom »")

    def test_ligne_de_base_orpheline(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        with arbre.bases("chg").open("a", encoding="utf-8") as f:
            f.write(f"cap\tDisparue\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            ["spec_drift : ligne de base orpheline : chg : cap : « Disparue »", "spec_drift : 1 écart(s)"],
        )

    def test_ligne_orpheline_d_une_autre_capacite(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.bases("chg", f"#\nautre\tVue\t{EMPREINTE_BASE}\ncap\tVue\t{EMPREINTE_BASE}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            ["spec_drift : ligne de base orpheline : chg : autre : « Vue »", "spec_drift : 1 écart(s)"],
        )

    def test_ligne_en_double_la_seconde_est_orpheline(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.bases("chg", f"#\ncap\tVue\t{EMPREINTE_BASE}\ncap\tVue\t{EMPREINTE_BASE}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            ["spec_drift : ligne de base orpheline : chg : cap : « Vue »", "spec_drift : 1 écart(s)"],
        )

    def _illisible(self, contenu, numero):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.bases("chg", contenu)
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1, contenu)
        self.assertIn(f"spec_drift : ligne de base illisible : chg : ligne {numero}", lignes, contenu)
        self.assertEqual(lignes[-1], "spec_drift : 1 écart(s)", contenu)
        return lignes

    def test_ligne_illisible_deux_champs(self):
        self._illisible(f"#\ncap\t{EMPREINTE_BASE}\n", 2)

    def test_ligne_illisible_quatre_champs(self):
        self._illisible(f"#\ncap\tVue\t{EMPREINTE_BASE}\textra\n", 2)

    def test_ligne_illisible_empreinte_trop_courte(self):
        self._illisible(f"#\ncap\tVue\t{EMPREINTE_BASE[:63]}\n", 2)

    def test_ligne_illisible_empreinte_non_hexadecimale(self):
        self._illisible(f"#\ncap\tVue\t{'g' * 64}\n", 2)

    def test_ligne_illisible_champs_separes_par_des_espaces(self):
        self._illisible(f"#\ncap Vue {EMPREINTE_BASE}\n", 2)

    def test_ligne_illisible_ligne_blanche(self):
        self._illisible(f"#\n\ncap\tVue\t{EMPREINTE_BASE}\n", 2)

    def test_ligne_illisible_numero_compte_les_commentaires(self):
        self._illisible(f"# un\n# deux\n# trois\nn'importe quoi\ncap\tVue\t{EMPREINTE_BASE}\n", 4)

    def test_ligne_illisible_n_empeche_pas_la_ligne_valide_voisine(self):
        lignes = self._illisible(f"#\nmauvaise\ncap\tVue\t{EMPREINTE_BASE}\n", 3 - 1)
        self.assertEqual(len(lignes), 2)

    def test_commentaire_et_empreinte_en_majuscules_acceptes(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.bases("chg", f"# libre\n# autre\ncap\tVue\t{EMPREINTE_BASE.upper()}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual((code, lignes), (0, ["spec_drift : aucun écart"]))

    def test_fins_de_ligne_crlf_du_delta_de_la_base_et_du_fichier_de_bases(self):
        arbre = Arbre(self)
        ecrire(
            arbre.racine / "openspec/specs/cap/spec.md",
            "## Requirements\r\n\r\n### Requirement: Vue\r\nTexte de base.\r\n",
        )
        ecrire(
            arbre.racine / "openspec/changes/chg/specs/cap/spec.md",
            "## MODIFIED Requirements\r\n\r\n### Requirement: Vue\r\nTexte du change.\r\n",
        )
        ecrire(arbre.racine / "openspec/changes/chg/bases.txt", f"#\r\ncap\tVue\t{EMPREINTE_BASE}\r\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual((code, lignes), (0, ["spec_drift : aucun écart"]))

    def test_deux_ecarts_rouges_comptes(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.base("cap", "### Requirement: Vue\nAutre texte.\n")
        with arbre.bases("chg").open("a", encoding="utf-8") as f:
            f.write(f"cap\tDisparue\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(lignes[-1], "spec_drift : 2 écart(s)")
        self.assertEqual(len(lignes), 3)


class TestCheckSansBase(unittest.TestCase):
    def test_sans_fichier_de_bases_signalement_sans_changer_le_code(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(
            lignes,
            ["spec_drift : signalement : sans base : chg : cap : « Vue »", "spec_drift : aucun écart"],
        )

    def test_fichier_de_bases_sans_la_ligne_du_bloc(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE + "\n### Requirement: Autre\nTexte.\n")
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE, "### Requirement: Autre\nTexte changé.\n"))
        arbre.bases("chg", f"#\ncap\tVue\t{EMPREINTE_BASE}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(
            lignes,
            ["spec_drift : signalement : sans base : chg : cap : « Autre »", "spec_drift : aucun écart"],
        )

    def test_sans_base_n_est_pas_compte_et_le_rouge_garde_le_code_1(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        arbre.delta("autre", "cap", modifie(BLOC_CHANGE))
        arbre.bases("autre", f"#\ncap\tVue\t{ZERO}\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(lignes[-1], "spec_drift : 1 écart(s)")
        self.assertIn("spec_drift : signalement : sans base : chg : cap : « Vue »", lignes)

    def test_sans_base_porte_le_nom_de_base_d_un_renommage(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Ancien nom\nTexte de base.\n")
        arbre.delta(
            "chg",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
        )
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(lignes[0], "spec_drift : signalement : sans base : chg : cap : « Ancien nom »")


class TestCheckPlusieursChanges(unittest.TestCase):
    def _deux_changes(self, arbre, noms=("zeta", "alpha")):
        arbre.base("cap", BLOC_BASE)
        for nom in noms:
            arbre.delta(nom, "cap", modifie(BLOC_CHANGE))
            arbre.bases(nom, f"#\ncap\tVue\t{EMPREINTE_BASE}\n")

    def test_exigence_modifiee_par_deux_changes_signalee_noms_tries(self):
        arbre = Arbre(self)
        self._deux_changes(arbre)
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(
            lignes,
            [
                "spec_drift : signalement : modifiée par plusieurs changes : cap : « Vue » : alpha, zeta",
                "spec_drift : aucun écart",
            ],
        )

    def test_trois_changes(self):
        arbre = Arbre(self)
        self._deux_changes(arbre, ("c", "a", "b"))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(lignes[0], "spec_drift : signalement : modifiée par plusieurs changes : cap : « Vue » : a, b, c")

    def test_un_seul_change_ne_signale_rien(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        self.assertEqual(lancer(arbre.racine), (0, ["spec_drift : aucun écart"]))

    def test_deux_changes_sur_des_exigences_differentes_ne_signalent_rien(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE + "\n### Requirement: Autre\nTexte.\n")
        arbre.delta("a", "cap", modifie(BLOC_CHANGE))
        arbre.delta("b", "cap", modifie("### Requirement: Autre\nTexte changé.\n"))
        arbre.bases("a", f"#\ncap\tVue\t{EMPREINTE_BASE}\n")
        arbre.bases("b", f"#\ncap\tAutre\t{empreinte_de('### Requirement: Autre' + chr(10) + 'Texte.')}\n")
        self.assertEqual(lancer(arbre.racine), (0, ["spec_drift : aucun écart"]))

    def test_un_bloc_added_et_un_bloc_modified_ne_se_signalent_pas(self):
        arbre = Arbre(self)
        arbre.change_estampille("a")
        arbre.delta("b", "cap", "## ADDED Requirements\n\n### Requirement: Vue\nTexte.\n")
        self.assertEqual(lancer(arbre.racine), (0, ["spec_drift : aucun écart"]))

    def test_renommage_signale_sous_le_nom_de_base(self):
        arbre = Arbre(self)
        arbre.base("cap", "### Requirement: Ancien nom\nTexte de base.\n")
        arbre.delta(
            "a",
            "cap",
            "## RENAMED Requirements\n\n- FROM: `### Requirement: Ancien nom`\n- TO: `### Requirement: Neuf nom`\n\n"
            "## MODIFIED Requirements\n\n### Requirement: Neuf nom\nTexte changé.\n",
        )
        arbre.delta("b", "cap", modifie("### Requirement: Ancien nom\nAutre texte.\n"))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertIn(
            "spec_drift : signalement : modifiée par plusieurs changes : cap : « Ancien nom » : a, b", lignes
        )


class TestCheckOrdre(unittest.TestCase):
    def test_rouges_tries_puis_signalements_puis_ligne_de_fin(self):
        arbre = Arbre(self)
        arbre.base("zeta", "### Requirement: B\nb\n\n### Requirement: A\na\n")
        arbre.base("alpha", "### Requirement: Z\nz\n")
        # change « m » : dérive sur zeta/B, dérive sur zeta/A, dérive sur alpha/Z
        arbre.delta("m", "zeta", modifie("### Requirement: B\nb2\n", "### Requirement: A\na2\n"))
        arbre.delta("m", "alpha", modifie("### Requirement: Z\nz2\n"))
        arbre.bases(
            "m",
            f"#\nzeta\tB\t{ZERO}\nzeta\tA\t{ZERO}\nalpha\tZ\t{ZERO}\nillisible\n",
        )
        # change « a » : bloc absent de main ; change « n » : sans base
        arbre.delta("a", "alpha", modifie("### Requirement: Q\nq\n"))
        arbre.bases("a", f"#\nalpha\tQ\t{ZERO}\n")
        arbre.delta("n", "alpha", modifie("### Requirement: Z\nz3\n"))
        code, lignes = lancer(arbre.racine)
        derive = "l'exigence de main a changé depuis la base notée"
        self.assertEqual(code, 1)
        self.assertEqual(
            lignes,
            [
                "spec_drift : absente de main : a : alpha : « Q »",
                "spec_drift : ligne de base illisible : m : ligne 5",
                f"spec_drift : dérive : m : alpha : « Z » : {derive}",
                f"spec_drift : dérive : m : zeta : « A » : {derive}",
                f"spec_drift : dérive : m : zeta : « B » : {derive}",
                "spec_drift : signalement : sans base : n : alpha : « Z »",
                "spec_drift : signalement : modifiée par plusieurs changes : alpha : « Z » : m, n",
                "spec_drift : 5 écart(s)",
            ],
        )

    def test_la_ligne_de_fin_est_toujours_la_derniere(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("a", "cap", modifie(BLOC_CHANGE))
        arbre.delta("b", "cap", modifie(BLOC_CHANGE))
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 0)
        self.assertEqual(lignes[-1], "spec_drift : aucun écart")
        self.assertEqual(len([l for l in lignes if l.startswith("spec_drift : signalement")]), 3)


class TestCheckConstats(unittest.TestCase):
    def test_constats_rend_une_liste_que_la_sortie_ne_fait_que_mettre_en_forme(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.base("cap", "### Requirement: Vue\nAutre texte.\n")
        constats = spec_drift.constats(arbre.racine)
        self.assertIsInstance(constats, list)
        self.assertEqual(len(constats), 1)
        c = constats[0]
        self.assertEqual((c.genre, c.change, c.capacite, c.exigence), ("dérive", "chg", "cap", "Vue"))
        self.assertTrue(c.rouge)
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 1)
        self.assertEqual(len(lignes), len(constats) + 1)

    def test_constats_distingue_rouge_et_signalement(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        constats = spec_drift.constats(arbre.racine)
        self.assertEqual([(c.genre, c.rouge) for c in constats], [("sans base", False)])

    def test_constats_ne_lit_que_l_arbre_donne(self):
        arbre = Arbre(self)
        self.assertEqual(spec_drift.constats(arbre.racine), [])


class TestCheckNEcritRien(unittest.TestCase):
    def _inchange(self, arbre):
        avant = arbre.instantane()
        lancer(arbre.racine)
        self.assertEqual(arbre.instantane(), avant)

    def test_arbre_vert(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        self._inchange(arbre)

    def test_arbre_rouge_et_signalements(self):
        arbre = Arbre(self)
        arbre.change_estampille("a")
        arbre.delta("b", "cap", modifie(BLOC_CHANGE))
        arbre.base("cap", "### Requirement: Vue\nAutre texte.\n")
        with arbre.bases("a").open("a", encoding="utf-8") as f:
            f.write("illisible\n")
        self._inchange(arbre)

    def test_fichier_de_bases_perime_non_retire(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", "## ADDED Requirements\n\n### Requirement: Neuve\nTexte.\n")
        arbre.bases("chg", f"#\ncap\tVue\t{EMPREINTE_BASE}\n")
        self._inchange(arbre)
        self.assertTrue(arbre.bases("chg").is_file())

    def test_fins_de_ligne_crlf_non_normalisees(self):
        arbre = Arbre(self)
        ecrire(arbre.racine / "openspec/changes/chg/bases.txt", f"#\r\ncap\tVue\t{EMPREINTE_BASE}\r\n")
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        self._inchange(arbre)

    def test_aucun_fichier_cree_dans_un_arbre_sans_bases(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        arbre.delta("chg", "cap", modifie(BLOC_CHANGE))
        self._inchange(arbre)
        self.assertFalse(arbre.bases("chg").exists())


class TestCheckCalculImpossible(unittest.TestCase):
    def test_delta_illisible_code_3(self):
        arbre = Arbre(self)
        arbre.base("cap", BLOC_BASE)
        chemin = arbre.racine / "openspec/changes/chg/specs/cap/spec.md"
        chemin.parent.mkdir(parents=True)
        chemin.write_bytes(b"## MODIFIED Requirements\n\n### Requirement: Vue\n\xff\xfe\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 3)
        self.assertEqual(len(lignes), 1)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible ("))
        self.assertTrue(lignes[0].endswith(")"))

    def test_dossier_openspec_changes_absent_code_3(self):
        arbre = Arbre(self)
        (arbre.racine / "openspec/changes").rmdir()
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 3)
        self.assertEqual(lignes, ["spec_drift : calcul impossible (openspec/changes absent)"])

    def test_fichier_de_bases_illisible_code_3(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        arbre.bases("chg").write_bytes(b"#\n\xff\xfe\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 3)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible ("))

    def test_spec_de_base_illisible_code_3(self):
        arbre = Arbre(self)
        arbre.change_estampille()
        (arbre.racine / "openspec/specs/cap/spec.md").write_bytes(b"\xff\xfe\n")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 3)
        self.assertTrue(lignes[0].startswith("spec_drift : calcul impossible ("))

    def test_rien_n_est_imprime_d_autre_en_code_3(self):
        arbre = Arbre(self)
        arbre.change_estampille("a")
        arbre.delta("b", "cap", modifie(BLOC_CHANGE))
        (arbre.racine / "openspec/changes/b/specs/cap/spec.md").write_bytes(b"\xff")
        code, lignes = lancer(arbre.racine)
        self.assertEqual(code, 3)
        self.assertEqual(len(lignes), 1)


class TestCheckUsage(unittest.TestCase):
    def test_check_avec_argument_en_trop_code_2(self):
        arbre = Arbre(self)
        code, lignes = lancer(arbre.racine, ["check", "mon-change"])
        self.assertEqual(code, 2)
        self.assertEqual(lignes, ["spec_drift : usage : spec_drift.py check | stamp <change>"])


if __name__ == "__main__":
    unittest.main()
