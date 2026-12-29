"""Garde de session : le skill d'évaluation retiré ne revient pas, et aucune option de permission ni crochet dans les agents, skills et commandes
(change guard-r2-postures-out, design D4 ; spec tooling-session-guard, exigences « The removed evaluation-runner skill is never reloaded » et « No permission option or hook in agents, skills and commands »).

Réécrit : l'ancien fichier (change session-guard-n1, tâche 9.4) exigeait le dossier de quarantaine .claude/quarantaine/bmad-eval-runner/ ; la décision de l'auteur du 21/12 07:49 (R-20261221-13)
supprime ce dossier et son seul skill. Deux contrôles statiques de l'arbre, chacun aussi vu sur un arbre jetable fautif (le contrôle sait nommer le fichier) :
 - ni dossier .claude/quarantaine/, ni SKILL.md de bmad-eval-runner sous .claude/skills/ ;
 - aucun fichier de .claude/agents/, .claude/skills/ ni .claude/commands/ ne porte l'option de Claude Code qui saute les permissions, ni un champ de frontmatter `hooks` ou `permissionMode`.
La règle H de la garde de session (commandes qui nomment le skill) est retirée (guard-radical-removal, D1) : nommer le skill n'est plus décidé par la garde ; la classe SkillRetire de tests/garde_session/test_cles_retirees.py porte les cas admis.

    bash tests/run_all.sh garde_session
"""
import re
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SKILL = "bmad-eval-runner"
DOSSIERS = ("agents", "skills", "commands")
# L'option est écrite en deux morceaux pour que ce fichier ne la porte pas lui-même en clair.
OPTION = "--dangerously" + "-skip-permissions"
CHAMPS_INTERDITS = ("hooks", "permissionMode")


def reste_de_quarantaine(racine: Path) -> list[str]:
    """Les chemins (relatifs) qui ramènent la quarantaine ou le skill retiré : le dossier .claude/quarantaine/, tout SKILL.md d'un dossier bmad-eval-runner sous .claude/skills/."""
    trouves = []
    quarantaine = racine / ".claude" / "quarantaine"
    if quarantaine.exists():
        trouves.append(str(quarantaine.relative_to(racine)))
    skills = racine / ".claude" / "skills"
    if skills.is_dir():
        trouves += [str(p.relative_to(racine)) for p in sorted(skills.rglob("SKILL.md")) if p.parent.name == SKILL]
    return trouves


def frontmatter(texte: str) -> str:
    """Le bloc entre les deux premières lignes `---` (vide quand il n'y en a pas)."""
    lignes = texte.splitlines()
    if not lignes or lignes[0].strip() != "---":
        return ""
    for i in range(1, len(lignes)):
        if lignes[i].strip() == "---":
            return "\n".join(lignes[1:i])
    return ""


def porteurs_de_permissions(racine: Path) -> list[str]:
    """Les fichiers de .claude/agents/, .claude/skills/ et .claude/commands/ qui portent l'option qui saute les permissions ou un champ de frontmatter `hooks` ou `permissionMode`, « chemin : raison »."""
    res = []
    for nom in DOSSIERS:
        dossier = racine / ".claude" / nom
        if not dossier.is_dir():
            continue
        for fichier in sorted(p for p in dossier.rglob("*") if p.is_file()):
            try:
                texte = fichier.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            relatif = str(fichier.relative_to(racine))
            if OPTION in texte:
                res.append(f"{relatif} : option")
            for champ in CHAMPS_INTERDITS:
                if re.search(rf"""^["']?{champ}["']?\s*:""", frontmatter(texte), re.MULTILINE):
                    res.append(f"{relatif} : champ {champ}")
    return res


class Arbre(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.racine = Path(tmp.name).resolve()

    def poser(self, relatif, texte="x\n"):
        chemin = self.racine / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")


class SkillRetire(unittest.TestCase):
    def test_le_dossier_de_quarantaine_n_existe_plus(self):
        self.assertFalse((RACINE / ".claude" / "quarantaine").exists(), "le dossier .claude/quarantaine/ est supprimé (R-20261221-13)")

    def test_aucun_skill_md_du_skill_retire_sous_les_skills(self):
        self.assertEqual(reste_de_quarantaine(RACINE), [])


class SkillRetireSurArbreJetable(Arbre):
    def test_un_arbre_sans_quarantaine_ni_skill_passe(self):
        self.poser(".claude/skills/bmad-help/SKILL.md")
        self.assertEqual(reste_de_quarantaine(self.racine), [])

    def test_le_dossier_de_quarantaine_present_est_nomme(self):
        self.poser(".claude/quarantaine/bmad-eval-runner/SKILL.md.quarantaine")
        self.assertEqual(reste_de_quarantaine(self.racine), [".claude/quarantaine"])

    def test_un_dossier_de_quarantaine_vide_est_nomme(self):
        (self.racine / ".claude" / "quarantaine").mkdir(parents=True)
        self.assertEqual(reste_de_quarantaine(self.racine), [".claude/quarantaine"])

    def test_le_skill_remis_sous_les_skills_est_nomme(self):
        # scénario « Skill reinstalled » : une réinstallation de BMAD
        self.poser(f".claude/skills/{SKILL}/SKILL.md")
        self.assertEqual(reste_de_quarantaine(self.racine), [f".claude/skills/{SKILL}/SKILL.md"])


class OptionsEtCrochets(unittest.TestCase):
    def test_l_arbre_de_main_n_en_porte_aucun(self):
        # scénario « Tree of main »
        self.assertEqual(porteurs_de_permissions(RACINE), [])

    def test_l_option_n_est_pas_ecrite_en_clair_dans_ce_fichier(self):
        self.assertNotIn(OPTION, Path(__file__).read_text(encoding="utf-8"))


class OptionsEtCrochetsSurArbreJetable(Arbre):
    def test_l_option_dans_une_commande_est_nommee(self):
        # scénario « Permission-skipping option in a command » (avant ce change, `commands/` n'était pas lu)
        self.poser(".claude/commands/next.md", f"---\ndescription: x\n---\nlancer claude {OPTION}\n")
        self.assertEqual(porteurs_de_permissions(self.racine), [".claude/commands/next.md : option"])

    def test_l_option_dans_un_skill_ou_une_fiche_d_agent_est_nommee(self):
        self.poser(".claude/skills/x/SKILL.md", f"corps {OPTION}\n")
        self.poser(".claude/agents/y.md", f"corps {OPTION}\n")
        self.assertEqual(porteurs_de_permissions(self.racine), [".claude/agents/y.md : option", ".claude/skills/x/SKILL.md : option"])

    def test_un_champ_hooks_dans_une_fiche_d_agent_est_nomme(self):
        # scénario « Hooks field in an agent sheet »
        self.poser(".claude/agents/iris.md", "---\nname: iris\nhooks:\n  PreToolUse: x\n---\ncorps\n")
        self.assertEqual(porteurs_de_permissions(self.racine), [".claude/agents/iris.md : champ hooks"])

    def test_un_champ_permission_mode_dans_un_skill_est_nomme(self):
        # scénario « Permission mode in a skill »
        self.poser(".claude/skills/rapport-du-matin/SKILL.md", "---\nname: x\npermissionMode: bypassPermissions\n---\ncorps\n")
        self.assertEqual(porteurs_de_permissions(self.racine), [".claude/skills/rapport-du-matin/SKILL.md : champ permissionMode"])

    def test_une_cle_entre_guillemets_est_nommee(self):
        # revue d'Argus, B1 : une clé YAML entre guillemets, doubles ou simples, est la même clé
        self.poser(".claude/agents/a.md", '---\nname: a\n"hooks":\n  PreToolUse: x\n---\ncorps\n')
        self.poser(".claude/skills/s/SKILL.md", "---\nname: s\n'permissionMode': bypassPermissions\n---\ncorps\n")
        self.assertEqual(porteurs_de_permissions(self.racine), [".claude/agents/a.md : champ hooks", ".claude/skills/s/SKILL.md : champ permissionMode"])

    def test_un_champ_hors_frontmatter_ou_un_autre_champ_ne_compte_pas(self):
        self.poser(".claude/agents/a.md", "---\nname: a\ntools: Read\n---\nhooks: dans le corps\n")
        self.poser(".claude/commands/b.md", "---\nallowed-tools: Bash(ls:*)\n---\ncorps\n")
        self.assertEqual(porteurs_de_permissions(self.racine), [])


if __name__ == "__main__":
    unittest.main()
