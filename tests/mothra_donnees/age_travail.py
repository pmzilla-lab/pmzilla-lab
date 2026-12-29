"""Extension du jeu synthétique pour la conviction C « on démarre plus qu'on ne finit » (tâche 5.2 de mothra-conviction-wip-age ; conception D3, D5, tranche 0).

Les tranches 0 et 1 et les panneaux (jeu_synthetique.py, tranche1.py, panneaux_r150.py) restent tels quels : leurs témoins ne changent pas. Ce module ajoute des tickets, sur une
équipe et des clés qui n'appartiennent qu'à lui, de quoi alimenter la vue hebdomadaire de l'entrée et de la sortie du travail en cours (v_wip_flow_weekly), sur le référentiel
synthétique (referentiel_synthetique.py : jamais une seconde correspondance, ni statut ni résolution ni type écrits ici que ceux qu'il déclare) :
  - des tickets créés puis fermés avec la résolution « non faite » sans avoir jamais atteint le point d'engagement : ni démarrés ni abandonnés ;
  - des tickets démarrés une semaine et finis trois semaines après ;
  - des tickets abandonnés après leur démarrage, par semaine : 1, 2, 3 et 4 (cellules à masquer) puis exactement 5 (cellule rendue), puis des semaines de 6 et 7 ;
  - des défauts démarrés (une semaine à 6 : ligne des défauts rendue ; une semaine à 2 : masquée), jamais ajoutés aux démarrés des histoires ;
  - une semaine témoin sans aucun mouvement.

Les semaines sont des semaines ISO complètes qui précèdent celle de l'instant du chargement (w = 1 : la dernière complète) ; chaque mouvement tombe le mardi ou le jeudi à midi UTC, à plus
d'un jour de chaque bord : l'instant exact du chargement dans la semaine en cours ne déplace aucun compte. Les attendus (ATTENDUS) se recomptent depuis les tickets dans les tests,
par la définition de D3 écrite à part.

Équipe : désignation générique « équipe AT », distincte des tranches 0 et 1 et des panneaux. Clés : SYN-4001 et suivantes, inventées. Aucune donnée réelle.
Le chargeur de la tranche 0 écrit ce jeu avec ceux des tranches 1 et des panneaux (`supplement`, `main`) ; tools/dbtest.sh charge jeu_synthetique.py seul, rien ici ne l'y branche.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # lancé comme un script, avec -I : le dossier du script n'est pas dans le chemin
import jeu_synthetique as base  # noqa: E402
import panneaux_r150 as pan  # noqa: E402
import referentiel_synthetique as referentiel  # noqa: E402

EQUIPE_AGE = "équipe AT"
EQUIPES_AGE = (EQUIPE_AGE,)
CLE_DEPART = 4000
RESOLUTION_NON_FAITE = referentiel.PREFIXE + "resolution-non-faite"        # celle que le référentiel synthétique range dans sa liste des résolutions « non faites »
RESOLUTION_FAITE = base.SENTINELLES[1]                                       # une résolution que cette liste ne contient pas
STATUT_DEFINITION = referentiel._STATUTS_INVENTES["definition"]              # avant l'engagement ; le jeu n'a aucun statut de ce segment
STATUT_ENGAGEMENT = referentiel.STATUT_PRET                                  # le point d'engagement des définitions synthétiques
STATUT_TERMINE = next(statut for _, _, categorie, statut, _ in base.GROUPES if categorie == "Done")
TYPE_HISTOIRE = pan.TYPE_HISTOIRE
TYPE_DEFAUT = base.TYPE_DEFAUT
MARDI, JEUDI = timedelta(days=1, hours=12), timedelta(days=3, hours=12)

# Mouvements : (type, semaine de création w, semaine de démarrage w ou None, semaine de fin w ou None, issue, nombre). Issue : « fini », « abandonne » ou None (en cours).
# w = 1 est la dernière semaine ISO complète avant l'instant du chargement ; plus w est grand, plus la semaine est ancienne (jamais au-delà de 20 : l'année groupée les garde).
MOUVEMENTS = (
    (TYPE_HISTOIRE, 12, None, 12, "abandonne", 6),     # créés puis fermés « non fait » sans engagement : ni démarrés ni abandonnés
    (TYPE_HISTOIRE, 11, 11, 8, "fini", 6),             # démarrés en w = 11, finis en w = 8
    (TYPE_HISTOIRE, 7, 7, 7, "abandonne", 1),          # une semaine à 1 abandonné
    (TYPE_HISTOIRE, 6, 6, 6, "abandonne", 2),          # 2
    (TYPE_HISTOIRE, 5, 5, 5, "abandonne", 3),          # 3
    (TYPE_HISTOIRE, 4, 4, 4, "abandonne", 4),          # 4
    (TYPE_HISTOIRE, 3, 3, 3, "abandonne", 5),          # exactement 5 : rendu
    (TYPE_HISTOIRE, 2, 2, 2, "abandonne", 6),          # 6
    (TYPE_DEFAUT, 10, 10, None, None, 6),              # six défauts démarrés (ligne des défauts rendue), en cours
    (TYPE_DEFAUT, 9, 9, None, None, 2),                # deux défauts démarrés : ligne masquée
)
SEMAINE_SANS_MOUVEMENT = 14

# Les attendus par semaine w, colonne : le compte de la vue avant masquage ; les histoires et les défauts à part. Recomptés depuis les tickets par les tests.
ATTENDUS = {
    (11, "started_n"): 6, (8, "finished_n"): 6,
    (7, "started_n"): 1, (7, "abandoned_n"): 1,
    (6, "started_n"): 2, (6, "abandoned_n"): 2,
    (5, "started_n"): 3, (5, "abandoned_n"): 3,
    (4, "started_n"): 4, (4, "abandoned_n"): 4,
    (3, "started_n"): 5, (3, "abandoned_n"): 5,
    (2, "started_n"): 6, (2, "abandoned_n"): 6,
    (10, "defects_started_n"): 6, (9, "defects_started_n"): 2,
}
ABANDONNES_PAR_SEMAINE = {7: 1, 6: 2, 5: 3, 4: 4, 3: 5, 2: 6}


def lundi_courant(maintenant: datetime) -> datetime:
    jour = maintenant.astimezone(timezone.utc)
    return datetime(jour.year, jour.month, jour.day, tzinfo=timezone.utc) - timedelta(days=jour.weekday())


def lundi_de(maintenant: datetime, w: int) -> datetime:
    return lundi_courant(maintenant) - timedelta(weeks=w)


def construire_age(maintenant: datetime) -> list[dict]:
    """Les tickets de la conviction C, dans un ordre fixe ; aucune date ne vient d'autre chose que de `maintenant` et du rang du ticket."""
    tickets: list[dict] = []
    rang = 0
    for type_, w_cree, w_debut, w_fin, issue, nombre in MOUVEMENTS:
        for _ in range(nombre):
            rang += 1
            cree = lundi_de(maintenant, w_cree) + MARDI - timedelta(days=1)
            transitions = []
            if w_debut is not None:
                debut = lundi_de(maintenant, w_debut) + MARDI
                transitions.append((debut, STATUT_DEFINITION, STATUT_ENGAGEMENT))
            resolu = resolution = None
            statut, categorie = (STATUT_ENGAGEMENT, "In Progress") if w_debut is not None else (STATUT_DEFINITION, "To Do")
            if issue is not None:
                resolu = lundi_de(maintenant, w_fin) + JEUDI
                resolution = RESOLUTION_FAITE if issue == "fini" else RESOLUTION_NON_FAITE
                transitions.append((resolu, STATUT_ENGAGEMENT if w_debut is not None else STATUT_DEFINITION, STATUT_TERMINE))
                statut, categorie = STATUT_TERMINE, "Done"
            tickets.append({
                "cle": f"{base.PREFIXE_CLE}{CLE_DEPART + rang}", "projet": base.SENTINELLES[0], "type": type_, "statut": statut, "categorie": categorie,
                "cree": cree, "resolu": resolu, "resolution": resolution, "debut": resolu or cree, "points": 1 + rang % 5, "maj": resolu or cree,
                "equipe": EQUIPE_AGE, "parent": None, "transitions": transitions, "liens": [],
            })
    return tickets


def supplement(maintenant: datetime):
    """`(tickets, équipes)` que le chargeur de la tranche 0 ajoute à son jeu : les panneaux (donc la tranche 1) inchangés, puis ce jeu, et les équipes des trois."""
    tickets, equipes = pan.supplement(maintenant)
    return tickets + construire_age(maintenant), tuple(equipes) + EQUIPES_AGE


def main(argv=None, env=None, connecter=None) -> int:
    """Le chargeur de la tranche 0 (mêmes gardes, même rôle d'import) avec les jeux des tranches 1, des panneaux et de la conviction C en plus."""
    return base.main(argv, env, connecter, fournir_supplement=supplement)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
