"""Jeu de démo complet de Mothra : l'organisation inventée et ses douze équipes (besoin 370, change mothra-public-demo-complete-dataset, DD1 et DD2).

L'organisation tient dans demo_organisation.json (un produit, quatre value streams de trois équipes, des noms seulement) : le chargeur Python et la graine
TypeScript le lisent, donc la correspondance équipe, value stream a une seule source. Ce module lit ce seul fichier, par son chemin fixe dans l'arbre.
Le flux (DD4, DD5) : quatre trimestres civils alignés sur l'instant du chargement, comme la tranche 1. Les éléments terminés des trois trimestres clos tombent
à cinq jours au moins de chaque bord, en grappes de cinq par semaine (aucune ligne hebdomadaire masquée sauf aux deux cellules témoins) et ne dépendent pas du jour
du chargement dans un trimestre ; les éléments ouverts du trimestre courant se placent par rapport à l'instant. Chaque équipe a au moins vingt éléments terminés
par trimestre clos, sauf trois témoins (le troisième : aucun élément fini au trimestre clos du milieu, témoin sans donnée) : une équipe d'un trimestre à quatre éléments (cellule masquée) et une équipe de huit éléments sur la lecture, dont un trimestre de cinq (la année groupée, masquée par la règle complémentaire des trimestres masqués)
(échantillon insuffisant). Les engagements entrent dans le statut prêt du référentiel synthétique, jamais recopié. Les seuils de lecture ne sont écrits nulle part ici.
Tous les noms sont des mots inventés précédés de la marque de fiction « Démo » ; un nom sans la marque est refusé avant toute écriture. Aucune donnée réelle.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER))      # lancé comme un script, avec -I : le dossier du script n'est pas dans le chemin
import referentiel_synthetique as referentiel  # noqa: E402
import tranche1  # noqa: E402  (debut_trimestre : les bornes civiles des trimestres, définies une seule fois)
FICHIER_ORGANISATION = DOSSIER / "demo_organisation.json"
MARQUE = "Démo "


class RefusDemo(Exception):
    """Un nom de l'organisation n'a pas la marque de fiction : le chargement n'a pas lieu, le message nomme le nom."""


def charger_organisation() -> dict:
    """L'organisation de démo, lue dans son fichier fixe de l'arbre."""
    return json.loads(FICHIER_ORGANISATION.read_text(encoding="utf-8"))


def equipes_de(organisation: dict) -> list[str]:
    """Les noms des équipes, dans l'ordre du fichier (value stream après value stream)."""
    return [equipe for vs in organisation["value_streams"] for equipe in vs["equipes"]]


def noms_de(organisation: dict) -> list[str]:
    return [organisation["produit"], *[vs["nom"] for vs in organisation["value_streams"]], *equipes_de(organisation)]


def controler_marques(organisation: dict) -> None:
    """Refuse le premier nom (produit, value stream ou équipe) qui ne commence pas par la marque de fiction."""
    for nom in noms_de(organisation):
        if not (isinstance(nom, str) and nom.startswith(MARQUE) and len(nom) > len(MARQUE)):
            raise RefusDemo(f"jeu de démo : nom sans marque de fiction : {nom}")


EQUIPES = frozenset(equipes_de(charger_organisation()))

STATUT_PRET = referentiel.STATUT_PRET
PREFIXE_CLE = "SYN-"
CLE_DEPART = 20000                  # au-dessus de celles du jeu témoin (1 à 100, 1001 et suivantes)
PROJET = "SENTINELLE-PROJET"        # colonnes qu'aucune vue n'expose, comme le jeu témoin
RESOLUTION = "SENTINELLE-RESOLUTION"

# Un profil par équipe, dans l'ordre du fichier d'organisation : (jours d'attente avant l'engagement, temps de cycle par trimestre clos du plus ancien au plus récent,
# tailles des grappes hebdomadaires par trimestre clos du plus ancien au plus récent). Le rapport entre le délai et le cycle donne le verdict de la première hypothèse
# (4 : confirmé, 1,2 : réfuté, 2 : non tranché) ; les cycles et les effectifs qui varient d'un trimestre à l'autre donnent ceux de la seconde.
GRAPPE = 5
PROFILS = (
    (15, (5, 5, 5), ((GRAPPE,) * 4,) * 3),                                   # confirmé
    (1, (5, 5, 5), ((GRAPPE,) * 5,) * 3),                                    # réfuté
    (5, (6, 6, 6), ((GRAPPE,) * 4, (GRAPPE,) * 5, (GRAPPE,) * 6)),           # non tranché
    (15, (10, 10, 10), ((GRAPPE,) * 4,) * 3),                                # cycle long, stable
    (15, (5, 5, 5), ((GRAPPE,) * 4, (2, 2), (GRAPPE,) * 4)),                 # témoin masqué : un trimestre à 4 éléments
    (3, (6, 6, 6), ((2,), (1,), (GRAPPE,))),                                 # témoin d'échantillon insuffisant : un trimestre à 5 éléments (insuffisant), deux masqués, 8 sur la lecture
    (2, (5, 15, 10), ((GRAPPE,) * 5,) * 3),                                  # cycle instable : deux trimestres hors de la bande
    (2, (10, 11, 12), ((GRAPPE,) * 5,) * 3),                                 # cycle en hausse
    (2, (10, 10, 10), ((GRAPPE,) * 6, (GRAPPE,) * 6, (GRAPPE,) * 4)),        # débit en baisse au dernier trimestre
    (15, (8, 8, 8), ((GRAPPE,) * 4,) * 3),
    (3, (7, 7, 7), ((GRAPPE,) * 5,) * 3),
    (15, (5, 5, 5), ((GRAPPE,) * 4,) * 3),
    (15, (5, 5, 5), ((GRAPPE,) * 4, (), (GRAPPE,) * 4)),                     # témoin sans donnée : aucun élément fini au trimestre clos du milieu
)
JOUR_PREMIERE_GRAPPE = 6


def jours_des_grappes(tailles, decalage_semaines: int) -> list[int]:
    """Jour (depuis le début du trimestre) de fin de chaque élément : une grappe tous les 7 jours à partir du 7e jour (plus un nombre entier de semaines),
    donc chaque semaine des vues contient une seule grappe, à cinq jours au moins du bord d'un trimestre de 90 jours."""
    return [JOUR_PREMIERE_GRAPPE + 7 * (decalage_semaines + semaine) for semaine, taille in enumerate(tailles) for _ in range(taille)]


class _Constructeur:
    def __init__(self, maintenant: datetime):
        self.maintenant = maintenant
        self.tickets: list[dict] = []
        self.rang = CLE_DEPART

    def _ajouter(self, equipe, type_, statut, categorie, cree, resolu, transitions, parent) -> str:
        self.rang += 1
        cle = f"{PREFIXE_CLE}{self.rang}"
        derniere = max([cree] + [d for d, _, _ in transitions])
        self.tickets.append({
            "cle": cle, "projet": PROJET, "type": type_, "statut": statut, "categorie": categorie,
            "cree": cree, "resolu": resolu, "resolution": RESOLUTION if resolu else None,
            "debut": resolu or derniere, "points": 1 + self.rang % 5, "maj": derniere,
            "equipe": equipe, "equipes": [equipe], "parent": parent, "liens": [], "transitions": transitions,
        })
        return cle

    def fait(self, equipe, trimestre, cycle, attente, jour, parent=None) -> str:
        """Une story terminée au trimestre civil clos donné (0 : le dernier), ce jour du trimestre exactement."""
        resolu = tranche1.debut_trimestre(self.maintenant, trimestre + 1) + timedelta(days=jour, hours=(self.rang + 1) % 24)
        engage = resolu - timedelta(days=cycle)           # l'engagement : l'entrée dans le statut prêt du référentiel
        cree = engage - timedelta(days=attente)
        reprise = engage + (resolu - engage) / 2
        transitions = [(engage, "To Do", STATUT_PRET), (reprise, STATUT_PRET, "In Progress"), (resolu, "In Progress", "Done")]
        return self._ajouter(equipe, "Story", "Done", "Done", cree, resolu, transitions, parent)

    def pret(self, equipe, jours_depuis_creation, parent=None) -> str:
        cree = self.maintenant - timedelta(days=jours_depuis_creation)
        # Le statut courant reste « To Do » : le nom du statut prêt du référentiel porte le préfixe SYN- et la vue de statut expose la colonne du statut ;
        # l'entrée dans le statut prêt (l'engagement) est dans les transitions, qu'aucune vue de statut n'expose.
        return self._ajouter(equipe, "Story", "To Do", "To Do", cree, None, [(cree + timedelta(days=1), "To Do", STATUT_PRET)], parent)

    def en_cours(self, equipe, jours_depuis_creation, jours_depuis_engagement, parent=None) -> str:
        cree = self.maintenant - timedelta(days=jours_depuis_creation)
        engage = self.maintenant - timedelta(days=jours_depuis_engagement)
        return self._ajouter(equipe, "Story", "In Progress", "In Progress", cree, None, [(engage, "To Do", "In Progress")], parent)

    def epic_ouverte(self, equipe, categorie, jours_depuis_creation) -> str:
        """Une epic à faire ou en cours : créée par rapport à l'instant."""
        cree = self.maintenant - timedelta(days=jours_depuis_creation)
        transitions = [] if categorie == "To Do" else [(cree + timedelta(days=1), "To Do", categorie)]
        return self._ajouter(equipe, "Epic", categorie, categorie, cree, None, transitions, None)

    def epic_finie(self, equipe) -> str:
        """Une epic terminée au trimestre clos d'avant le dernier, au 80e jour (à dix jours de la fin, à cinq au moins du bord) : sa date ne dépend que du trimestre."""
        resolu = tranche1.debut_trimestre(self.maintenant, 2) + timedelta(days=80)
        cree = resolu - timedelta(days=120)
        return self._ajouter(equipe, "Epic", "Done", "Done", cree, resolu,
                             [(cree + timedelta(days=1), "To Do", "In Progress"), (resolu, "In Progress", "Done")], None)


def construire(maintenant: datetime) -> list[dict]:
    """Les tickets du jeu de démo, dans un ordre fixe ; les éléments terminés ne dépendent que du trimestre de `maintenant`, les ouverts de l'instant."""
    equipes = equipes_de(charger_organisation())
    assert len(equipes) == len(PROFILS), "un profil par équipe"
    c = _Constructeur(maintenant)
    for rang, equipe in enumerate(equipes):
        attente, cycles, grappes = PROFILS[rang]
        # DD6 : une epic par catégorie et par équipe, chacune parent de stories de la même équipe (la colonne du parent, qu'aucune vue n'expose)
        epic_a_faire = c.epic_ouverte(equipe, "To Do", 45)
        epic_en_cours = c.epic_ouverte(equipe, "In Progress", 90)
        epic_finie = c.epic_finie(equipe)
        for index, (cycle, tailles) in enumerate(zip(cycles, grappes)):
            for i, jour in enumerate(jours_des_grappes(tailles, rang % 3)):
                c.fait(equipe, 2 - index, cycle, attente, jour, parent=epic_finie if index == 1 and i < 2 else None)
        c.pret(equipe, 10, parent=epic_a_faire)
        c.pret(equipe, 25)
        c.en_cours(equipe, 20, 12, parent=epic_en_cours)
        c.en_cours(equipe, 8, 3)
    return c.tickets
