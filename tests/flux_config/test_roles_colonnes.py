"""tools/flux_config.py : les clés facultatives du bloc `discovery_workflow` (statuts de gouvernance, colonne
d'engagement des epics ; conception R6 du change des rôles de colonne du référentiel, tâche 3.3).

Chaque refus : ErreurConfig, chemin de clé et ligne dans le message, jamais la valeur (chaînes sentinelles). Un bloc sans les nouvelles
clés est lu comme avant ; le bloc garde sa seule date de validation. Données inventées ; aucun accès à Flux-Lab/ ni à Jira.

    bash tests/run_all.sh flux_config
"""
import datetime
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flux_config  # noqa: E402
from yaml_strict import ErreurConfig, charger  # noqa: E402

BASE = """discovery_workflow:
  columns:
    Idee: [s-idee, s-cadrage]
    Revue: [s-revue]
    Engage: [s-engage]
    Valide: [s-ok]
  start_column: Idee
  review_passed_columns: [Valide]
  validated_on: 2026-09-01
"""
# les clés ajoutées arrivent aux lignes 10 et suivantes
COMPLET = BASE + """  governance_statuses: [s-revue, s-ok]
  epic_commitment_column: Engage
"""


def lire(texte: str) -> dict:
    return flux_config.to_internal(charger(texte))


class Base(unittest.TestCase):
    def refus(self, texte: str, *attendus: str, interdits: tuple = ()) -> str:
        with self.assertRaises(ErreurConfig) as c:
            lire(texte)
        message = str(c.exception)
        for a in attendus:
            self.assertIn(a, message)
        for i in interdits:
            self.assertNotIn(i, message)
        return message


class Lecture(Base):

    def test_les_deux_cles_sont_lues(self):
        d = flux_config.discovery_workflow(lire(COMPLET))
        self.assertEqual(d["governance_statuses"], ["s-revue", "s-ok"])
        self.assertEqual(d["epic_commitment_column"], "Engage")

    def test_un_bloc_sans_les_nouvelles_cles_est_lu_comme_avant(self):
        d = flux_config.discovery_workflow(lire(BASE))
        self.assertEqual(d["governance_statuses"], [])
        self.assertIsNone(d["epic_commitment_column"])
        self.assertEqual(d["start_column"], "Idee")
        self.assertEqual(d["review_passed_columns"], ["Valide"])
        self.assertEqual(d["validated_on"], datetime.date(2026, 9, 1))
        self.assertTrue(d["validated"])

    def test_chaque_cle_est_facultative_seule(self):
        for ligne, cle, attendu in (("  epic_commitment_column: Engage\n", "epic_commitment_column", "Engage"),):
            with self.subTest(cle=cle):
                self.assertEqual(flux_config.discovery_workflow(lire(BASE + ligne))[cle], attendu)

    def test_liste_de_gouvernance_vide_acceptee(self):
        self.assertEqual(flux_config.discovery_workflow(lire(BASE + "  governance_statuses: []\n"))["governance_statuses"], [])

    def test_aucune_seconde_date(self):
        # R1 : le bloc garde sa seule date ; une seconde date de validation est une clé inconnue
        for cle in ("mapping_validated_on", "roles_validated_on", "governance_validated_on"):
            with self.subTest(cle=cle):
                self.refus(BASE + f"  {cle}: 2026-09-02\n", f"discovery_workflow.{cle}", "L10")

    def test_le_bloc_ne_lit_aucun_autre_bloc(self):
        # une clé inconnue reste refusée, le message sans la valeur
        self.refus(BASE + "  autre_colonne: ValeurSentinelleZZ\n", "discovery_workflow.autre_colonne", "L10",
                   interdits=("ValeurSentinelleZZ",))


class Refus(Base):
    def test_role_sur_une_colonne_absente(self):
        for cle in ("epic_commitment_column",):
            with self.subTest(cle=cle):
                self.refus(BASE + f"  {cle}: InconnueZZ\n", f"discovery_workflow.{cle}", "L10", interdits=("InconnueZZ",))

    def test_role_d_un_mauvais_type(self):
        for cle in ("epic_commitment_column",):
            for valeur in ("[Revue]", "12", "true"):
                with self.subTest(cle=cle, valeur=valeur):
                    self.refus(BASE + f"  {cle}: {valeur}\n", f"discovery_workflow.{cle}", "L10")

    def test_statut_de_gouvernance_hors_de_la_correspondance(self):
        self.refus(BASE + "  governance_statuses: [s-revue, s-inconnuZZ]\n", "discovery_workflow.governance_statuses", "L10",
                   interdits=("s-inconnuZZ",))

    def test_statut_de_gouvernance_donne_deux_fois(self):
        self.refus(BASE + "  governance_statuses: [s-revue, s-ok, s-revue]\n", "discovery_workflow.governance_statuses", "L10",
                   interdits=("s-revue, s-ok, s-revue",))

    def test_gouvernance_d_un_mauvais_type(self):
        for valeur in ("s-revue", "[12]", "[[s-revue]]", "{a: b}", "[true]"):
            with self.subTest(valeur=valeur):
                self.refus(BASE + f"  governance_statuses: {valeur}\n", "discovery_workflow.governance_statuses", "L10")

    def test_la_ligne_est_celle_de_la_cle_fautive(self):
        texte = BASE + "  epic_commitment_column: Engage\n  governance_statuses: [s-revue, s-inconnuZZ]\n"
        self.refus(texte, "discovery_workflow.governance_statuses", "L11", interdits=("s-inconnuZZ",))

    def test_un_statut_donne_comme_colonne_est_refuse(self):
        # un statut n'est pas une colonne : le rôle nomme une colonne de `columns`, pas un statut
        self.refus(BASE + "  epic_commitment_column: s-revue\n", "discovery_workflow.epic_commitment_column", "L10", interdits=("s-revue",))


if __name__ == "__main__":
    unittest.main()
