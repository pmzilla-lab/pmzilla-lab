"""
Les trois états de l'extrait des équipes pour le producteur des noms jugés (tâche 16.1, décision L14, R-20261115-89 (1), Q-C) et la moitié Python de
l'accord des textes écrits (R-20261115-87, S1) :

  - extrait absent : code 0, les noms de la liste seuls ;
  - extrait présent mais vide (fichier vide, ou noms tous génériques) ou illisible (octets qui ne sont pas de l'UTF-8, ou fichier sans droit de
    lecture) : code 5, `noms jugés : extrait indisponible` sur la sortie d'erreur, rien sur la sortie standard, ni chemin ni nom ;
  - la sortie sur une liste fictive est celle de `load_judged_names`, ligne pour ligne ;
  - le dossier cas-texte/ : `line_matches(patterns(<noms du producteur>), texte)` rend le champ `matches` de chaque cas de cas-texte.json.

    bash tests/run_all.sh mothra_accounts

Listes et noms inventés (mothra/server/test/listes/) ; les dossiers sans droit de lecture ou aux octets illisibles sont créés par le test dans un
dossier temporaire et retirés après.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import judged_names_feed as producteur  # noqa: E402
import sensitive_names  # noqa: E402

LISTES = RACINE / "mothra" / "server" / "test" / "listes"
PHRASE_EXTRAIT = "noms jugés : extrait indisponible"
CAS_TEXTE = json.loads((RACINE / "mothra" / "contract" / "test-data" / "cas-texte.json").read_text(encoding="utf-8"))


def lancer(liste, env=None):
    sortie, erreur = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        try:
            code = producteur.main([str(liste)], env={} if env is None else env)
        except SystemExit as arret:
            code = arret.code
    return code, sortie.getvalue(), erreur.getvalue()


class TroisEtats(unittest.TestCase):
    def assertExtraitRefuse(self, liste):
        code, sortie, erreur = lancer(liste)
        self.assertEqual(code, 5)
        self.assertEqual(sortie, "")
        self.assertEqual(erreur.strip(), PHRASE_EXTRAIT)
        self.assertNotIn(str(liste.parent), erreur)
        self.assertNotIn("Bluthfield", erreur)

    def dossier_temporaire(self):
        dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dossier, True)
        racine = Path(dossier)
        (racine / "noms-sensibles.txt").write_text("Bluthfield\nXQ\n", encoding="utf-8")
        return racine

    def test_extrait_absent_les_noms_de_la_liste_seuls_code_0(self):
        liste = LISTES / "identifiants-sans-extrait" / "noms-sensibles.txt"
        self.assertFalse((liste.parent / sensitive_names.NOM_EXTRAIT).exists())
        code, sortie, erreur = lancer(liste)
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(sortie.splitlines(), sensitive_names.load_names(liste))

    def test_extrait_vide_refuse(self):
        liste = LISTES / "extrait-vide" / "noms-sensibles.txt"
        self.assertEqual((liste.parent / sensitive_names.NOM_EXTRAIT).stat().st_size, 0)
        self.assertExtraitRefuse(liste)

    def test_extrait_aux_noms_tous_generiques_refuse(self):
        liste = LISTES / "extrait-generique" / "noms-sensibles.txt"
        self.assertEqual(sensitive_names.extract_names(liste.parent / sensitive_names.NOM_EXTRAIT), [])
        self.assertExtraitRefuse(liste)

    def test_extrait_sans_les_deux_sections_refuse(self):
        racine = self.dossier_temporaire()
        (racine / sensitive_names.NOM_EXTRAIT).write_text("autre_section:\n  - name: Quillonbrook\n", encoding="utf-8")
        self.assertExtraitRefuse(racine / "noms-sensibles.txt")

    def test_extrait_illisible_octets_qui_ne_sont_pas_de_l_utf8_refuse(self):
        racine = self.dossier_temporaire()
        (racine / sensitive_names.NOM_EXTRAIT).write_bytes(b"referential_teams:\n  - name: \xff\xfe\x80\n")
        self.assertExtraitRefuse(racine / "noms-sensibles.txt")

    @unittest.skipIf(os.environ.get("CLAUDECODE") or (hasattr(os, "geteuid") and os.geteuid() == 0), "hors session et hors administrateur seulement")
    def test_extrait_sans_droit_de_lecture_refuse(self):
        racine = self.dossier_temporaire()
        extrait = racine / sensitive_names.NOM_EXTRAIT
        extrait.write_text("referential_teams:\n  - name: Quillonbrook\n", encoding="utf-8")
        extrait.chmod(0)
        self.addCleanup(extrait.chmod, 0o600)
        self.assertExtraitRefuse(racine / "noms-sensibles.txt")

    def test_extrait_lisible_la_sortie_est_celle_de_load_judged_names_ligne_pour_ligne(self):
        for dossier in ("identifiants-avec-extrait", "identifiants-sans-extrait", "cas-texte"):
            with self.subTest(dossier):
                liste = LISTES / dossier / "noms-sensibles.txt"
                code, sortie, _erreur = lancer(liste)
                self.assertEqual(code, 0)
                self.assertEqual(sortie.splitlines(), sensitive_names.load_judged_names(liste))

    def test_les_docstrings_des_deux_fonctions_nomment_le_producteur(self):
        self.assertIn("judged_names_feed", sensitive_names.load_judged_split.__doc__)
        self.assertIn("judged_names_feed", sensitive_names.check_extract_readable.__doc__)


class AccordDesTextes(unittest.TestCase):
    """Moitié Python de l'accord des textes écrits : le dossier cas-texte/ porte les noms de cas-texte.json et un extrait à un nom distinctif inventé."""

    LISTE = LISTES / "cas-texte" / "noms-sensibles.txt"

    def test_la_liste_du_dossier_est_exactement_le_champ_names_du_fichier_des_cas(self):
        self.assertEqual(sensitive_names.parse_names(self.LISTE.read_text(encoding="utf-8")), CAS_TEXTE["names"])

    def test_l_extrait_porte_un_nom_distinctif_qu_aucun_texte_des_cas_ne_tient(self):
        extrait = sensitive_names.extract_names(self.LISTE.parent / sensitive_names.NOM_EXTRAIT)
        self.assertEqual(len(extrait), 1)
        for cas in CAS_TEXTE["cases"]:
            self.assertNotIn(extrait[0].casefold(), cas["text"].casefold(), cas["name"])

    def test_line_matches_sur_les_noms_du_producteur_rend_le_champ_matches_de_chaque_cas(self):
        code, sortie, _erreur = lancer(self.LISTE)
        self.assertEqual(code, 0)
        motifs = sensitive_names.patterns(sortie.splitlines())
        for cas in CAS_TEXTE["cases"]:
            with self.subTest(cas["name"]):
                self.assertEqual(sensitive_names.line_matches(motifs, cas["text"]), cas["matches"])


if __name__ == "__main__":
    unittest.main()
