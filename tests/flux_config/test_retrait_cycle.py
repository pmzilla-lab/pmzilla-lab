"""tools/flux_config.py : le cycle de huit semaines n'existe plus (change mothra-cycle-preparation-removal, tâches 6.1 et 6.2, design D7 ; R-20261205-02, R-20261205-06,
R-20261205-12).

    bash tests/run_all.sh flux_config

Constate l'ABSENCE de ce qui est retiré (le bloc `cycles`, le rôle d'étiquette `cycle` et `cycle_keys`, les clés `review_column` et `candidates_column` du Discovery
Workflow, `Cycle` et `cycles()`) : un fichier de réglages qui les porte encore est refusé (ErreurConfig, code 1) avec le chemin de clé et la ligne, jamais la valeur ;
et la PRÉSENCE de ce qui reste (le bloc `patches` lu et validé seul, les autres rôles d'étiquettes, `governance_statuses` et `epic_commitment_column`).
Rouge attendu avant les tâches 6.1 et 6.2. Données inventées ; aucun accès à Flux-Lab/ ni à Jira.
"""
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flux_config  # noqa: E402
from yaml_strict import ErreurConfig, charger  # noqa: E402

BASE_DW = """discovery_workflow:
  columns:
    Idee: [s-idee, s-cadrage]
    Revue: [s-revue]
    Engage: [s-engage]
    Valide: [s-ok]
  start_column: Idee
  review_passed_columns: [Valide]
  validated_on: 2026-09-01
"""
NOMS_RETIRES = ("Cycle", "cycles", "_valider_cycles", "_valider_cles_de_cycle", "CLE_CYCLE", "DUREE_CYCLE_JOURS", "CHAMPS_CYCLE")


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


class LeBlocCyclesEstRefuse(Base):
    def test_un_bloc_cycles_est_refuse_avec_la_cle_et_la_ligne_sans_aucune_valeur(self):
        texte = "jira_site: x\ncycles:\n  2026-C1: {fix_version: vSentinelleZZ, start: 2026-01-05, end: 2026-02-27}\n"
        self.refus(texte, "cycles", "L2", interdits=("vSentinelleZZ", "2026-01-05", "2026-02-27"))

    def test_un_bloc_cycles_vide_est_refuse_aussi(self):
        self.refus("jira_site: x\ncycles: {}\n", "cycles", "L2")

    def test_un_bloc_cycles_valide_autrefois_est_refuse_meme_avec_les_patches(self):
        texte = ("patches:\n  2026-Q1: [p-1]\ncycles:\n  2026-C1: {fix_version: vA-1, start: 2026-01-05, end: 2026-02-27}\n")
        self.refus(texte, "cycles", "L3", interdits=("vA-1",))


class LeRoleCycleEstRefuse(Base):
    BLOC = """declared_labels:
  pilot_domain: {prefix: "pd-", labels: ["pd-x"]}
  cycle: {prefix: "cy-", labels: ["cy-a"]}
"""

    def test_le_role_cycle_n_est_plus_un_role_connu(self):
        self.refus(self.BLOC, "declared_labels.cycle", "L3", interdits=("cy-a",))

    def test_cycle_keys_est_refuse_sur_un_role_qui_reste_comme_une_cle_inconnue(self):
        texte = 'declared_labels:\n  epic_review: {prefix: "er-", labels: ["er-a"], cycle_keys: {er-a: 2026-C1}}\n'
        self.refus(texte, "declared_labels.epic_review.cycle_keys", "L2", interdits=("2026-C1", "er-a"))

    def test_les_autres_roles_se_lisent_comme_avant(self):
        d = flux_config.declared_labels(lire(
            'declared_labels:\n  up_merge: {prefix: "um-", labels: ["um-legal", "um-hotfix"]}\n  epic_review: {prefix: "er-", labels: ["er-x"]}\n'
            '  pilot_domain: {prefix: "pd-", labels: ["pd-x"]}\n  ready: {prefix: "rd-", labels: ["rd-x"]}\n'
            '  confirmation: {prefix: "cf-", labels: ["cf-in", "cf-out"], meanings: {cf-in: taken_in, cf-out: not_taken_in}}\n'))
        self.assertEqual(set(d), {"up_merge", "epic_review", "pilot_domain", "ready", "confirmation"})
        self.assertEqual(d["confirmation"]["meanings"], {"cf-in": "taken_in", "cf-out": "not_taken_in"})


class LesPatchesSeuls(Base):
    def test_les_patches_se_lisent_et_se_valident_sans_aucun_cycle(self):
        i = lire("patches:\n  2026-Q1: [p-1, p-2]\n  2026-Q2: [p-3]\n")
        self.assertEqual(flux_config.patches(i), {"2026-Q1": ["p-1", "p-2"], "2026-Q2": ["p-3"]})
        self.assertEqual(flux_config.patches(lire("jira_site: x\n")), {})

    def test_une_version_dans_deux_cles_de_patches_reste_refusee(self):
        self.refus("patches:\n  2026-Q1: [pDistinct]\n  2026-Q2: [pDistinct]\n", "2026-Q1", "2026-Q2", "L3", interdits=("pDistinct",))

    def test_une_cle_de_patches_mal_formee_reste_refusee(self):
        self.refus("patches:\n  2026-Q5: [a]\n", "patches", "L2")

    def test_une_version_de_patch_qui_fut_celle_d_un_cycle_n_est_plus_un_conflit(self):
        # le bloc cycles n'existe plus : rien n'est lu pour y comparer une version de patch (la même version, dans un seul bloc patches)
        self.assertEqual(flux_config.patches(lire("patches:\n  2026-Q1: [vA-1]\n")), {"2026-Q1": ["vA-1"]})


class LeModuleSansLeCycle(unittest.TestCase):
    def test_aucun_nom_du_cycle_ne_reste_dans_le_module(self):
        for nom in NOMS_RETIRES:
            self.assertFalse(hasattr(flux_config, nom), nom)

    def test_les_roles_d_etiquettes_n_ont_plus_le_role_cycle(self):
        self.assertNotIn("cycle", flux_config.ROLES_ETIQUETTES)
        self.assertEqual(set(flux_config.ROLES_ETIQUETTES), {"up_merge", "epic_review", "pilot_domain", "ready", "confirmation"})
        self.assertNotIn("cycle", flux_config.SOUS_CLES_ROLE)
        self.assertEqual(flux_config.SOUS_CLES_ROLE, {"confirmation": ("meanings",)})

    def test_la_source_ne_nomme_plus_le_cycle_de_huit_semaines(self):
        source = (RACINE / "tools" / "flux_config.py").read_text(encoding="utf-8")
        for motif in ("cycle_keys", "_valider_cycles", "class Cycle", "base_version", "up_merge_provision"):
            self.assertFalse(motif in source, motif)


class LesClesDeColonneDuDiscoveryWorkflowSontRefusees(Base):
    def test_review_column_est_refusee_comme_une_cle_inconnue_sans_la_valeur(self):
        self.refus(BASE_DW + "  review_column: Revue\n", "discovery_workflow.review_column", "L10", interdits=("Revue",))

    def test_candidates_column_est_refusee_comme_une_cle_inconnue_sans_la_valeur(self):
        self.refus(BASE_DW + "  candidates_column: Idee\n", "discovery_workflow.candidates_column", "L10", interdits=("Idee",))

    def test_les_cles_qui_restent_se_lisent_comme_avant(self):
        d = flux_config.discovery_workflow(lire(BASE_DW + "  governance_statuses: [s-revue, s-ok]\n  epic_commitment_column: Engage\n"))
        self.assertEqual(d["governance_statuses"], ["s-revue", "s-ok"])
        self.assertEqual(d["epic_commitment_column"], "Engage")
        self.assertEqual(d["start_column"], "Idee")
        self.assertEqual(d["review_passed_columns"], ["Valide"])
        self.assertNotIn("review_column", d)
        self.assertNotIn("candidates_column", d)

    def test_un_bloc_sans_les_cles_facultatives_est_lu_comme_avant(self):
        d = flux_config.discovery_workflow(lire(BASE_DW))
        self.assertEqual(d["governance_statuses"], [])
        self.assertIsNone(d["epic_commitment_column"])
        self.assertTrue(d["validated"])


if __name__ == "__main__":
    unittest.main()
