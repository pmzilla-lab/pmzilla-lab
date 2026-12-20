"""Commandes de posture (.claude/commands/) : le tableau des formules et la règle de restitution de Critic sont écrits dans CLAUDE.md
et nulle part ailleurs (#771, R-20261115-12 A9, R-20261118-16). Les sept commandes renvoient à « Response language and fixed formulas »
au lieu de recopier la liste bilingue ; celles qui appellent Critic renvoient à la règle de restitution au lieu de recopier
« Call it in the foreground… ». Ce qui est propre à une commande reste (titres de la section Critic gardée, ouverture obligatoire de
watch-digest, clés françaises du journal, second passage d'adapt-message). Aucun accès extérieur.

Remplace : rien (aucun test ne lisait ces paragraphes ; les commandes ne sont pas des fichiers évalués du jeu d'essai).
Retrait : permanent (une règle, un seul endroit : CLAUDE.md).

    python3 -m unittest discover -s tests/workflow_commands -v
"""
import re
import unittest
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[2]
COMMANDES = RACINE / ".claude" / "commands"
VOCABULAIRE = yaml.safe_load((RACINE / "tests" / "postures" / "vocabulaire.yaml").read_text(encoding="utf-8"))

COMMANDES_DE_POSTURE = ("adapt-message", "critic-mirror", "dependencies", "journal", "monthly-flow", "roundtable", "watch-digest")
COMMANDES_QUI_APPELLENT_CRITIC = ("adapt-message", "journal", "roundtable", "watch-digest")
COMMANDES_QUI_SAUVEGARDENT_CRITIC = ("adapt-message", "dependencies", "journal", "roundtable", "watch-digest")

RENVOI_FORMULES = "Response language and fixed formulas"
RENVOI_RESTITUTION = "restitution rule of `CLAUDE.md`"

# Ce que le tableau de CLAUDE.md porte seul. Une consigne d'usage au fil du texte peut nommer une ou deux formules (« I infer »,
# « Ma lecture de cette critique »), ce que le test laisse passer ; une liste recopiée en nomme quatre familles ou plus dans un même paragraphe.
FAMILLES_DE_FORMULES = (
    ("[Posture",),
    ("hors bibliothèque", "outside the library"),
    ("J'en déduis", "I infer"),
    ("Hypothèse", "Hypothesis"),
    ("Ma lecture de cette critique", "My reading of this critique"),
)
SEUIL_DE_LISTE_RECOPIEE = 4
# Copies de la règle de restitution de l'étape 4 du protocole de routage de CLAUDE.md (lues sans le gras).
COPIES_DE_RESTITUTION = ("Call it in the foreground, never in the background", "Never a message that announces")
# Reste d'une ligne gardée par l'inventaire de #771 (portée de Critic de watch-digest) : tolérée là seulement, la retirer au prochain passage.
COPIES_TOLEREES = {"watch-digest": ("Call it in the foreground, never in the background",)}
# « outside the library » écrit dans la règle absolue de roundtable (« what is known of the author outside the library ») n'est pas la formule
# de CLAUDE.md : c'est une consigne propre à la commande, gardée par l'inventaire de #771. Tolérée là seulement.
FAMILLES_TOLEREES_A_L_OUVERTURE = {"roundtable": ("hors bibliothèque",)}


def corps(nom: str) -> str:
    texte = (COMMANDES / f"{nom}.md").read_text(encoding="utf-8")
    morceaux = texte.split("---\n", 2)
    assert len(morceaux) == 3 and morceaux[0] == "", f"{nom}.md : en-tête YAML absent"
    return morceaux[2]


def sans_gras(texte: str) -> str:
    """Le texte sans marques de gras : un test ne doit pas dépendre de la mise en forme."""
    return texte.replace("**", "")


def paragraphes(nom: str) -> list[str]:
    """Tout le texte de la commande, paragraphe par paragraphe (blocs séparés par une ligne vide, puces et lignes d'une liste séparées)."""
    return [p for p in re.split(r"\n\s*\n|\n(?=\s*(?:[-*]|\d+\.)\s)", sans_gras(corps(nom))) if p.strip()]


def motifs_de_titres_critic() -> list[re.Pattern]:
    """Les débuts de section de Critic que reconnaît vocabulaire.yaml (lus, jamais recopiés)."""
    motifs = []
    for langue in ("fr", "en"):
        motifs += [re.compile(m) for m in VOCABULAIRE[langue]["critic_plain_start"]]
    return motifs


class LesCommandesRenvoientAClaudeMd(unittest.TestCase):
    def test_chaque_commande_renvoie_au_tableau_des_formules_de_claude_md(self):
        for nom in COMMANDES_DE_POSTURE:
            with self.subTest(commande=nom):
                self.assertIn(RENVOI_FORMULES, corps(nom), f"{nom}.md ne renvoie pas à « {RENVOI_FORMULES} »")

    def test_le_bloc_d_ouverture_de_chaque_commande_ne_nomme_aucune_famille_de_formules(self):
        """Le bloc d'ouverture (avant le premier titre « ## ») renvoie au tableau de CLAUDE.md : il ne nomme aucune formule, pas même une."""
        for nom in COMMANDES_DE_POSTURE:
            ouverture = re.split(r"^## ", sans_gras(corps(nom)), maxsplit=1, flags=re.MULTILINE)[0]
            presentes = [famille[0] for famille in FAMILLES_DE_FORMULES if any(f in ouverture for f in famille)
                         and famille[0] not in FAMILLES_TOLEREES_A_L_OUVERTURE.get(nom, ())]
            with self.subTest(commande=nom):
                self.assertEqual([], presentes, f"{nom}.md nomme des formules dans son bloc d'ouverture : {', '.join(presentes)}")

    def test_aucune_commande_ne_recopie_la_liste_des_formules(self):
        """Tout le texte de chaque commande est lu, pas seulement l'ouverture : aucun paragraphe ne liste quatre familles de formules ou plus,
        et aucune commande ne renvoie au fichier du vocabulaire pour les lister."""
        for nom in COMMANDES_DE_POSTURE:
            with self.subTest(commande=nom, point="vocabulaire"):
                self.assertNotIn("vocabulaire.yaml", sans_gras(corps(nom)))
            for paragraphe in paragraphes(nom):
                presentes = [famille[0] for famille in FAMILLES_DE_FORMULES if any(f in paragraphe for f in famille)]
                with self.subTest(commande=nom, debut=paragraphe[:60]):
                    self.assertLess(len(presentes), SEUIL_DE_LISTE_RECOPIEE,
                                    f"{nom}.md recopie la liste des formules ({', '.join(presentes)}) : « {paragraphe[:80]} »")

    def test_les_commandes_qui_appellent_critic_renvoient_a_la_regle_de_restitution(self):
        for nom in COMMANDES_QUI_APPELLENT_CRITIC:
            texte = sans_gras(corps(nom))
            with self.subTest(commande=nom, point="renvoi"):
                self.assertIn(RENVOI_RESTITUTION, texte, f"{nom}.md ne renvoie pas à la règle de restitution")
            for copie in COPIES_DE_RESTITUTION:
                if copie in COPIES_TOLEREES.get(nom, ()):
                    continue
                with self.subTest(commande=nom, point="copie", phrase=copie):
                    self.assertNotIn(copie, texte, f"{nom}.md recopie « {copie} »")

    def test_watch_digest_renvoie_aux_regles_de_veille_sans_les_recopier(self):
        """Les règles de citation, de relecture et de « Sources » sont dans la règle « Watch (veille) » de CLAUDE.md et de l'édition."""
        texte = sans_gras(corps("watch-digest"))
        for renvoi in ("Rereading before answering", "Final check", "Citing an article", "The Sources section"):
            with self.subTest(renvoi=renvoi):
                self.assertIn(renvoi, texte)
        for copie in ("A reference without a date is incomplete", 'has its line in "Sources", and conversely',
                      "never \"the author\" alone", "a bullet counts as a paragraph"):
            with self.subTest(copie=copie):
                self.assertNotIn(copie, texte, f"watch-digest.md recopie « {copie} »")


class CeQuiResteDansLesCommandes(unittest.TestCase):
    """Garde ce qui est propre à chaque commande (cadrage de #771, écarts 1 à 4). Vert dès le départ : le retrait ne doit pas y toucher."""

    def test_chaque_commande_qui_sauvegarde_critic_nomme_un_titre_reconnu_par_le_vocabulaire(self):
        motifs = motifs_de_titres_critic()
        for nom in COMMANDES_QUI_SAUVEGARDENT_CRITIC:
            texte = corps(nom)
            with self.subTest(commande=nom):
                self.assertTrue(any(m.search(texte) for m in motifs), f"{nom}.md ne nomme aucun titre de Critic du vocabulaire")

    def test_critic_mirror_garde_la_reconnaissance_des_titres_de_critic_dans_les_deux_langues(self):
        texte = corps("critic-mirror")
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                self.assertTrue(any(re.compile(m).search(texte) for m in VOCABULAIRE[langue]["critic_plain_start"]),
                                f"critic-mirror.md ne reconnaît plus les titres de Critic en « {langue} »")

    def test_watch_digest_garde_son_ouverture_obligatoire_et_ses_protections(self):
        texte = corps("watch-digest")
        for motif in ("Mandatory opening", 'collections ["own-articles"]', "Watch-Lab/own-articles/", "Do not read the files in `Watch-Lab/watch/`",
                      "No information internal to a company, no colleague's name", "A statement of absence is limited to what you have read"):
            with self.subTest(motif=motif):
                self.assertIn(motif, texte)

    def test_watch_digest_garde_le_point_propre_de_sa_relecture(self):
        texte = corps("watch-digest")
        self.assertIn("The mandatory opening is respected", texte)

    def test_journal_garde_ses_cles_francaises_et_sa_regle_des_roles(self):
        texte = corps("journal")
        for motif in ("`tente`", "`constat`", "`suites`", "`echeance`", "`statut`", "`ouverte`", "`en cours`", "roles and scopes (team, domain), never names of people"):
            with self.subTest(motif=motif):
                self.assertIn(motif, texte)

    def test_adapt_message_garde_son_second_passage_et_ses_titres(self):
        texte = corps("adapt-message")
        for motif in ("**Second pass.**", "Points non corrigés", "Pour la direction", "For leadership", "Both versions are given"):
            with self.subTest(motif=motif):
                self.assertIn(motif, texte)

    def test_les_protections_propres_aux_commandes_restent(self):
        attendu = {
            "dependencies": ("no ticket key", "never ticket keys"),
            "monthly-flow": ("Never rank teams",),
            "adapt-message": ("roles, never names",),
            "roundtable": ("Absolute rule",),
        }
        for nom, motifs in attendu.items():
            for motif in motifs:
                with self.subTest(commande=nom, motif=motif):
                    self.assertIn(motif.lower(), corps(nom).lower())
