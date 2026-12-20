"""
bash tools/ci_local.sh run --travail spec_drift

Tests des précisions de spec-drift-check (R-20261126-21, R-20261126-22, R-20261126-23) :
exigence absente de main mais ajoutée par un change ouvert, nom d'un bloc renommé dans
« trop longue », ligne d'attente de bases.txt, rouge « sans base après archive ».
Écrits depuis la spécification seule (design D3, D4, D6, tableau des phrases), t1 :
« sans base » et « trop longue » sont des signalements.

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
    lignes = []
    code = spec_drift.main(argv, racine=racine, sortie=lignes.append)
    return code, lignes


def bloc(nom, texte="t"):
    return "### Requirement: %s\n%s\n" % (nom, texte)


def modifie(*blocs, avant=""):
    return avant + "## MODIFIED Requirements\n\n" + "\n".join(blocs)


def ajoute(*blocs):
    return "## ADDED Requirements\n\n" + "\n".join(blocs)


def renomme(ancien, neuf):
    return "## RENAMED Requirements\n\n- FROM: `### Requirement: %s`\n- TO: `### Requirement: %s`\n\n" % (ancien, neuf)


PREFIXE = "spec_drift : "


class Arbre:
    def __init__(self, testcase):
        self._d = tempfile.TemporaryDirectory()
        testcase.addCleanup(self._d.cleanup)
        self.racine = Path(self._d.name)
        (self.racine / "openspec/changes").mkdir(parents=True)
        (self.racine / "openspec/specs").mkdir(parents=True)

    def base(self, capacite, texte):
        ecrire(self.racine / "openspec/specs" / capacite / "spec.md", "## Requirements\n\n" + texte)

    def delta(self, change, capacite, texte):
        ecrire(self.racine / "openspec/changes" / change / "specs" / capacite / "spec.md", texte)

    def archive(self, change, capacite, texte, date="2026-11-26"):
        ecrire(self.racine / "openspec/changes/archive" / (date + "-" + change) / "specs" / capacite / "spec.md", texte)

    def bases(self, change):
        return self.racine / "openspec/changes" / change / "bases.txt"

    def ecrire_bases(self, change, texte):
        ecrire(self.bases(change), texte)

    def donnees_bases(self, change):
        contenu = self.bases(change).read_text(encoding="utf-8")
        return [l for l in contenu.split("\n") if l and not l.startswith("#")]

    def instantane(self):
        return {str(p.relative_to(self.racine)): p.read_bytes() for p in sorted(self.racine.rglob("*")) if p.is_file()}


def signalement_ajoutee(change, capacite, exigence, ajouteurs):
    return "%ssignalement : absente de main, ajoutée par un change ouvert : %s : %s : « %s » : %s" % (
        PREFIXE, change, capacite, exigence, ajouteurs)


def signalement_ignore(change, capacite, exigence, ajouteurs):
    return "%ssignalement : bloc ignoré, exigence ajoutée par un change ouvert : %s : %s : « %s » : %s" % (
        PREFIXE, change, capacite, exigence, ajouteurs)


def arbre_bloc_ajoute_ailleurs(testcase):
    """Base : A. chg modifie Neuf, que le change ouvert « ajout » ajoute."""
    arbre = Arbre(testcase)
    arbre.base("cap", bloc("A", "a"))
    arbre.delta("ajout", "cap", ajoute(bloc("Neuf", "n")))
    arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
    return arbre


# ---------------------------------------------------------------- R-21 : check, signalement


class TestCheckAjouteeParUnChangeOuvert(unittest.TestCase):
    def test_signalement_nomme_le_change_et_ne_change_pas_le_code(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn(signalement_ajoutee("chg", "cap", "Neuf", "ajout"), lignes)
        self.assertEqual(lignes[-1], "spec_drift : aucun écart")

    def test_seul_constat_du_bloc_ni_absente_de_main_ni_sans_base(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        _, lignes = lancer(arbre.racine, ["check"])
        for ligne in lignes:
            if "« Neuf »" in ligne:
                self.assertNotIn("absente de main :", ligne.replace("signalement : absente de main, ajoutée", ""))
                self.assertNotIn("sans base", ligne)
        concernees = [l for l in lignes if "« Neuf »" in l]
        self.assertEqual(concernees, [signalement_ajoutee("chg", "cap", "Neuf", "ajout")])

    def test_avec_un_bases_dont_la_ligne_d_attente_nomme_un_change_ouvert(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tattente\tajout\n")
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertEqual([l for l in lignes if "« Neuf »" in l], [signalement_ajoutee("chg", "cap", "Neuf", "ajout")])
        self.assertEqual(lignes[-1], "spec_drift : aucun écart")
        self.assertEqual(arbre.instantane(), avant)

    def test_plusieurs_changes_ajouteurs_tries_et_separes_par_virgule_espace(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("zz-ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("aa-ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn(signalement_ajoutee("chg", "cap", "Neuf", "aa-ajout, zz-ajout"), lignes)

    def test_une_autre_capacite_ne_compte_pas_rouge_absente_de_main(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "autre", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : absente de main : chg : cap : « Neuf »", lignes)
        self.assertNotIn(signalement_ajoutee("chg", "cap", "Neuf", "ajout"), lignes)
        self.assertEqual(lignes[-1], "spec_drift : 1 écart(s)")

    def test_un_nom_different_ne_compte_pas_correspondance_exacte(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : absente de main : chg : cap : « Neuf »", lignes)

    def test_aucun_change_n_ajoute_rouge_absente_de_main(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : absente de main : chg : cap : « Neuf »", lignes)
        self.assertEqual(lignes[-1], "spec_drift : 1 écart(s)")
        self.assertFalse([l for l in lignes if "signalement : absente de main" in l])

    def test_le_change_lui_meme_n_est_pas_un_autre_change(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("chg", "cap", ajoute(bloc("Neuf", "n")) + "\n" + modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : absente de main : chg : cap : « Neuf »", lignes)

    def test_un_change_archive_n_est_pas_un_change_ouvert(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.archive("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : absente de main : chg : cap : « Neuf »", lignes)
        self.assertFalse([l for l in lignes if "ajoutée par un change ouvert" in l])

    def test_bloc_renomme_cherche_son_nom_de_base_chez_les_ajouteurs(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("Ancien", "n")))
        arbre.delta("chg", "cap", renomme("Ancien", "Neuf") + modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn(signalement_ajoutee("chg", "cap", "Ancien", "ajout"), lignes)

    def test_bloc_renomme_l_ajout_du_nouveau_nom_ne_compte_pas(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", renomme("Ancien", "Neuf") + modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : absente de main : chg : cap : « Ancien »", lignes)

    def test_ordre_rouges_puis_signalements_puis_ligne_de_fin(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        arbre.delta("chg2", "cap", modifie(bloc("Seul", "s")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        rouge = "spec_drift : absente de main : chg2 : cap : « Seul »"
        report = signalement_ajoutee("chg", "cap", "Neuf", "ajout")
        self.assertIn(rouge, lignes)
        self.assertIn(report, lignes)
        self.assertLess(lignes.index(rouge), lignes.index(report))
        self.assertEqual(lignes[-1], "spec_drift : 1 écart(s)")


# ---------------------------------------------------------------- R-21 : « trop longue » d'un bloc renommé


class TestTropLongueBlocRenomme(unittest.TestCase):
    LONG = "x" * 501

    def _arbre_renomme(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Ancien nom", "court"))
        arbre.delta("chg", "cap", renomme("Ancien nom", "Neuf nom") + modifie(bloc("Neuf nom", self.LONG)))
        return arbre

    def test_les_deux_noms_dans_le_signalement(self):
        arbre = self._arbre_renomme()
        code, _ = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn(
            "spec_drift : signalement : trop longue : chg : cap : « Neuf nom (renommé depuis Ancien nom) » : 501 caractères (plus de 500)",
            lignes,
        )

    def test_bloc_non_renomme_garde_le_nom_seul(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Nom", "court"))
        arbre.delta("chg", "cap", modifie(bloc("Nom", self.LONG)))
        lancer(arbre.racine, ["stamp", "chg"])
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn("spec_drift : signalement : trop longue : chg : cap : « Nom » : 501 caractères (plus de 500)", lignes)
        self.assertFalse([l for l in lignes if "renommé depuis" in l])

    def test_bloc_renomme_ajoute_garde_le_nom_seul(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Ancien nom", "court"))
        arbre.delta("chg", "cap", renomme("Ancien nom", "Neuf nom") + modifie(bloc("Neuf nom", "court")) + "\n" + ajoute(bloc("Autre", self.LONG)))
        lancer(arbre.racine, ["stamp", "chg"])
        _, lignes = lancer(arbre.racine, ["check"])
        self.assertIn("spec_drift : signalement : trop longue : chg : cap : « Autre » : 501 caractères (plus de 500)", lignes)
        self.assertFalse([l for l in lignes if "renommé depuis" in l])

    def test_les_autres_constats_gardent_le_nom_de_base_seul(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Ancien nom", "court"))
        arbre.delta("chg", "cap", renomme("Ancien nom", "Neuf nom") + modifie(bloc("Neuf nom", "neuf")))
        lancer(arbre.racine, ["stamp", "chg"])
        arbre.base("cap", bloc("Ancien nom", "court change"))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn(
            "spec_drift : dérive : chg : cap : « Ancien nom » : l'exigence de main a changé depuis la base notée", lignes
        )
        self.assertFalse([l for l in lignes if "renommé depuis" in l])


# ---------------------------------------------------------------- R-22, R-23 : stamp et la ligne d'attente


class TestStampLigneDAttente(unittest.TestCase):
    def test_ecrit_la_ligne_d_attente_imprime_le_signalement_sort_en_0(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("A", "a2"), bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertIn(signalement_ignore("chg", "cap", "Neuf", "ajout"), lignes)
        self.assertEqual(
            arbre.donnees_bases("chg"),
            ["cap\tA\t" + empreinte_de("### Requirement: A\na"), "cap\tNeuf\tattente\tajout"],
        )
        self.assertEqual(lignes[-1], "spec_drift : base notée : chg : 1 exigence(s)")

    def test_le_compte_de_la_ligne_de_fin_ne_compte_que_les_lignes_de_base(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(lignes[-1], "spec_drift : base notée : chg : 0 exigence(s)")
        self.assertEqual(arbre.donnees_bases("chg"), ["cap\tNeuf\tattente\tajout"])

    def test_la_premiere_ligne_est_toujours_le_commentaire_de_l_outil(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        lancer(arbre.racine, ["stamp", "chg"])
        premiere = arbre.bases("chg").read_text(encoding="utf-8").split("\n")[0]
        self.assertTrue(premiere.startswith("#"))
        self.assertIn("spec_drift.py", premiere)

    def test_change_ajouteurs_tries_et_separes_par_virgule_sans_espace(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("zz-ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("aa-ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(arbre.donnees_bases("chg"), ["cap\tNeuf\tattente\taa-ajout,zz-ajout"])
        self.assertIn(signalement_ignore("chg", "cap", "Neuf", "aa-ajout, zz-ajout"), lignes)

    def test_bloc_renomme_la_ligne_d_attente_porte_le_nom_de_base(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("Ancien", "n")))
        arbre.delta("chg", "cap", renomme("Ancien", "Neuf") + modifie(bloc("Neuf", "n2")))
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(arbre.donnees_bases("chg"), ["cap\tAncien\tattente\tajout"])
        self.assertIn(signalement_ignore("chg", "cap", "Ancien", "ajout"), lignes)

    def test_seul_le_bases_du_change_nomme_est_ecrit(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        avant = arbre.instantane()
        lancer(arbre.racine, ["stamp", "chg"])
        apres = arbre.instantane()
        modifies = {k for k in apres if apres[k] != avant.get(k)} | {k for k in avant if k not in apres}
        self.assertEqual(modifies, {"openspec/changes/chg/bases.txt"})

    def test_une_autre_capacite_ne_compte_pas_rien_n_est_ecrit(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "autre", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : rien n'est écrit : chg : cap : « Neuf » absente de main", lignes)
        self.assertEqual(arbre.instantane(), avant)

    def test_un_bloc_absent_de_main_et_ajoute_par_personne_bloque_toute_l_ecriture(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2"), bloc("Seul", "s")))
        arbre.ecrire_bases("chg", "# precedent\ncap\tA\t" + "1" * 64 + "\n")
        avant = arbre.instantane()
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : rien n'est écrit : chg : cap : « Seul » absente de main", lignes)
        self.assertEqual(arbre.instantane(), avant)

    def test_un_change_archive_n_est_pas_un_ajouteur(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.archive("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        avant = arbre.instantane()
        code, _ = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 1)
        self.assertEqual(arbre.instantane(), avant)


class TestStampRemplaceLaLigneDAttente(unittest.TestCase):
    def test_exigence_sur_main_la_ligne_d_attente_devient_une_ligne_de_base(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Neuf", "n"))
        arbre.archive("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tattente\tajout\n")
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(arbre.donnees_bases("chg"), ["cap\tNeuf\t" + empreinte_de("### Requirement: Neuf\nn")])
        self.assertNotIn("attente", arbre.bases("chg").read_text(encoding="utf-8"))
        self.assertEqual(lignes[-1], "spec_drift : base notée : chg : 1 exigence(s)")
        self.assertFalse([l for l in lignes if "bloc ignoré" in l])

    def test_apres_ce_stamp_check_rend_zero(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Neuf", "n"))
        arbre.archive("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tattente\tajout\n")
        lancer(arbre.racine, ["stamp", "chg"])
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertEqual(lignes[-1], "spec_drift : aucun écart")

    def test_bloc_encore_ajoute_la_ligne_d_attente_est_recalculee(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("nouvel-ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tattente\tvieil-ajout\n")
        code, lignes = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(arbre.donnees_bases("chg"), ["cap\tNeuf\tattente\tnouvel-ajout"])
        self.assertIn(signalement_ignore("chg", "cap", "Neuf", "nouvel-ajout"), lignes)

    def test_rejouer_le_stamp_donne_le_meme_fichier(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        lancer(arbre.racine, ["stamp", "chg"])
        premier = arbre.bases("chg").read_bytes()
        code, _ = lancer(arbre.racine, ["stamp", "chg"])
        self.assertEqual(code, 0)
        self.assertEqual(arbre.bases("chg").read_bytes(), premier)


# ---------------------------------------------------------------- R-23 : check et la ligne d'attente


class TestCheckSansBaseApresArchive(unittest.TestCase):
    PHRASE = "spec_drift : sans base après archive : chg : cap : « Neuf » : ajout"

    def _arbre_archive(self, bases="# c\ncap\tNeuf\tattente\tajout\n"):
        arbre = Arbre(self)
        arbre.base("cap", bloc("Neuf", "n"))
        arbre.archive("ajout", "cap", ajoute(bloc("Neuf", "n")))
        arbre.delta("chg", "cap", modifie(bloc("Neuf", "n2")))
        if bases is not None:
            arbre.ecrire_bases("chg", bases)
        return arbre

    def test_rouge_des_t1_et_seul_constat_du_bloc(self):
        arbre = self._arbre_archive()
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn(self.PHRASE, lignes)
        self.assertEqual([l for l in lignes if "« Neuf »" in l], [self.PHRASE])
        self.assertEqual(lignes[-1], "spec_drift : 1 écart(s)")

    def test_le_nom_est_celui_de_la_ligne_d_attente_pas_le_dossier_date(self):
        arbre = self._arbre_archive()
        _, lignes = lancer(arbre.racine, ["check"])
        self.assertFalse([l for l in lignes if "2026-11-26-ajout" in l])

    def test_un_seul_change_archive_parmi_deux_nomme_l_archive(self):
        arbre = self._arbre_archive(bases="# c\ncap\tNeuf\tattente\tajout,autre-ouvert\n")
        arbre.delta("autre-ouvert", "cap", ajoute(bloc("Neuf", "n")))
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn(self.PHRASE, lignes)
        self.assertFalse([l for l in lignes if "ajoutée par un change ouvert" in l])

    def test_sans_ligne_d_attente_un_ancien_archive_reste_un_signalement_sans_base(self):
        arbre = self._arbre_archive(bases=None)
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn("spec_drift : signalement : sans base : chg : cap : « Neuf »", lignes)
        self.assertFalse([l for l in lignes if "après archive" in l])
        self.assertEqual(lignes[-1], "spec_drift : aucun écart")

    def test_un_bases_sans_ligne_pour_le_bloc_reste_un_signalement_sans_base(self):
        arbre = self._arbre_archive(bases="# c\n")
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertIn("spec_drift : signalement : sans base : chg : cap : « Neuf »", lignes)
        self.assertFalse([l for l in lignes if "après archive" in l])

    def test_la_branche_d_archive_qui_pose_la_base_rend_zero(self):
        arbre = self._arbre_archive()
        lancer(arbre.racine, ["stamp", "chg"])
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertEqual(lignes[-1], "spec_drift : aucun écart")


class TestCheckLignesDAttenteInvalides(unittest.TestCase):
    def test_ligne_d_attente_sans_bloc_modified_est_orpheline(self):
        arbre = Arbre(self)
        arbre.base("cap", bloc("A", "a"))
        arbre.delta("ajout", "cap", ajoute(bloc("Gone", "g")))
        arbre.delta("chg", "cap", modifie(bloc("A", "a2")))
        arbre.ecrire_bases("chg", "# c\ncap\tA\t" + empreinte_de("### Requirement: A\na") + "\ncap\tGone\tattente\tajout\n")
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : ligne de base orpheline : chg : cap : « Gone »", lignes)

    def test_ligne_d_attente_a_quatrieme_champ_vide_est_illisible(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tattente\t\n")
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : ligne de base illisible : chg : ligne 2", lignes)

    def test_quatre_champs_dont_le_troisieme_n_est_pas_attente_est_illisible(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tautre\tajout\n")
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 1)
        self.assertIn("spec_drift : ligne de base illisible : chg : ligne 2", lignes)

    def test_une_ligne_d_attente_bien_formee_n_est_pas_illisible(self):
        arbre = arbre_bloc_ajoute_ailleurs(self)
        arbre.ecrire_bases("chg", "# c\ncap\tNeuf\tattente\tajout\n")
        code, lignes = lancer(arbre.racine, ["check"])
        self.assertEqual(code, 0)
        self.assertFalse([l for l in lignes if "illisible" in l or "orpheline" in l])


if __name__ == "__main__":
    unittest.main()
