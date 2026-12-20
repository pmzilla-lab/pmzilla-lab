"""
tools/preuve_arbre.py, le mot `conteneur-seul` (change workflow-pruning, design U-D3, U-D6 ; tâche 5.4 ; requirement de la preuve du conteneur seule) : la ligne de preuve du conteneur de l'arbre sans la passe Mac pour une branche dont la
plage ne touche aucun chemin de classe sensible ou juge ni de la liste de masquage (critère unique select_suites.passe_mac_exigee, R-20261215-61, -78, -99 ; plage ou liste illisible : exigée) ; jamais avec la forme du crochet pre-push (aucune base) ; la marque de retour U-D6 le supprime ; l'ordre des mots ; `--base`.

    bash tests/run_all.sh preuve_arbre

Niveau G sur un dépôt jetable (tests/preuve_arbre/test_legere.py : AvecDepot, doubles du sélecteur et du contrôle de masquage) et un vrai processus pour la ligne de commande. Remplace : rien (preuve neuve). Retrait : avec la
clause de retour U-D6 rendue permanente.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_legere import AvecDepot, SORTIE_PLAGE, OUTIL, preuve_arbre  # noqa: E402

PHASES = "portable,base,e2e"
LISTE_JUGE = "tools/j.py  #[juge] outillage de fin\ntools/s.py  #[sensible] donnees reelles\n"
# le double du sélecteur de la suite légère, qui rend la ligne du critère unique par le vrai select_suites (la plage de la branche lue dans le dépôt jetable)
DELEGUE = ("import runpy, sys\nif '--passe-mac-exigee' in sys.argv:\n    sys.argv[0] = %r\n    runpy.run_path(sys.argv[0], run_name='__main__')\n")


class AvecSeul(AvecDepot):
    def outils_doubles(self, *a, **k):
        dossier = super().outils_doubles(*a, **k)
        reel = str(Path(OUTIL).parent / "select_suites.py")
        double = (dossier / "select_suites.py").read_text()
        (dossier / "select_suites.py").write_text(DELEGUE % reel + double)
        return dossier

    def sommet_avec(self, fichiers):
        """Un sommet qui porte la liste classée (juge et sensible) et les fichiers donnés."""
        return self.branche({"tools/finish_protected.txt": LISTE_JUGE, **fichiers})

    def setUp(self):
        super().setUp()
        self.preuves = self.donnees / "ci" / "preuves"
        self.mac = self.base_dossier / "mac-ok"
        self.marque_retour = self.donnees / "ci" / "passe-mac-inscription-requise"

    def sommet_documentaire(self):
        return self.branche({"openspec/changes/a/proposal.md": "deux\n"})

    def preuve_du_conteneur(self, sommet, champs=3):
        arbre = self.arbre_de(sommet)
        ligne = [arbre, "cle", PHASES] + (["ab" * 32] if champs == 4 else [])
        self.preuves.write_text("\t".join(ligne) + "\n", encoding="utf-8")
        return arbre

    def mot(self, sommet, arbre=None, base="defaut", plage=None, **kw):
        arbre = arbre or self.arbre_de(sommet)
        outils = self.outils_doubles(plage=plage or (SORTIE_PLAGE, 0))
        return preuve_arbre.preuve(arbre, str(self.depot), preuves=self.preuves, mac=self.mac, base=self.base if base == "defaut" else base, tip=sommet,
                                   outils=outils, marque=kw.get("marque", self.marque_retour), index=self.index, suspension=self.marque)

class ConteneurSeul(AvecSeul):
    def test_une_branche_sans_suite_du_mac_donne_conteneur_seul(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        self.assertEqual(self.mot(sommet), "conteneur-seul")

    def test_une_ligne_de_quatre_champs_et_une_de_trois_sont_lues(self):
        sommet = self.sommet_documentaire()
        for champs in (3, 4):
            with self.subTest(champs):
                self.preuve_du_conteneur(sommet, champs)
                self.assertEqual(self.mot(sommet), "conteneur-seul")

    def test_la_passe_mac_presente_donne_conteneur_et_non_conteneur_seul(self):
        sommet = self.sommet_documentaire()
        arbre = self.preuve_du_conteneur(sommet)
        self.mac.write_text(arbre + "\n", encoding="utf-8")
        self.assertEqual(self.mot(sommet), "conteneur")

    def test_un_chemin_de_la_liste_de_masquage_exige_la_passe_mac(self):
        sommet = self.sommet_avec({"db/x.sql": "x\n"})
        self.preuve_du_conteneur(sommet)
        self.assertNotEqual(self.mot(sommet), "conteneur-seul")

    def test_ni_juge_ni_sensible_donne_conteneur_seul(self):
        sommet = self.sommet_avec({"tools/x.py": "x\n", "tests/suites_mac.txt": "# liste\nhooks:shell # raison\nbacklog:python # autre\n"})
        self.preuve_du_conteneur(sommet)
        self.assertEqual(self.mot(sommet), "conteneur-seul")

    def test_une_plage_illisible_exige_la_passe_mac(self):
        sommet = self.sommet_avec({"tools/x.py": "x\n"})
        self.preuve_du_conteneur(sommet)
        self.assertNotEqual(self.mot(sommet, base="9" * 40), "conteneur-seul")

    def test_la_marque_de_retour_refuse_conteneur_seul_presente_ou_illisible(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        self.marque_retour.write_text("", encoding="utf-8")
        self.assertNotEqual(self.mot(sommet), "conteneur-seul")
        self.marque_retour.unlink()
        self.assertEqual(self.mot(sommet), "conteneur-seul")
        # illisible : le dossier parent sans droit de lecture, la marque ne se lit pas : le doute est la marque
        illisible = self.base_dossier / "ferme" / "marque"
        illisible.parent.mkdir()
        illisible.write_text("", encoding="utf-8")
        os.chmod(illisible.parent, 0)
        try:
            self.assertNotEqual(self.mot(sommet, marque=illisible), "conteneur-seul")
        finally:
            os.chmod(illisible.parent, 0o755)

    def test_sans_base_jamais_conteneur_seul(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        self.assertNotEqual(self.mot(sommet, base=None), "conteneur-seul")

    def test_sans_ligne_du_conteneur_jamais_conteneur_seul(self):
        sommet = self.sommet_documentaire()
        self.assertNotEqual(self.mot(sommet), "conteneur-seul")
        self.preuve_du_conteneur(sommet)
        self.preuves.write_text(self.preuves.read_text().replace(PHASES, "portable,base"), encoding="utf-8")
        self.assertNotEqual(self.mot(sommet), "conteneur-seul")

    def test_l_ordre_des_mots_conteneur_seul_avant_legere(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        self.ligne_index(self.arbre_de(sommet), "complet")
        self.assertEqual(self.mot(sommet), "conteneur-seul")
        self.preuves.unlink()
        self.assertEqual(self.mot(sommet), "legere")

    def test_le_mutant_sans_la_marque_est_vu(self):
        """La marque de retour (U-D6) est une condition : une fonction qui l'ignore rendrait conteneur-seul avec la marque posée."""
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        self.marque_retour.write_text("", encoding="utf-8")
        mutant = lambda *a, **k: False  # noqa: E731
        avant = preuve_arbre._marque_presente
        preuve_arbre._marque_presente = mutant
        try:
            vu = self.mot(sommet)
        finally:
            preuve_arbre._marque_presente = avant
        self.assertEqual(vu, "conteneur-seul", "le mutant rend le mot que la marque doit supprimer")
        self.assertNotEqual(self.mot(sommet), "conteneur-seul")


NON_EXIGEE = "select_suites : passe Mac : non exigée"
SELECTEUR_SORTIE = "import sys\nif '--passe-mac-exigee' in sys.argv:\n    sys.stdout.buffer.write(%r.encode('utf-8'))\n    sys.exit(%d)\n"


def mutant_code_ignore(repo, base, tip, outils=None):
    """Le mutant de revue (B1) : le code de sortie du sélecteur n'est pas lu."""
    code, sortie = preuve_arbre._lancer([sys.executable, "-I", preuve_arbre._outil("select_suites.py", outils), "--passe-mac-exigee", f"{base}...{tip}", "--root", repo])
    return sortie.strip() != preuve_arbre.PASSE_MAC_NON_EXIGEE


def mutant_exception_permise(repo, base, tip, outils=None):
    """Le mutant de revue (B1) : une exception du lancement rend « non exigée »."""
    try:
        code, sortie = preuve_arbre._lancer([sys.executable, "-I", preuve_arbre._outil("select_suites.py", outils), "--passe-mac-exigee", f"{base}...{tip}", "--root", repo])
        return not (code == 0 and sortie.strip() == preuve_arbre.PASSE_MAC_NON_EXIGEE)
    except Exception:
        return False


class SelecteurEnEchec(AvecSeul):
    """Revue d'Argus, B1 : chaque cas d'échec du sous-processus `select_suites.py --passe-mac-exigee` exige la passe Mac, jamais conteneur-seul ; un témoin positif dans le même montage."""

    def mot_avec_sortie(self, sommet, sortie, code):
        outils = self.outils_doubles()
        (outils / "select_suites.py").write_text(SELECTEUR_SORTIE % (sortie, code))
        return preuve_arbre.preuve(self.arbre_de(sommet), str(self.depot), preuves=self.preuves, mac=self.mac, base=self.base, tip=sommet, outils=outils,
                                   marque=self.marque_retour, index=self.index, suspension=self.marque)

    def prepare(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        return sommet

    CAS = {
        "code 1 et ligne non exigée": (NON_EXIGEE + "\n", 1),
        "code 2 et ligne non exigée": (NON_EXIGEE + "\n", 2),
        "code 127 et ligne non exigée": (NON_EXIGEE + "\n", 127),
        "code 0 et sortie vide": ("", 0),
        "code 0 et ligne exigée": ("select_suites : passe Mac : exigée\n", 0),
        "code 0 et ligne suivie d'une seconde": (NON_EXIGEE + "\nselect_suites : autre ligne\n", 0),
        "code 0 et ligne inattendue": ("bruit\n", 0),
        "code 0 et ligne tronquée": (NON_EXIGEE[:-3] + "\n", 0),
    }

    def test_le_temoin_positif_du_montage(self):
        sommet = self.prepare()
        self.assertEqual(self.mot_avec_sortie(sommet, NON_EXIGEE + "\n", 0), "conteneur-seul")
        self.assertEqual(self.mot_avec_sortie(sommet, NON_EXIGEE, 0), "conteneur-seul")

    def test_un_echec_ou_une_sortie_inattendue_du_selecteur_exige_la_passe_mac(self):
        sommet = self.prepare()
        for nom, (sortie, code) in self.CAS.items():
            with self.subTest(nom):
                self.assertNotEqual(self.mot_avec_sortie(sommet, sortie, code), "conteneur-seul")

    def test_un_selecteur_absent_exige_la_passe_mac(self):
        sommet = self.prepare()
        outils = self.outils_doubles()
        (outils / "select_suites.py").unlink()
        mot = preuve_arbre.preuve(self.arbre_de(sommet), str(self.depot), preuves=self.preuves, mac=self.mac, base=self.base, tip=sommet, outils=outils,
                                  marque=self.marque_retour, index=self.index, suspension=self.marque)
        self.assertNotEqual(mot, "conteneur-seul")

    def test_une_exception_du_lancement_exige_la_passe_mac(self):
        sommet = self.prepare()
        with mock.patch.object(preuve_arbre, "_lancer", side_effect=RuntimeError("panne")):
            self.assertNotEqual(self.mot_avec_sortie(sommet, NON_EXIGEE + "\n", 0), "conteneur-seul")

    def test_une_plage_mal_formee_exige_la_passe_mac(self):
        sommet = self.prepare()
        for base in ("-" + self.base, "a b", "a...b"):
            with self.subTest(base):
                self.assertNotEqual(self.mot_avec_sortie_base(sommet, base), "conteneur-seul")

    def mot_avec_sortie_base(self, sommet, base):
        outils = self.outils_doubles()
        (outils / "select_suites.py").write_text(SELECTEUR_SORTIE % (NON_EXIGEE + "\n", 0))
        return preuve_arbre.preuve(self.arbre_de(sommet), str(self.depot), preuves=self.preuves, mac=self.mac, base=base, tip=sommet, outils=outils,
                                   marque=self.marque_retour, index=self.index, suspension=self.marque)

    def test_le_mutant_qui_ignore_le_code_est_vu(self):
        sommet = self.prepare()
        with mock.patch.object(preuve_arbre, "_passe_mac_exigee", mutant_code_ignore):
            for nom in ("code 1 et ligne non exigée", "code 2 et ligne non exigée", "code 127 et ligne non exigée"):
                sortie, code = self.CAS[nom]
                with self.subTest(nom):
                    self.assertEqual(self.mot_avec_sortie(sommet, sortie, code), "conteneur-seul", "le mutant doit rendre le mot que le garde refuse")
        for nom in ("code 1 et ligne non exigée", "code 2 et ligne non exigée", "code 127 et ligne non exigée"):
            sortie, code = self.CAS[nom]
            self.assertNotEqual(self.mot_avec_sortie(sommet, sortie, code), "conteneur-seul")

    def test_le_mutant_qui_permet_l_exception_est_vu(self):
        sommet = self.prepare()
        with mock.patch.object(preuve_arbre, "_lancer", side_effect=RuntimeError("panne")):
            with mock.patch.object(preuve_arbre, "_passe_mac_exigee", mutant_exception_permise):
                self.assertEqual(self.mot_avec_sortie(sommet, NON_EXIGEE + "\n", 0), "conteneur-seul", "le mutant doit rendre le mot que le garde refuse")
            self.assertNotEqual(self.mot_avec_sortie(sommet, NON_EXIGEE + "\n", 0), "conteneur-seul")


class LigneDeCommande(AvecSeul):
    def test_la_forme_du_crochet_pre_push_n_imprime_jamais_conteneur_seul(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        r = self.cli(self.arbre_de(sommet), "--worktree", str(self.depot))
        self.assertNotEqual(r.stdout.strip(), "conteneur-seul", r.stderr)
        self.assertNotIn("conteneur-seul", r.stdout)

    def test_le_crochet_n_accepte_que_complete_et_conteneur(self):
        texte = (Path(OUTIL).parents[1] / "tools" / "hooks" / "pre-push").read_text(encoding="utf-8")
        # Aligné sur la décision du 12/12 20:36 (test-strategy-old-removal, R-20261213-07) : le crochet de pré-poussée ne lit plus aucune preuve ; il n'accepte donc jamais « conteneur-seul »
        self.assertNotIn("preuve_conteneur=", texte)
        self.assertNotIn("conteneur-seul", texte)

    def test_base_est_prise_par_la_ligne_de_commande(self):
        sommet = self.sommet_documentaire()
        self.preuve_du_conteneur(sommet)
        r = self.cli(self.arbre_de(sommet), "--worktree", str(self.depot), "--base", self.base)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        r = self.cli(self.arbre_de(sommet), "--worktree", str(self.depot), "--base")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
