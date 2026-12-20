"""Nettoyage de l'étape 3 (R-20261130-27) : docs/pmzilla/orchestration.md garde la description des enveloppes figées (section 13) et l'étiquette locale archive/<branche> (section 14) ;
les règles de processus qu'il portait (gestes donnés à la session, autonomie progressive, route par genre de fichier juge, « o » de l'auteur, section 4 et section 17) sont dans
docs/pmzilla/regles-processus.md et leurs tests sont retirés avec elles. Aucun geste n'est donné à un agent ; le préambule des agents reste tel quel.

orchestration.md est exclu de l'édition publique (manifeste) : les cas qui le lisent sautent quand il est absent ; dans le dépôt privé ils tournent.

    python3 -W ignore -m unittest discover -s tests/pilot -q
"""
import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs" / "pmzilla"
SANS_ORCHESTRATION = unittest.skipUnless((DOCS / "orchestration.md").is_file(), "docs/pmzilla/orchestration.md absent (exclu de l'édition publique)")
FORME = "/bin/bash --noprofile --norc -p <home directory>/.pmzilla-lab/outils-figes/"


def orchestration() -> str:
    return (DOCS / "orchestration.md").read_text(encoding="utf-8")


def section(numero: int) -> str:
    """Le texte de la section `## <numero>.` jusqu'à la suivante."""
    texte = orchestration()
    debut = re.search(rf"(?m)^## {numero}\. ", texte)
    suite = re.search(rf"(?m)^## {numero + 1}\. ", texte)
    assert debut, f"section {numero} absente"
    return texte[debut.start(): suite.start() if suite else len(texte)]


def puce(sec: str, debut: str) -> str:
    """La puce de premier niveau qui commence par `debut`, avec ses sous-puces (jusqu'à la puce de premier niveau suivante)."""
    lignes = sec.splitlines()
    trouvees = [i for i, l in enumerate(lignes) if l.startswith(debut)]
    assert len(trouvees) == 1, f"{debut!r} : {len(trouvees)} puce(s)"
    fin = next((j for j in range(trouvees[0] + 1, len(lignes)) if lignes[j].startswith("- **") or lignes[j].startswith("## ")), len(lignes))
    return "\n".join(lignes[trouvees[0]:fin])


@SANS_ORCHESTRATION
class EnveloppesEtRetrait(unittest.TestCase):
    def setUp(self):
        self.s13 = section(13)
        self.gestes = puce(self.s13, "- **Gestures through the envelopes")

    def test_cinq_enveloppes_exclues_dans_la_ligne_remplace(self):
        remplace = [l for l in self.s13.splitlines() if l.startswith("- **Replaces:** the direct commands of the local CI runner")]
        self.assertEqual(len(remplace), 1)
        for env in ("ci_local", "gh_issue", "flow_views", "worktree", "gestes"):
            with self.subTest(env=env):
                self.assertIn(f"`{env}`", remplace[0])
        self.assertIn(FORME.rstrip("/"), remplace[0])

    def test_la_garde_refuse_les_cinq_enveloppes(self):
        """Revue B3, alignée sur R-20261213-07 (l'enveloppe du court-circuit est retirée) : la puce « Replaces » finit par « these five », plus « these six » ni « these four »."""
        remplace = [l for l in self.s13.splitlines() if l.startswith("- **Replaces:** the direct commands of the local CI runner")]
        self.assertIn("every other form of these five", remplace[0])
        self.assertNotIn("these six", remplace[0])
        self.assertNotIn("these four", remplace[0])

    def test_les_dossiers_refuses_pour_patchs_et_le_code_9_de_colima(self):
        """Revue R6 : l'enveloppe refuse aussi le dossier des brouillons pour `patchs` ; colima-start rend aussi le 9 sans profil."""
        un_coup = next(l for l in self.gestes.splitlines() if "one-time gestures" in l)
        self.assertIn("drafts folder", un_coup)
        colima = next(l for l in self.gestes.splitlines() if "gestes.sh colima-start" in l and l.startswith("  - "))
        self.assertRegex(colima, r"(?i)no profile the code is 9")

    def test_les_formes_de_chaque_geste(self):
        for forme in (f"{FORME}ci_local.sh up", f"{FORME}worktree.sh remove <branch>", f"{FORME}gestes.sh colima-start", f"{FORME}gestes.sh cli <name>"):
            with self.subTest(forme=forme):
                self.assertIn(f"`{forme}`", self.gestes)
        for env in ("ci_local", "worktree", "gestes"):
            self.assertNotRegex(self.s13, rf"(?<!-p )(?<!/)\bbash ~/\.pmzilla-lab/outils-figes/{env}\.sh")
            self.assertNotIn(f"-p ~/.pmzilla-lab/outils-figes/{env}.sh", self.s13)

    def test_le_retrait_d_un_worktree_par_l_enveloppe(self):
        for mot in ("archive/<branch>", "without `--force`", "dirty worktree", "patch", "`patchs`", "git branch -D", "read again", "finish lock", "never pushed", "nothing is pushed"):
            with self.subTest(mot=mot):
                self.assertIn(mot, self.gestes)
        self.assertNotIn("A session does not remove a worktree under the sandbox", self.s13)   # l'ancienne phrase est remplacée

    def test_up_ses_refus_et_build(self):
        for mot in ("main", "`build`", "no argument", "--worktree", "finish lock", "key", "95", "96", "97", "never retried"):
            with self.subTest(mot=mot):
                self.assertIn(mot, self.gestes)

    def test_colima_cli_et_leurs_refus(self):
        for mot in ("colima stop", "colima delete", "`openspec`", "`ci/Dockerfile`", "working tree"):
            with self.subTest(mot=mot):
                self.assertIn(mot, self.gestes)

    def test_la_limite_de_la_revue_de_c1_est_declaree(self):
        """Limite R10 : une fonction `pwd` définie avant le source lève encore le 61 ; les barrières sont ailleurs."""
        self.assertRegex(self.gestes, r"(?s)function `pwd`.{0,300}61|61.{0,300}function `pwd`")
        self.assertRegex(self.gestes, r"(?is)guard rail, not a barrier")
        for mot in ("deny rules", "env -i", "sandbox"):
            with self.subTest(mot=mot):
                self.assertIn(mot, self.gestes)

    def test_les_gestes_ponctuels_de_l_auteur_apres_la_fusion(self):
        for mot in ("refresh the frozen copies", "`patchs`", "`dossiers.conf`", "reinstall the managed sandbox file"):
            with self.subTest(mot=mot):
                self.assertIn(mot, self.gestes)

    def test_aucune_ligne_deny_n_est_retiree_par_le_texte(self):
        self.assertRegex(self.gestes, r"(?i)no line of `\.claude/deny/` is removed")


@SANS_ORCHESTRATION
class MasquageMesureRelue(unittest.TestCase):
    def test_la_commande_d_une_branche_de_masquage_attend_la_mesure_relue(self):
        """R-20261106-19, aligné sur R-20261216-22 et la spec test-strategy-simple-push D3 (le relevé de l'arbre remplace la ligne de registre) : la puce masquage de la section 17 garde les trois éléments : relecture d'Argus au sommet exact, mesure obligatoire en conteneur, relevé conforme du sommet poussé sinon 95."""
        s = " ".join(puce(section(17), "- **Masking and sensitive tools").split())
        for morceau in (
            "after the review of Argus at its exact tip",
            "The masking measure stays mandatory for such a branch",
            "it is taken in the container (`tools/ci_local.sh mesure-masquage`)",
            "the record of the exact tree holds `masquage` with `etat` `conforme` and `sommet` equal to the tip pushed",
            "a missing, other or stale measure refuses the push (95)",
        ):
            with self.subTest(morceau=morceau):
                self.assertIn(morceau, s)


@SANS_ORCHESTRATION
class EtiquetteEtDbtest(unittest.TestCase):
    def test_l_etiquette_archive_n_est_pas_une_etiquette_de_release(self):
        s14 = section(14)
        puce_etiquette = puce(s14, "- **Local archive tag")
        for mot in ("`archive/<branch>`", "not a release tag", "never pushed", "`worktree.sh remove`"):
            with self.subTest(mot=mot):
                self.assertIn(mot, puce_etiquette)


# R-20261213-07 : la classe de contrôle de installation.md (puces « The author's train » et « Exclusion labels and doctor », retirées avec l'ancien train) est retirée avec elles.


class PreambuleDesAgents(unittest.TestCase):
    """Scénario « Agents unchanged » : le préambule dit toujours qu'aucun agent ne retire un worktree ni ne lance un script de fin."""

    def test_le_preambule_garde_l_interdit(self):
        texte = (DOCS / "agent-preamble.md").read_text(encoding="utf-8")
        self.assertIn("No agent runs a finishing script, and no agent may merge, push, remove a worktree", texte)


if __name__ == "__main__":
    unittest.main()
