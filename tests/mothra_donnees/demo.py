"""Jeu de démo complet de Mothra : l'organisation inventée et ses douze équipes (besoin 370, change mothra-public-demo-complete-dataset, DD1 et DD2).

L'organisation tient dans demo_organisation.json (un produit, quatre value streams, treize équipes, des noms seulement) : le chargeur Python et la graine
TypeScript le lisent, donc la correspondance équipe, value stream a une seule source. Ce module lit ce seul fichier, par son chemin fixe dans l'arbre.
Le flux (DD4, DD5) : quatre trimestres civils alignés sur l'instant du chargement, comme la tranche 1. Les éléments terminés des trois trimestres clos tombent
à cinq jours au moins de chaque bord, en grappes de cinq par semaine (aucune ligne hebdomadaire masquée sauf aux deux cellules témoins) et ne dépendent pas du jour
du chargement dans un trimestre (sauf ceux sans équipe du premier mois du trimestre courant, présents une fois ce mois terminé, pour la conviction travail en cours et temps de cycle) ; les éléments ouverts du trimestre courant se placent par rapport à l'instant. Chaque équipe a au moins vingt éléments terminés
par trimestre clos, sauf trois témoins (le troisième : aucun élément fini au trimestre clos du milieu, témoin sans donnée) : une équipe d'un trimestre à quatre éléments (masquée aux sessions ; affichée par l'application tant que le masquage est désactivé) et une équipe de huit éléments sur la lecture, dont un trimestre de cinq (la année groupée, masquée par la règle complémentaire des trimestres masqués)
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
WAITING_STATUS, REVIEW_STATUS = referentiel.WAITING_STATUS, referentiel.REVIEW_STATUS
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
    (15, (5, 5, 5), ((GRAPPE,) * 4, (2, 2), (GRAPPE,) * 4)),                 # témoin du petit trimestre : 4 éléments
    (3, (6, 6, 6), ((2,), (1,), (GRAPPE,))),                                 # témoin d'échantillon insuffisant : un trimestre à 5 éléments (insuffisant), deux masqués, 8 sur la lecture
    (2, (6, 6, 6), ((GRAPPE,) * 5,) * 3),                                    # backlog case (rank 6): stable cycle
    (2, (16, 8, 3), ((GRAPPE,) * 5,) * 3),                                   # falling cycle: not stable because the team improves
    (2, (10, 10, 10), ((GRAPPE,) * 6, (GRAPPE,) * 6, (GRAPPE,) * 4)),        # débit en baisse au dernier trimestre
    (15, (8, 9, 8), ((GRAPPE,) * 4,) * 3),                                  # stable: equal throughput in the three quarters
    (3, (7, 7, 7), ((GRAPPE,) * 5,) * 3),
    (15, (5, 5, 5), ((GRAPPE,) * 4,) * 3),
    (15, (5, 5, 5), ((GRAPPE,) * 4, (), (GRAPPE,) * 4)),                     # témoin sans donnée : aucun élément fini au trimestre clos du milieu
)
JOUR_PREMIERE_GRAPPE = 6

# Tranche 2 (mothra-slice-2, design « Demo ») : les témoins de l'hypothèse 2, par rang d'équipe : (éléments ouverts jamais engagés de moins d'un an, de plus d'un an).
# Dans l'ordre : entre les bornes de taille, grand et ancien (les deux seuils hauts dépassés, fiche semée « confirmée » : ses trois explications sont mesurées et
# écartées au dernier trimestre clos, R-1048 et R-1109), petit, sous la taille fiable, masqué (2 : les ouverts engagés ne comptent pas, R-1117).
# Notifications (rang 6) : sa file prête à la fin du trimestre jugé compte trois éléments (READY_QUEUE_SIZE), entrés au jour 80 du plus ancien trimestre clos et jamais
# commencés ; sous cinq, donc masquée quand le masquage est actif.
TEMOINS_BACKLOG = {0: (32, 8), 6: (36, 24), 7: (14, 6), 8: (6, 0), 9: (2, 0)}
# Les défauts terminés, par trimestre clos : une grappe pour chacune de ces équipes et pour Catalogue (sauf au trimestre du milieu), et une grappe sans équipe
# (30 avec équipe pour 5 sans, 25 pour 5 au trimestre du milieu), puis les grappes de EXTRA_DEFECT_RANKS.
EQUIPES_AVEC_DEFAUTS = tuple(TEMOINS_BACKLOG)
TYPE_DEFAUT = "Bug"                  # le type de défaut du jeu, que le chargeur déclare au référentiel synthétique (jeu_synthetique.TYPE_DEFAUT)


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
        transitions = _history(self.rang, engage, resolu)
        return self._ajouter(equipe, "Story", "Done", "Done", cree, resolu, transitions, parent)

    def defaut(self, equipe, trimestre, jour) -> None:
        """Un défaut terminé au trimestre clos donné ; équipe vide : sans champ équipe."""
        self.fait(equipe, trimestre, 5, 2, jour)
        self.tickets[-1]["type"] = TYPE_DEFAUT
        if not equipe:
            self.tickets[-1]["equipes"] = []

    def finished_without_team(self, quarter, cycle, day) -> None:
        """A story finished this day of a quarter (0: the last closed one, -1: the current one) with no team: it enters no team reading."""
        self.fait("", quarter, cycle, 2, day)
        self.tickets[-1]["equipes"] = []

    def dormant(self, equipe, age) -> None:
        """Un élément à faire jamais engagé, créé avant la fenêtre des trois trimestres clos : son âge à chaque fin de trimestre ne dépend pas du jour du chargement."""
        cree = tranche1.debut_trimestre(self.maintenant, 3) - timedelta(days=age)
        self._ajouter(equipe, "Story", "To Do", "To Do", cree, None, [], None)

    def pret(self, equipe, jours_depuis_creation, parent=None) -> str:
        # Jamais avant le début du trimestre courant : sinon, chargé en début de trimestre, l'élément serait prêt à la fin du dernier trimestre clos, et la
        # file prête, donc le verdict des fiches de démo (R-1109), changerait selon le jour du chargement.
        cree = max(self.maintenant - timedelta(days=jours_depuis_creation), tranche1.debut_trimestre(self.maintenant, 0))
        # Le statut courant reste « To Do » : le nom du statut prêt du référentiel porte le préfixe SYN- et la vue de statut expose la colonne du statut ;
        # l'entrée dans le statut prêt (l'engagement) est dans les transitions, qu'aucune vue de statut n'expose.
        return self._ajouter(equipe, "Story", "To Do", "To Do", cree, None, [(min(cree + timedelta(days=1), self.maintenant), "To Do", STATUT_PRET)], parent)

    def en_cours(self, equipe, jours_depuis_creation, jours_depuis_engagement, parent=None, start_known=True) -> str:
        cree = self.maintenant - timedelta(days=jours_depuis_creation)
        engage = self.maintenant - timedelta(days=jours_depuis_engagement)
        transitions = ([(engage, "To Do", STATUT_PRET), (engage + timedelta(hours=1), STATUT_PRET, "In Progress")] if start_known
                       else [(engage, "To Do", "In Progress")])
        return self._ajouter(equipe, "Story", "In Progress", "In Progress", cree, None, transitions, parent)

    def queued(self, team, entered_at: datetime) -> None:
        """A story that entered the ready status at this instant and was never started."""
        self._ajouter(team, "Story", "To Do", "To Do", entered_at - timedelta(days=3), None, [(entered_at, "To Do", STATUT_PRET)], None)

    def started_story(self, team, started_at: datetime) -> None:
        """A story created three days before its start, started and never finished."""
        transitions = [(started_at, "To Do", STATUT_PRET), (started_at + timedelta(hours=1), STATUT_PRET, "In Progress")]
        self._ajouter(team, "Story", "In Progress", "In Progress", started_at - timedelta(days=3), None, transitions, None)

    def initiative(self) -> str:
        """An initiative in progress, with no team: the parent of the epics of a value stream."""
        started_at = self.maintenant - timedelta(days=100)
        transitions = [(started_at, "To Do", STATUT_PRET), (started_at + timedelta(hours=1), STATUT_PRET, "In Progress")]
        key = self._ajouter("", "Initiative", "In Progress", "In Progress", started_at - timedelta(days=3), None, transitions, None)
        self.tickets[-1]["equipes"] = []
        return key

    def open_without_team(self, started_at: datetime, finished_at: datetime | None = None) -> None:
        """An item in progress with no team, started (engaged in the ready status) at this instant, then "In Progress" at once: it enters no team reading, and its
        current status is not a ready-queue one (age of the work in progress, mothra-conviction-wip-age, task 9.4)."""
        transitions = [(started_at, "To Do", STATUT_PRET), (started_at + timedelta(hours=1), STATUT_PRET, "In Progress")]
        category = "In Progress" if finished_at is None else "Done"
        if finished_at is not None:
            transitions.append((finished_at, "In Progress", "Done"))
        self._ajouter("", "Story", category, category, started_at - timedelta(days=1), finished_at, transitions, None)
        self.tickets[-1]["equipes"] = []

    def epic_ouverte(self, equipe, categorie, jours_depuis_creation, parent=None) -> str:
        """Une epic à faire ou en cours : créée par rapport à l'instant."""
        cree = self.maintenant - timedelta(days=jours_depuis_creation)
        transitions = ([] if categorie == "To Do"
                       else [(cree + timedelta(days=1), "To Do", STATUT_PRET), (cree + timedelta(days=1, hours=1), STATUT_PRET, categorie)])
        return self._ajouter(equipe, "Epic", categorie, categorie, cree, None, transitions, parent)

    def epic_finie(self, equipe, parent=None) -> str:
        """Une epic terminée au trimestre clos d'avant le dernier, au 80e jour (à dix jours de la fin, à cinq au moins du bord) : sa date ne dépend que du trimestre."""
        resolu = tranche1.debut_trimestre(self.maintenant, 2) + timedelta(days=80)
        cree = resolu - timedelta(days=120)
        return self._ajouter(equipe, "Epic", "Done", "Done", cree, resolu,
                             [(cree + timedelta(days=1), "To Do", "In Progress"), (resolu, "In Progress", "Done")], parent)


# Work in progress (mothra-public-demo-rebondine, design D5): a balanced product. A few items started long ago, dormant at every month end; and a cohort of young
# items shortly before each month end but the quiet ones (see `quiet`), finished soon after. A cohort that would finish
# after the first month of the current quarter stays open, so the finished items do not depend on the load day within a quarter.
COHORT_SIZE = 16
COHORT_DAYS_BEFORE_MONTH_END = 3
# Nine days: a cohort finished just after a quarter end stays five days at least from that edge.
COHORT_CYCLE_DAYS = 9
# Ranks in the order of the organisation file.
CONTACT, AGENDA, PAYMENT, SESSIONS, CATALOGUE, NOTIFICATIONS, MOTIVATION, REPORT, IDENTITY, VIDEO, MOBILE = 0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11
# Capacity (design D3): a ready queue per team, entered on day 80 of the oldest closed quarter (see LATE_QUEUE_RANKS) and never started; team level only.
READY_QUEUE_RANKS = (CONTACT, AGENDA, CATALOGUE, NOTIFICATIONS, MOTIVATION, IDENTITY)
READY_QUEUE_SIZE = 3
READY_QUEUE_DAY = 80
# Since R-1109, waiting and stability read the queue at the end of each of the three closed quarters and keep the highest. The confirmed teams of these two hold
# one item until the latest quarter, the others enter on its day 80: Catalogue finishes only four items in the middle quarter, and five stories of Identité are
# still in the ready status at its end.
LATE_QUEUE_RANKS = (CATALOGUE, IDENTITY)
LATE_QUEUE_FIRST_ITEMS = 1
# Balance (D5): teams that also finish old items, all in the oldest closed quarter, so before its quiet month end.
OLD_ITEM_RANKS = (PAYMENT, SESSIONS, REPORT, VIDEO)
OLD_ITEMS_PER_CLUSTER = 4
OLD_ITEMS_CLUSTERS = 4
OLD_ITEMS_STARTED_BEFORE_OLDEST_QUARTER = 120
# Mobile starts more than it finishes (D4): stories never finished, per closed quarter from the oldest.
MOBILE_UNFINISHED = (8, 12, 16)
# (first start day, days between starts) per closed quarter from the oldest: the oldest ones start after the quiet month end.
MOBILE_UNFINISHED_STARTS = ((62, 3), (10, 4), (10, 4))
# Dependencies (D3): finished items blocked by a finished item of Mobile, per closed quarter index (0: the latest).
BLOCKED_BY_MOBILE = {2: {CONTACT: 8, CATALOGUE: 1, IDENTITY: 1, NOTIFICATIONS: 1}, 1: {CONTACT: 8},
                     0: {CONTACT: 8, CATALOGUE: 1, IDENTITY: 1, NOTIFICATIONS: 1}}
# Defects with a team, beyond those of EQUIPES_AVEC_DEFAUTS (R-835): the end-to-end run loads the witness dataset too, whose finished defects never carry a team (up to
# eight per closed quarter). One more cluster per entry, none of which has a confirmed sheet, keeps the coverage of the defects' team field at 80 %
# or more there; Paiement, the largest team, takes two, and Mobile none (its created items stay far above its finished ones). In the middle quarter, where Catalogue has none, Rapport finishes a second cluster.
EXTRA_DEFECT_RANKS = (AGENDA, PAYMENT, PAYMENT, SESSIONS, VIDEO)
MIDDLE_QUARTER_DEFECT_RANK = REPORT
# Finished tasks with a team (R-835): the witness dataset finishes 10, 10, then 18 tasks without a team beside 20 with one, which raises the product-level attachment
# signal and bars any confirmed stability sheet. The finished items of these two teams that have no parent are tasks: same teams, same dates, same throughput.
TASK_RANKS = (SESSIONS, VIDEO)
# In-progress stories with no known start: two per team for this many teams, the others pass through the ready status.
TEAMS_WITH_UNKNOWN_START = 3
DORMANT_ITEMS = 6
DORMANT_STARTED_DAYS_AGO = 800


# WIP-cycle-time conviction (design D5): a few finished items with no team, so no team reading changes. In the third month of each closed quarter, where no
# team finishes anything, (items, cycle time in days), oldest quarter first; the first and the last are too few for a median (a pair without a value). The last one
# keeps such a pair when the demo is loaded with the witness dataset, which adds three items to that month: in the first two months of a quarter, it is the only one. Then the
# first month of the current quarter, once complete. The values give no rising association with the work in progress: the sheet is contradicted.
CURRENT_QUARTER_CYCLE = 4
CLOSED_QUARTER_MONTH_END_ITEMS = ((7, CURRENT_QUARTER_CYCLE), (12, 9), (5, 4))
ITEMS_WITH_MEDIAN = 12
THIRD_MONTH_DAY = 75
FIRST_MONTH_DAY = 18


def _history(rank: int, committed_at: datetime, finished_at: datetime) -> list:
    """The dated statuses of a finished item (design D4), a pure function of its rank: some skip the waiting or the review status, some come back from review."""
    steps = [(0.0, STATUT_PRET), (0.3, "In Progress")]
    if rank % 3:
        steps += [(0.45, WAITING_STATUS), (0.6, "In Progress")]
    if rank % 4:
        steps.append((0.7, REVIEW_STATUS))
        if rank % 5 == 0:
            steps += [(0.8, "In Progress"), (0.9, REVIEW_STATUS)]
    steps.append((1.0, "Done"))
    span, previous, transitions = finished_at - committed_at, "To Do", []
    for share, status in steps:
        transitions.append((finished_at if share == 1.0 else committed_at + span * share, previous, status))
        previous = status
    return transitions


def complete_month_ends(now: datetime, count: int) -> list[datetime]:
    """The last day (noon) of each of the last `count` complete months, oldest first."""
    ends, first = [], now.replace(day=1, hour=12, minute=0, second=0, microsecond=0)
    for _ in range(count):
        ends.append(first - timedelta(days=1))
        first = ends[-1].replace(day=1)
    return ends[::-1]


def _add_mobile_links(c: _Constructeur, finished: dict) -> None:
    by_key = {t["cle"]: t for t in c.tickets}
    for quarter, blocked in BLOCKED_BY_MOBILE.items():
        blockers = iter(finished[(MOBILE, quarter)])
        for rank, count in blocked.items():
            for target in finished[(rank, quarter)][:count]:
                by_key[next(blockers)]["liens"].append((target, "blocks"))


def _add_extra_defects(c: _Constructeur, teams: list[str]) -> None:
    for quarter in (2, 1, 0):
        for rank in EXTRA_DEFECT_RANKS + ((MIDDLE_QUARTER_DEFECT_RANK,) if quarter == 1 else ()):
            for day in jours_des_grappes((GRAPPE,), 0):
                c.defaut(teams[rank], quarter, day)


def _add_ready_queues(c: _Constructeur, teams: list[str]) -> None:
    early, late = (tranche1.debut_trimestre(c.maintenant, quarter) + timedelta(days=READY_QUEUE_DAY) for quarter in (3, 1))
    for rank in READY_QUEUE_RANKS:
        for index in range(READY_QUEUE_SIZE):
            c.queued(teams[rank], late if rank in LATE_QUEUE_RANKS and index >= LATE_QUEUE_FIRST_ITEMS else early)


def _add_old_items(c: _Constructeur, teams: list[str]) -> None:
    oldest = tranche1.debut_trimestre(c.maintenant, 3)
    started_at = oldest - timedelta(days=OLD_ITEMS_STARTED_BEFORE_OLDEST_QUARTER)
    for rank in OLD_ITEM_RANKS:
        for day in jours_des_grappes((OLD_ITEMS_PER_CLUSTER,) * OLD_ITEMS_CLUSTERS, rank % 3):
            finished_at = oldest + timedelta(days=day)
            c.fait(teams[rank], 2, (finished_at - started_at).days, PROFILS[rank][0], day)


def _add_mobile_unfinished(c: _Constructeur, team: str) -> None:
    for quarter, count, (first, every) in zip((2, 1, 0), MOBILE_UNFINISHED, MOBILE_UNFINISHED_STARTS):
        start = tranche1.debut_trimestre(c.maintenant, quarter + 1)
        for index in range(count):
            c.started_story(team, start + timedelta(days=first + every * index))


def construire(maintenant: datetime) -> list[dict]:
    """Les tickets du jeu de démo, dans un ordre fixe ; les éléments terminés ne dépendent que du trimestre de `maintenant`, les ouverts de l'instant."""
    equipes = equipes_de(charger_organisation())
    assert len(equipes) == len(PROFILS), "un profil par équipe"
    c = _Constructeur(maintenant)
    organisation = charger_organisation()
    initiatives = {}
    for stream in organisation["value_streams"]:
        key = c.initiative()
        initiatives.update({team: key for team in stream["equipes"]})
    finished: dict[tuple[int, int], list[str]] = {}
    for rang, equipe in enumerate(equipes):
        attente, cycles, grappes = PROFILS[rang]
        # DD6 : une epic par catégorie et par équipe, chacune parent de stories de la même équipe (la colonne du parent, qu'aucune vue n'expose)
        epic_a_faire = c.epic_ouverte(equipe, "To Do", 45, parent=initiatives[equipe])
        epic_en_cours = c.epic_ouverte(equipe, "In Progress", 90, parent=initiatives[equipe])
        epic_finie = c.epic_finie(equipe, parent=initiatives[equipe])
        for index, (cycle, tailles) in enumerate(zip(cycles, grappes)):
            for i, jour in enumerate(jours_des_grappes(tailles, rang % 3)):
                key = c.fait(equipe, 2 - index, cycle, attente, jour, parent=epic_finie if index == 1 and i < 2 else None)
                finished.setdefault((rang, 2 - index), []).append(key)
                if rang in TASK_RANKS and c.tickets[-1]["parent"] is None:
                    c.tickets[-1]["type"] = "Task"
        c.pret(equipe, 10, parent=epic_a_faire)
        c.pret(equipe, 25)
        # The stories with no known start are old enough to exist at the last month end, whatever the load day.
        if rang < TEAMS_WITH_UNKNOWN_START:
            c.en_cours(equipe, 80, 72, parent=epic_en_cours, start_known=False)
            c.en_cours(equipe, 68, 63, start_known=False)
        else:
            c.en_cours(equipe, 20, 12, parent=epic_en_cours)
            c.en_cours(equipe, 8, 3)
    # après la boucle : les tickets de la tranche 1 gardent leurs clés, leurs dates et leurs points
    for rang, (recents, anciens) in TEMOINS_BACKLOG.items():
        for age, nombre in ((5, recents), (300, anciens)):
            for _ in range(nombre):
                c.dormant(equipes[rang], age)
    for trimestre in (2, 1, 0):
        # Catalogue has no defect in the middle quarter: its masked witness of four items stays alone there.
        catalogue = [equipes[CATALOGUE]] if trimestre != 1 else []
        for equipe in [equipes[rang] for rang in EQUIPES_AVEC_DEFAUTS] + catalogue + [""]:
            for jour in jours_des_grappes((GRAPPE,), 0):
                c.defaut(equipe, trimestre, jour)
    # before the items placed from the load instant: their keys and hours (from the rank) depend on the quarter only
    for quarter, (count, cycle) in zip((2, 1, 0), CLOSED_QUARTER_MONTH_END_ITEMS):
        for _ in range(count):
            c.finished_without_team(quarter, cycle, THIRD_MONTH_DAY)
    if (maintenant.month - 1) % 3:
        for _ in range(ITEMS_WITH_MEDIAN):
            c.finished_without_team(-1, CURRENT_QUARTER_CYCLE, FIRST_MONTH_DAY)
    _add_extra_defects(c, equipes)
    _add_mobile_links(c, finished)
    _add_ready_queues(c, equipes)
    _add_old_items(c, equipes)
    _add_mobile_unfinished(c, equipes[MOBILE])
    # From the start of the fourth quarter back, so that the cohorts and their keys do not move with the load day within a quarter.
    origin = tranche1.debut_trimestre(maintenant, 4)
    finish_limit = (tranche1.debut_trimestre(maintenant, 0) + timedelta(days=31)).replace(day=1)
    oldest = tranche1.debut_trimestre(maintenant, 3)
    latest = tranche1.debut_trimestre(maintenant, 1)
    # No cohort at the end of the second month of the oldest closed quarter (its median is masked), nor of the latest one: it would finish in the month kept small.
    quiet = {(oldest.year, oldest.month + 1), (latest.year, latest.month + 1)}
    for month_end in complete_month_ends(maintenant, 18):
        if month_end < origin or (month_end.year, month_end.month) in quiet:
            continue
        started_at = month_end - timedelta(days=COHORT_DAYS_BEFORE_MONTH_END)
        finished_at = started_at + timedelta(days=COHORT_CYCLE_DAYS)
        for _ in range(COHORT_SIZE):
            c.open_without_team(started_at, finished_at if finished_at < min(finish_limit, maintenant) else None)
    for _ in range(DORMANT_ITEMS):
        c.open_without_team(maintenant - timedelta(days=DORMANT_STARTED_DAYS_AGO))
    return c.tickets
