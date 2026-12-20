"""
Surcharges du lab pour BMAD v7 (R-20261127-38) : _bmad/custom/bmad-code-review.toml, bmad-build.toml, bmad-facilitate.toml, bmad-ingest.toml.

    uv run python -m unittest discover -s tests/bmad_remplacements -v

Lecture seule de fichiers suivis ; aucun script de BMAD n'est lancé. Les surcharges fusionnent ainsi : un scalaire remplace, un tableau
s'ajoute. `render_skill.py` arrête le rendu d'un skill dont la surcharge pose une clé que son customize.toml ne déclare pas : chaque clé
posée ici est donc comparée à celle du customize.toml du skill, nom et type.
"""
import importlib.util
import json
import re
import subprocess
import tomllib
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SURCHARGES = RACINE / "_bmad" / "custom"
SKILLS = RACINE / ".claude" / "skills"
NOMS = ("bmad-code-review", "bmad-build", "bmad-facilitate", "bmad-ingest")


def lire(chemin: Path) -> dict:
    return tomllib.loads(chemin.read_text(encoding="utf-8"))


class TestSurchargesDuLab(unittest.TestCase):
    def surcharge(self, nom):
        chemin = SURCHARGES / f"{nom}.toml"
        self.assertTrue(chemin.is_file(), f"_bmad/custom/{nom}.toml absent")
        return lire(chemin)

    def test_les_quatre_fichiers_existent_et_sont_suivis(self):
        suivis = subprocess.run(["git", "ls-files", "_bmad/custom"], cwd=RACINE, capture_output=True, text=True).stdout.split()
        for nom in NOMS:
            with self.subTest(nom=nom):
                self.assertTrue((SURCHARGES / f"{nom}.toml").is_file())
                self.assertIn(f"_bmad/custom/{nom}.toml", suivis)
        self.assertEqual([c for c in suivis if c.endswith(".user.toml")], [])

    def test_chaque_cle_posee_est_declaree_par_le_skill_avec_le_meme_type(self):
        for nom in NOMS:
            with self.subTest(nom=nom):
                posees = self.surcharge(nom)
                declarees = lire(SKILLS / nom / "customize.toml")
                self.assertEqual(set(posees), {"workflow"}, "une surcharge de workflow ne pose que la table [workflow]")
                for cle, valeur in posees["workflow"].items():
                    self.assertIn(cle, declarees["workflow"], f"{nom} : clé non déclarée par le skill, le rendu s'arrêterait : {cle}")
                    self.assertIs(type(valeur), type(declarees["workflow"][cle]), f"{nom} : type de {cle}")

    def test_la_revue_de_code_ne_corrige_jamais_seule(self):
        """La v7 corrige dans la session par défaut (fixes = apply) ; la revue du lab est en lecture seule : elle rend ses constats."""
        workflow = self.surcharge("bmad-code-review")["workflow"]
        self.assertEqual(workflow["fixes"], "handoff")
        self.assertIs(workflow["interactive"], False)
        self.assertNotIn("review", workflow)           # les lentilles par défaut (thorough) restent celles de la v7

    def test_le_developpeur_ne_lance_aucune_revue_et_porte_les_faits_du_lab(self):
        """bmad-build : la revue reste l'étape 7 du processus du lab (review = none) ; les faits du lab viennent par référence à CLAUDE.md."""
        workflow = self.surcharge("bmad-build")["workflow"]
        self.assertEqual(workflow["review"], "none")
        faits = workflow["persistent_facts"]
        self.assertTrue(faits and all(isinstance(f, str) and f.strip() for f in faits))
        texte = "\n".join(faits)
        for attendu in ("CLAUDE.md", "roles", "masked", "git add", "gh"):
            self.assertIn(attendu, texte, f"fait du lab manquant : {attendu}")
        self.assertNotIn("file:", texte, "CLAUDE.md est cité, jamais chargé en entier dans le contexte du développeur")

    def test_le_developpeur_ne_commite_jamais_seul_les_deux_etapes_nommees(self):
        """B2 de la revue : step-oneshot.md (section « Commit ») et step-05-present.md (section « Commit and Complete ») de bmad-build
        commitent seuls ; au lab un commit passe par la session après une preuve verte. Un fait d'interdiction générale ne bat pas une
        étape : un fait nomme les deux étapes et leurs sections."""
        build = SKILLS / "bmad-build"
        self.assertIn("### Commit\n", (build / "step-oneshot.md").read_text(encoding="utf-8"))       # sentinelle : la section existe
        self.assertIn("### Commit and Complete", (build / "step-05-present.md").read_text(encoding="utf-8"))
        workflow = self.surcharge("bmad-build")["workflow"]
        faits = [f for f in workflow["persistent_facts"] if "step-oneshot.md" in f and "step-05-present.md" in f]
        self.assertEqual(len(faits), 1, "un fait nomme les deux étapes de commit")
        for attendu in ('"Commit"', '"Commit and Complete"', "Skip", "commit", "push", "branch", "never", "session"):
            self.assertIn(attendu, faits[0], attendu)
        self.assertIn("commit", workflow["on_complete"].lower(), "un rappel en fin de workflow")

    def test_aucun_nom_de_personne_ni_d_equipe_dans_les_faits(self):
        for nom in NOMS:
            texte = (SURCHARGES / f"{nom}.toml").read_text(encoding="utf-8") if (SURCHARGES / f"{nom}.toml").is_file() else ""
            self.assertNotRegex(texte, r"(?i)@[a-z]|\bjira-[A-Z]+-\d|[\w.+-]+@[\w-]+\.[a-z]{2,}", nom)

    def test_gabarits_du_projet_seulement_sans_gh_ni_dossier_personnel(self):
        """Depuis la v7.1.0 le skill n'a plus de défaut `~/.bmad/...-templates` ; la surcharge fixe la liste au seul dossier du projet,
        et la consigne rappelle l'interdit de gh de CLAUDE.md."""
        for nom in ("bmad-facilitate", "bmad-ingest"):
            with self.subTest(nom=nom):
                workflow = self.surcharge(nom)["workflow"]
                self.assertNotIn("template_libraries", workflow, "un ajout ne retire rien ; le texte seul restreint")
                texte = "\n".join(workflow["persistent_facts"])
                self.assertIn("~/.bmad", texte)
                self.assertRegex(texte, r"(?i)never")
                self.assertIn("gh", texte)
                self.assertIn("_bmad/custom/", texte)
                self.assertNotRegex(texte, r"https?://")

    def test_les_defauts_du_skill_que_la_surcharge_restreint_sont_bien_ceux_de_la_v7(self):
        """Sentinelle : si la v7 change ces défauts (montée), les surcharges sont à revoir."""
        revue = lire(SKILLS / "bmad-code-review" / "customize.toml")["workflow"]
        self.assertEqual((revue["fixes"], revue["interactive"], revue["review"]), ("apply", True, "thorough"))
        self.assertEqual(lire(SKILLS / "bmad-build" / "customize.toml")["workflow"]["review"], "quick")
        for nom, dossier in (("bmad-facilitate", "facilitate-templates"), ("bmad-ingest", "ingest-templates")):
            bibliotheques = lire(SKILLS / nom / "customize.toml")["workflow"]["template_libraries"]
            self.assertNotIn(f"~/.bmad/{dossier}", bibliotheques)
            self.assertEqual(bibliotheques, [f"{{project-root}}/_bmad/custom/{dossier}"])


class CleAbsente(dict):
    """Une clé non posée vaut une chaîne vide : le test échoue sur son assertion, pas sur une KeyError."""

    def __missing__(self, cle):
        return ""


def faits_en_un_texte(workflow):
    return "\n".join(workflow["persistent_facts"])


class TestSurchargesDeveloppeur(unittest.TestCase):
    """R-20261128-12 (fiche développeur, D1 à D5) : tout passe par les surcharges, rien sous .claude/."""

    def build(self):
        return CleAbsente(lire(SURCHARGES / "bmad-build.toml")["workflow"])

    def test_d1_la_session_commite_la_surcharge_le_dit(self):
        workflow = self.build()
        self.assertIn("the session commits", workflow["on_complete"])
        self.assertRegex(faits_en_un_texte(workflow), r"(?s)commit.*session")

    def test_d3_route_full_figee(self):
        self.assertEqual(self.build()["route"], "full")

    def test_d3_la_voie_de_la_v7_reste_auto_sentinelle(self):
        self.assertEqual(lire(SKILLS / "bmad-build" / "customize.toml")["workflow"]["route"], "auto")

    def test_d3_handoff_nomme_sonnet_et_garde_le_plan(self):
        handoff = self.build()["implementation_handoff"]
        self.assertIn("{plan_file}", handoff)
        self.assertRegex(handoff, r"(?i)model\W+sonnet")
        self.assertRegex(handoff, r"(?i)never.{0,40}(opus|haiku)")

    def test_d3_handoff_porte_le_bloc_d_interdits_et_le_preambule_en_tete(self):
        handoff = self.build()["implementation_handoff"]
        for attendu in ("Edit", "Write", "git rm", "heredoc", "sed", "python", "git add", "openspec/", ".claude/", "CLAUDE.md",
                        "freeze --check", "select_suites", "ci_local.sh run --travail", "2 processes",
                        "first refusal", "red", "mutant", "weaken", "never read", "gh"):
            self.assertIn(attendu, handoff, f"handoff : {attendu}")
        self.assertLess(handoff.index("Edit"), handoff.index("{plan_file}"), "le bloc d'interdits précède la lecture du plan")
        self.assertLess(handoff.index("first refusal"), handoff.index("{plan_file}"))

    def test_d4_faits_arret_au_premier_refus_et_formes_interdites(self):
        texte = faits_en_un_texte(self.build())
        for attendu in ("first refusal", "never work around", "git rm", "untracked", "heredoc", "sed -i", "tee", "python"):
            self.assertIn(attendu, texte, attendu)

    def test_d4_faits_freeze_ci_local_et_plafond(self):
        texte = faits_en_un_texte(self.build())
        for attendu in ("pilot.py freeze --check", "ci_local.sh run --travail", "select_suites", "2 processes"):
            self.assertIn(attendu, texte, attendu)

    def test_d4_faits_tests_rouges_et_assertions(self):
        texte = faits_en_un_texte(self.build())
        for attendu in ("red", "mutant", "weaken"):
            self.assertIn(attendu, texte, attendu)

    def test_d5_le_persona_n_a_plus_de_tdd_et_le_menu_sans_tests(self):
        chemin = SURCHARGES / "bmad-agent-dev.toml"
        self.assertTrue(chemin.is_file(), "_bmad/custom/bmad-agent-dev.toml absent")
        agent = lire(chemin)["agent"]
        declare = lire(SKILLS / "bmad-agent-dev" / "customize.toml")["agent"]
        for cle, valeur in agent.items():
            self.assertIn(cle, declare, f"clé non déclarée : {cle}")
            self.assertIs(type(valeur), type(declare[cle]), cle)
        self.assertNotRegex(agent["identity"], r"(?i)tdd|test-driven|beck")
        self.assertNotRegex(agent["role"], r"(?i)tdd|test-first")
        principes = "\n".join(agent["principles"])
        self.assertRegex(principes, r"(?i)red|given|frozen")
        tests = [m for m in agent["menu"] if m["code"] == "TESTS"]
        self.assertEqual(len(tests), 1, "le code TESTS est remplacé en place, la v7 ne permet pas de retirer un item")
        self.assertNotIn("skill", tests[0], "TESTS ne lance plus bmad-qa-generate-e2e-tests")
        self.assertIn("prompt", tests[0])
        self.assertRegex(tests[0]["prompt"], r"(?i)refus|do not|never")
        self.assertIn("R-20261128-12", tests[0]["prompt"])

    def test_d2_bmad_build_auto_est_bloque_des_l_activation(self):
        chemin = SURCHARGES / "bmad-build-auto.toml"
        self.assertTrue(chemin.is_file(), "_bmad/custom/bmad-build-auto.toml absent")
        workflow = lire(chemin)["workflow"]
        declare = lire(SKILLS / "bmad-build-auto" / "customize.toml")["workflow"]
        for cle, valeur in workflow.items():
            self.assertIn(cle, declare, cle)
            self.assertIs(type(valeur), type(declare[cle]), cle)
        premier = workflow["activation_steps_prepend"][0]
        self.assertIn("R-20261128-12", premier)
        self.assertRegex(premier, r"(?i)stop|halt")
        self.assertRegex(premier, r"(?i)do not|never")
        self.assertRegex(premier, r"(?i)before")

    def test_les_faits_du_developpeur_ne_citent_aucun_nom(self):
        for nom in ("bmad-build", "bmad-build-auto", "bmad-agent-dev"):
            chemin = SURCHARGES / f"{nom}.toml"
            texte = chemin.read_text(encoding="utf-8") if chemin.is_file() else ""
            self.assertNotRegex(texte, r"(?i)@[a-z]|\bjira-[A-Z]+-\d|[\w.+-]+@[\w-]+\.[a-z]{2,}", nom)

    def test_les_trois_nouveaux_fichiers_sont_suivis(self):
        suivis = subprocess.run(["git", "ls-files", "_bmad/custom"], cwd=RACINE, capture_output=True, text=True).stdout.split()
        for nom in ("bmad-build-auto", "bmad-agent-dev"):
            self.assertIn(f"_bmad/custom/{nom}.toml", suivis)

    def test_b1_git_rm_est_permis_partout_ou_git_add_l_est(self):
        """Les faits ne se contredisent pas : toute exception « git add » écrite dans un fait ou dans le handoff nomme aussi `git rm`."""
        workflow = self.build()
        for fait in workflow["persistent_facts"] + [workflow["implementation_handoff"]]:
            if re.search(r"other than `git add`|only `git add`|`git add` is allowed", fait):
                self.assertIn("`git rm`", fait, fait[:80])
        self.assertIn("other than `git add` and `git rm`", faits_en_un_texte(workflow))
        self.assertNotIn("`git add` is allowed", faits_en_un_texte(workflow))

    def test_reserve_route_nommee_et_sans_sous_agent(self):
        texte = faits_en_un_texte(self.build())
        for attendu in ("never name a route", "--set workflow.route", "stop and report instead of implementing directly"):
            self.assertIn(attendu, texte, attendu)

    def test_reserve_le_dossier_du_freeze_est_donne_au_sous_agent(self):
        workflow = self.build()
        for texte in (workflow["implementation_handoff"], faits_en_un_texte(workflow)):
            self.assertIn("`workspace` folder of the lab", texte)
            self.assertIn("sibling of the `worktrees` folder", texte)
            self.assertNotIn("the session names", texte)

    def test_reserve_le_diff_de_l_etape_3_s_ecrit_avec_write(self):
        self.assertRegex(faits_en_un_texte(self.build()), r"diff file with Write.{0,80}never by a redirection")

    def test_reserve_le_blocage_de_build_auto_n_ecrit_aucun_fichier(self):
        premier = lire(SURCHARGES / "bmad-build-auto.toml")["workflow"]["activation_steps_prepend"][0] if (SURCHARGES / "bmad-build-auto.toml").is_file() else ""
        for attendu in ("without the HALT protocol", "write no file", "mark no ticket"):
            self.assertIn(attendu, premier, attendu)
        self.assertNotIn("HALT now", premier)


class TestSurchargeRevueDeCode(unittest.TestCase):
    """R-20261128-13 (fiche revue de code, R1 et R2)."""

    def revue(self):
        return CleAbsente(lire(SURCHARGES / "bmad-code-review.toml")["workflow"])

    def test_r2_les_cles_sont_declarees_avec_le_meme_type(self):
        declare = lire(SKILLS / "bmad-code-review" / "customize.toml")["workflow"]
        for cle, valeur in self.revue().items():
            self.assertIn(cle, declare, cle)
            self.assertIs(type(valeur), type(declare[cle]), cle)

    def test_r2_persistent_facts_portent_les_regles_de_la_section_2(self):
        texte = faits_en_un_texte(self.revue())
        for attendu in ("never corrects alone", "decision_needed", "mutant", "weaken", "over-quality", "Read and Grep",
                        "first refusal", "counter-review", "R-20261127-14"):
            self.assertIn(attendu, texte, attendu)

    def test_r1_la_session_fournit_tout_et_l_agent_n_a_que_read_grep_write(self):
        texte = faits_en_un_texte(self.revue()) + "\n".join(self.revue()["activation_steps_append"])
        for attendu in ("session supplies", "diff", "commit history", "extract of main", "only Read, Grep and Write",
                        "one file", "no git", "no `gh`", "no Bash"):
            self.assertIn(attendu, texte, attendu)

    def test_r2_la_lecture_de_main_est_une_etape_d_activation(self):
        etapes = self.revue()["activation_steps_append"]
        self.assertEqual(len(etapes), 1)
        for attendu in ("extract of main", "tasks.md", "design", "registry", "Main state re-read", "R-20261127-14"):
            self.assertIn(attendu, etapes[0], attendu)

    def test_r2_handoff_format_commence_par_l_en_tete_d6(self):
        format_ = self.revue()["handoff_format"]
        self.assertIn("revue : forme=<forme> ; modele=<modele> ; sommet=<sommet> ; verdict=<verdict> ; bloquants=<n>", format_)
        self.assertIn("first line", format_)
        self.assertIn("delivery-refusal-logs", format_)
        self.assertIn("full SHA", format_, "le texte par défaut du step 5 est repris, l'en-tête s'y ajoute")
        self.assertIn("decision-needed", format_)

    def test_r2_handoff_delivery_un_seul_chemin(self):
        livraison = self.revue()["handoff_delivery"]
        for attendu in ("brouillons/<key>/revue-", "Write", "only", "no other file", "plan_file", "as an absolute path"):
            self.assertIn(attendu, livraison, attendu)


def fusion_du_skill(nom: str) -> dict:
    """customize.toml du skill fusionné avec la surcharge, par la fusion réelle de BMAD (config_utils.structural_merge)."""
    spec = importlib.util.spec_from_file_location("config_utils_lab", RACINE / "_bmad" / "scripts" / "config_utils.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.structural_merge(lire(SKILLS / nom / "customize.toml"), lire(SURCHARGES / f"{nom}.toml"))


IDS_APPROFONDIS = ["blind-hunter", "edge-case-hunter", "verification-gap", "intent-alignment"]


class TestSurchargeRevueDeCodeSequentielle(unittest.TestCase):
    """R-20261128-16 (amende R1), puis R-20261128-21 et -22 : consigne rendue par la session, agent seul sans outil de sous-agent,
    lentilles jouées l'une après l'autre dans l'ordre fixé.

    Ces assertions portent sur ce que la surcharge peut affirmer : son texte. La garde de session (R-20261124-41 : un agent déclaré
    hérite du crochet PreToolUse des appels Bash et des règles deny) ne refuse que des commandes Bash ; elle ne donne ni ne retire
    d'outil. La surcharge dit donc que la liste d'outils de l'agent porte les limites, et que la garde et les règles deny s'appliquent
    en second rideau.
    """

    def revue(self):
        return CleAbsente(lire(SURCHARGES / "bmad-code-review.toml")["workflow"])

    def faits(self):
        return faits_en_un_texte(self.revue()) + "\n" + "\n".join(self.revue()["activation_steps_append"])

    def fait_r1(self):
        faits = [f for f in self.revue()["persistent_facts"] if "R1" in f]
        self.assertEqual(len(faits), 1, "un seul fait porte R1")
        return faits[0]

    def test_la_session_fournit_la_consigne_rendue_a_la_place_de_l_etape_uv_run(self):
        fait = self.fait_r1()
        for attendu in ("rendered instruction", "render_skill.py", "in place of", "never runs the render", "R-20261128-16"):
            self.assertIn(attendu, fait, attendu)

    def test_la_session_fournit_aussi_diff_historique_et_extrait_de_main(self):
        fait = self.fait_r1()
        for attendu in ("unified diff", "commit history", "extract of main"):
            self.assertIn(attendu, fait, attendu)

    def test_l_agent_n_a_pas_d_outil_de_sous_agent_et_ne_lance_jamais_de_sous_agent(self):
        texte = self.faits()
        self.assertIn("no sub-agent tool", self.fait_r1())
        self.assertIn("Never spawn subagents", texte)
        for ancien in ("sub-agent tool, for", "parallel reviewers", "same limits as this agent", "each reviewer"):
            self.assertNotIn(ancien, texte + self.revue()["handoff_delivery"], ancien)

    def test_l_agent_seul_n_a_ni_git_gh_ni_bash(self):
        fait = self.fait_r1()
        self.assertRegex(fait, r"(?i)this agent has no git", "la phrase vise l'agent seul")
        for attendu in ("no git", "no `gh`", "no Bash", "no `uv run`"):
            self.assertIn(attendu, fait, attendu)
        self.assertNotRegex(fait, r"(?i)neither this agent nor its reviewers", "plus de relecteurs dans la phrase")

    def test_aucune_phrase_ne_donne_bash_ou_git_a_un_relecteur(self):
        texte = self.faits()
        self.assertNotRegex(texte, r"(?i)(?<!nor its )(?<!nor the )reviewers?\s+(may|can|are allowed to|are given|have)\s+(use\s+)?(the\s+)?(Bash|git|`gh`)\b")

    def test_le_fichier_de_triage_est_celui_de_l_etape_03_sous_le_chemin_unique_de_handoff_delivery(self):
        livraison = self.revue()["handoff_delivery"]
        for attendu in ("triage", "same folder", "step 03"):
            self.assertIn(attendu, livraison, attendu)
        for ancien in ("no temporary file", "each reviewer", "its lens id"):
            self.assertNotIn(ancien, livraison, ancien)
        for conserve in ("no plan_file", "no deferred-work.md", "as an absolute path"):
            self.assertIn(conserve, livraison, conserve)

    def test_les_cinq_lentilles_sont_surchargees_sans_aucun_sous_agent(self):
        fusion = fusion_du_skill("bmad-code-review")["workflow"]
        surcharge = self.revue()
        self.assertEqual([lentille["id"] for lentille in fusion["thorough_lenses"]], IDS_APPROFONDIS)
        self.assertEqual([lentille["id"] for lentille in fusion["quick_lenses"]], ["quick"])
        for lentille in fusion["thorough_lenses"] + fusion["quick_lenses"]:
            with self.subTest(lentille=lentille["id"]):
                self.assertTrue(lentille["instruction"].startswith("Run this lens yourself, in this context; do not spawn a subagent."))
                self.assertNotIn("Launch", lentille["instruction"])
                self.assertNotIn("subagent with this prompt", lentille["instruction"])
        posees = [lentille["id"] for lentille in surcharge["thorough_lenses"] + surcharge["quick_lenses"]]
        self.assertEqual(sorted(posees), sorted(IDS_APPROFONDIS + ["quick"]), "la surcharge pose elle-même les cinq lentilles")

    def test_un_mutant_ou_une_lentille_n_est_pas_remplacee_est_detecte(self):
        base = lire(SKILLS / "bmad-code-review" / "customize.toml")["workflow"]
        surcharge = lire(SURCHARGES / "bmad-code-review.toml")["workflow"]
        spec = importlib.util.spec_from_file_location("config_utils_lab", RACINE / "_bmad" / "scripts" / "config_utils.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        mutant = {"thorough_lenses": [l for l in surcharge["thorough_lenses"] if l["id"] != "edge-case-hunter"],
                  "quick_lenses": surcharge["quick_lenses"]}
        fusion = module.structural_merge({"thorough_lenses": base["thorough_lenses"], "quick_lenses": base["quick_lenses"]}, mutant)
        lancent = [l["id"] for l in fusion["thorough_lenses"] if "Launch" in l["instruction"]]
        self.assertEqual(lancent, ["edge-case-hunter"], "la lentille non remplacée garde la recette v7 qui lance un sous-agent")

    def test_l_ordre_des_lentilles_est_ecrit_et_la_lecture_de_main_vient_apres_le_blind_hunter(self):
        texte = self.faits()
        self.assertIn("blind-hunter, verification-gap, intent-alignment, edge-case-hunter", texte)
        self.assertIn("completing one before starting the next", texte)
        etape = self.revue()["activation_steps_append"][0]
        self.assertIn("Grep in count mode", etape, "présence des fichiers fournis contrôlée sans lecture")
        self.assertLess(etape.index("play the Blind Hunter"), etape.index("read the extract of main"))
        self.assertNotIn("before step 01", etape, "main n'est plus lu avant l'étape 01")

    def test_le_blind_hunter_est_marque_sequentiel_dans_chaque_fichier_de_revue(self):
        fait = [f for f in self.revue()["persistent_facts"] if "R5" in f]
        self.assertEqual(len(fait), 1, "un seul fait porte R5")
        for attendu in ("Blind Hunter: sequential, first, before main and claims", "Every review file", "rejection rate"):
            self.assertIn(attendu, fait[0], attendu)

    def test_un_fichier_fourni_manquant_arrete_l_agent_sans_rien_produire(self):
        etapes = "\n".join(self.revue()["activation_steps_append"])
        texte = self.fait_r1() + etapes
        for attendu in ("If any of the supplied files is missing", "stop", "produce nothing", "write no file"):
            self.assertIn(attendu, texte, attendu)

    def test_l_heritage_par_la_garde_de_session_est_dit_comme_second_rideau(self):
        fait = self.fait_r1()
        for attendu in ("R-20261124-41", "session guard", "deny rules", "second barrier", "tool list"):
            self.assertIn(attendu, fait, attendu)

    def test_la_garde_dont_herite_le_sous_agent_est_bien_posee_sur_les_appels_bash(self):
        """Ce que la surcharge invoque existe : le crochet PreToolUse de matcher Bash qui lance tools/garde_session.py (R-20261124-41)."""
        reglages = (RACINE / ".claude" / "settings.json").read_text(encoding="utf-8")
        pre = json.loads(reglages)["hooks"]["PreToolUse"]
        commandes = [h["command"] for bloc in pre if bloc.get("matcher") == "Bash" for h in bloc["hooks"]]
        self.assertTrue(any("garde_session.py" in c for c in commandes), commandes)
        self.assertTrue((RACINE / "tools" / "garde_session.py").is_file())


if __name__ == "__main__":
    unittest.main()
