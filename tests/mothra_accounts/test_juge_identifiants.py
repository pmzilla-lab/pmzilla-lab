"""
Moitié Python de l'accord des juges d'identifiants (tâche 10.4, décision L14, "Agreement of the three judges") : le juge de l'outil d'amorçage
rend le verdict attendu de chaque cas du fichier partagé mothra/contract/test-data/cas-identifiants.json, sur les deux dossiers de listes fictives
(avec l'extrait voisin, sans extrait), et la sortie du producteur des noms jugés, confrontée par `patterns` et `line_matches`, refuse exactement ce que
le juge refuse. La moitié du serveur (les routes de comptes) rejoue les mêmes cas dans la suite npm `mothra` (tâche 9.4).

    bash tests/run_all.sh mothra_accounts

Noms et identifiants inventés.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import judged_names_feed as producteur  # noqa: E402
import mothra_accounts as outil  # noqa: E402
import sensitive_names  # noqa: E402

CAS = json.loads((RACINE / "mothra" / "contract" / "test-data" / "cas-identifiants.json").read_text(encoding="utf-8"))["cases"]
LISTES = RACINE / "mothra" / "server" / "test" / "listes"
AVEC_EXTRAIT = LISTES / "identifiants-avec-extrait" / "noms-sensibles.txt"
SANS_EXTRAIT = LISTES / "identifiants-sans-extrait" / "noms-sensibles.txt"
RAISONS = {"none", "list_name", "extract_name", "generic_name", "shape", "pattern"}
RAISONS_DES_NOMS = {"none", "list_name", "extract_name", "generic_name"}   # celles que `patterns` et `line_matches` jugent seuls


def noms_du_producteur(liste: Path) -> list[str]:
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        code = producteur.main([str(liste)], env={})
    assert code == 0, code
    return sortie.getvalue().splitlines()


class FichierDesCas(unittest.TestCase):
    def test_chaque_cas_porte_ses_champs_et_une_raison_connue(self):
        for cas in CAS:
            with self.subTest(cas["name"]):
                self.assertEqual(set(cas), {"name", "identifier", "reason", "verdict", "verdict_without_extract"})
                self.assertIn(cas["reason"], RAISONS)
                self.assertIn(cas["verdict"], ("accepted", "refused"))
                self.assertIn(cas["verdict_without_extract"], ("accepted", "refused"))

    def test_les_noms_et_les_identifiants_sont_uniques(self):
        self.assertEqual(len({c["name"] for c in CAS}), len(CAS))
        self.assertEqual(len({c["identifier"] for c in CAS}), len(CAS))

    def test_les_cas_de_l14_sont_couverts(self):
        par_raison = {raison: [c for c in CAS if c["reason"] == raison] for raison in RAISONS}
        for raison, cas in par_raison.items():
            self.assertTrue(cas, f"aucun cas de raison {raison}")
        verdicts_none = {c["verdict"] for c in par_raison["none"]}
        self.assertEqual(verdicts_none, {"accepted"})                                  # un pseudonyme simple, et les noms collés
        self.assertTrue(all(c["verdict"] == "refused" for c in par_raison["list_name"]))   # un nom de la liste, mot entier
        self.assertTrue(all(c["verdict"] == "refused" for c in par_raison["extract_name"]))   # un nom distinctif de l'extrait
        self.assertTrue(all(c["verdict"] == "accepted" for c in par_raison["generic_name"]))  # un nom de l'extrait listé générique
        for raison in ("shape", "pattern"):                                            # courriel, clé de ticket, hors motif
            self.assertTrue(all(c["verdict"] == "refused" for c in par_raison[raison]))
        identifiants = [c["identifier"] for c in CAS]
        self.assertTrue(any("@" in i for i in identifiants))
        self.assertTrue(any(outil.FORME_CLE.search(i) and outil.MOTIF_IDENTIFIANT.fullmatch(i) for i in identifiants))
        collés = [c for c in CAS if "bluthfield" in c["identifier"] and c["verdict"] == "accepted"]
        self.assertTrue(collés, "aucun nom de la liste collé à une lettre ou un chiffre")
        self.assertTrue(any(len(i) == 65 for i in identifiants))

    def test_sans_extrait_seul_un_nom_de_l_extrait_change_de_verdict(self):
        for cas in CAS:
            with self.subTest(cas["name"]):
                if cas["reason"] == "extract_name":
                    self.assertEqual((cas["verdict"], cas["verdict_without_extract"]), ("refused", "accepted"))
                else:
                    self.assertEqual(cas["verdict"], cas["verdict_without_extract"])

    def test_les_deux_dossiers_ont_la_meme_liste_et_la_meme_liste_generique(self):
        avec, sans = AVEC_EXTRAIT.parent, SANS_EXTRAIT.parent
        self.assertEqual((avec / "noms-sensibles.txt").read_bytes(), (sans / "noms-sensibles.txt").read_bytes())
        self.assertEqual((avec / sensitive_names.NOM_GENERIQUES).read_bytes(), (sans / sensitive_names.NOM_GENERIQUES).read_bytes())
        self.assertTrue((avec / sensitive_names.NOM_EXTRAIT).is_file())
        self.assertFalse((sans / sensitive_names.NOM_EXTRAIT).exists())


class JugeDeL(unittest.TestCase):
    """Le juge de l'outil, `identifiant_refuse`, sur les noms de la source unique de chaque dossier."""

    def verifier(self, liste: Path, champ: str):
        noms = sensitive_names.load_judged_names(liste)
        for cas in CAS:
            with self.subTest(dossier=liste.parent.name, cas=cas["name"]):
                self.assertEqual(outil.identifiant_refuse(cas["identifier"], noms), cas[champ] == "refused")

    def test_avec_l_extrait_voisin(self):
        self.verifier(AVEC_EXTRAIT, "verdict")

    def test_sans_extrait_voisin(self):
        self.verifier(SANS_EXTRAIT, "verdict_without_extract")


class SortieDuProducteurJugeeParLesMotifs(unittest.TestCase):
    """`line_matches(patterns(<noms du producteur>), identifiant)` est vrai exactement quand le verdict du dossier est `refused`, pour les
    raisons que les motifs de noms jugent seuls (la forme et le motif de l'identifiant sont d'autres juges)."""

    def verifier(self, liste: Path, champ: str):
        motifs = sensitive_names.patterns(noms_du_producteur(liste))
        cas_des_noms = [c for c in CAS if c["reason"] in RAISONS_DES_NOMS]
        self.assertTrue(cas_des_noms)
        for cas in cas_des_noms:
            with self.subTest(dossier=liste.parent.name, cas=cas["name"]):
                self.assertEqual(sensitive_names.line_matches(motifs, cas["identifier"]), cas[champ] == "refused")

    def test_avec_l_extrait_voisin(self):
        self.verifier(AVEC_EXTRAIT, "verdict")

    def test_sans_extrait_voisin(self):
        self.verifier(SANS_EXTRAIT, "verdict_without_extract")

    def test_les_noms_du_producteur_sont_ceux_du_juge(self):
        for liste in (AVEC_EXTRAIT, SANS_EXTRAIT):
            with self.subTest(liste.parent.name):
                self.assertEqual(noms_du_producteur(liste), sensitive_names.load_judged_names(liste))


if __name__ == "__main__":
    unittest.main()
