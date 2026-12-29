"""Data of the Rebondine demo (change mothra-public-demo-rebondine, task 1.1; scenarios of specs/mothra-public-demo; design D3 to D5): blocking links, ready
queue, Mobile, initiatives, balanced product, statuses. Teams are designated by their rank in the organisation file. A recount of the tickets, written apart from
the views, on several load days. Invented data, no database.

    bash tests/run_all.sh mothra_donnees

Replaces: nothing. Removal: with the demo profile.
"""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_demo import INSTANT_A, INSTANT_B, demo, equipes_de, organisation  # noqa: E402
import referentiel_synthetique as referentiel  # noqa: E402
import tranche1  # noqa: E402

INSTANTS = (INSTANT_A, INSTANT_B, datetime(2027, 1, 2, 9, 0, tzinfo=timezone.utc), datetime(2027, 3, 30, 9, 0, tzinfo=timezone.utc))
CONTACT, AGENDA, CATALOGUE, NOTIFICATIONS, MOTIVATION, IDENTITY, MOBILE = 0, 1, 4, 6, 7, 9, 11
CLOSED = (2, 1, 0)          # oldest first; 0 is the judged quarter
WORK = ("Story", "Task")    # the types the team views count


def bounds(now, k):
    return tranche1.debut_trimestre(now, k + 1), tranche1.debut_trimestre(now, k)


def finished(tickets, team, now, k):
    start, end = bounds(now, k)
    return [t for t in tickets if t["equipe"] == team and t["type"] in WORK and t["resolu"] and start <= t["resolu"] < end]


def committed_at(ticket):
    """First entry into the ready status or an implementation status; None when never committed."""
    committed = {referentiel.STATUT_PRET, referentiel.WAITING_STATUS, referentiel.REVIEW_STATUS, "In Progress"}
    return min((when for when, _, to in ticket["transitions"] if to in committed), default=None)


def status_at(ticket, instant):
    past = sorted((when, to) for when, _, to in ticket["transitions"] if when < instant)
    return past[-1][1] if past else None


def ready_queue(tickets, team, end):
    return [t for t in tickets if t["equipe"] == team and t["type"] in WORK and t["cree"] < end and status_at(t, end) == referentiel.STATUT_PRET]


class Rebondine(unittest.TestCase):
    def check(self, assertion):
        teams = equipes_de(organisation())
        for now in INSTANTS:
            with self.subTest(now=now.date()):
                assertion(demo().construire(now), teams, now)


class BlockingLinks(Rebondine):
    def test_contact_and_the_confirmed_teams_are_blocked_by_mobile(self):
        def assertion(tickets, teams, now):
            by_key = {t["cle"]: t for t in tickets}
            sources = {}
            for source in tickets:
                for target, kind in source["liens"]:
                    if kind == "blocks" and source["equipe"] != by_key[target]["equipe"]:
                        sources.setdefault(target, []).append(source)
            for k in CLOSED:
                for rank, expected in ((CONTACT, 8), (CATALOGUE, 1 if k != 1 else 0), (IDENTITY, 1 if k != 1 else 0), (NOTIFICATIONS, 1 if k != 1 else 0)):
                    done = finished(tickets, teams[rank], now, k)
                    blocked = [t for t in done if t["cle"] in sources]
                    self.assertEqual(len(blocked), expected, (rank, k))
                    for target in blocked:
                        for source in sources[target["cle"]]:
                            self.assertEqual(source["equipe"], teams[MOBILE], (rank, k))
                            self.assertIsNotNone(source["resolu"], source["cle"])
                self.assertEqual(len(finished(tickets, teams[CONTACT], now, k)), 20, k)
            self.assertEqual(len(finished(tickets, teams[CATALOGUE], now, 0)), 20)
        self.check(assertion)


class ReadyQueue(Rebondine):
    def test_each_team_with_a_queue_holds_three_to_five_ready_items_at_the_judged_quarter_end(self):
        def assertion(tickets, teams, now):
            end = bounds(now, 0)[1]
            for rank in (CONTACT, AGENDA, CATALOGUE, NOTIFICATIONS, MOTIVATION, IDENTITY):
                self.assertIn(len(ready_queue(tickets, teams[rank], end)), (3, 4, 5), rank)
        self.check(assertion)

    def test_the_confirmed_teams_hold_less_than_four_weeks_of_work(self):
        def assertion(tickets, teams, now):
            end = bounds(now, 0)[1]
            for rank in (CATALOGUE, NOTIFICATIONS, IDENTITY):
                queue = len(ready_queue(tickets, teams[rank], end))
                four_weeks = len(finished(tickets, teams[rank], now, 0)) * 4 / 13
                self.assertTrue(0 < queue < four_weeks, (rank, queue, four_weeks))
        self.check(assertion)

    def test_the_backlog_of_notifications_is_mostly_never_committed(self):
        def assertion(tickets, teams, now):
            end = bounds(now, 0)[1]
            never = [t for t in tickets if t["equipe"] == teams[NOTIFICATIONS] and t["type"] in WORK and t["cree"] < end
                     and t["resolu"] is None and committed_at(t) is None]
            self.assertGreaterEqual(len(never), 60)
        self.check(assertion)

    def test_no_ticket_field_holds_a_person_an_availability_or_an_absence(self):
        def assertion(tickets, teams, now):
            fields = {"cle", "projet", "type", "statut", "categorie", "cree", "resolu", "resolution", "debut", "points", "maj", "equipe", "equipes", "parent", "liens", "transitions"}
            self.assertEqual({name for t in tickets for name in t} - fields, set())
        self.check(assertion)


class Mobile(Rebondine):
    def test_mobile_creates_and_starts_more_stories_than_it_finishes(self):
        def assertion(tickets, teams, now):
            stories = [t for t in tickets if t["equipe"] == teams[MOBILE] and t["type"] == "Story"]
            created, started, done = [], [], []
            for k in CLOSED:
                start, end = bounds(now, k)
                created.append(sum(start <= t["cree"] < end for t in stories))
                started.append(sum(committed_at(t) is not None and start <= committed_at(t) < end for t in stories))
                done.append(sum(t["resolu"] is not None and start <= t["resolu"] < end for t in stories))
            self.assertEqual(done, [20, 20, 20])
            self.assertEqual(created[:2], [28, 32], created)
            self.assertGreaterEqual(created[2], 36, created)
            for k in range(3):
                self.assertGreater(started[k], done[k], (created, started, done))
        self.check(assertion)


class Initiatives(Rebondine):
    def test_one_initiative_in_progress_per_value_stream_is_the_parent_of_its_epics(self):
        def assertion(tickets, teams, now):
            initiatives = {t["cle"]: t for t in tickets if t["type"] == "Initiative"}
            self.assertEqual(len(initiatives), 4)
            for initiative in initiatives.values():
                self.assertEqual((initiative["equipes"], initiative["categorie"]), ([], "In Progress"), initiative["cle"])
                self.assertIn(referentiel.STATUT_PRET, [to for _, _, to in initiative["transitions"]], initiative["cle"])
            streams = organisation()["value_streams"]
            used = set()
            for stream in streams:
                parents = {t["parent"] for t in tickets if t["type"] == "Epic" and t["equipe"] in stream["equipes"]}
                self.assertEqual(len(parents), 1, stream["nom"])
                self.assertTrue(parents <= set(initiatives), (stream["nom"], parents))
                used |= parents
            self.assertEqual(used, set(initiatives))
        self.check(assertion)


class BalancedProduct(Rebondine):
    """Started against finished over the 52 complete weeks before the load: the local problem of Mobile in a balanced product (the balance read by wip_age)."""

    def test_mobile_starts_far_more_than_it_finishes_and_the_whole_product_does_not(self):
        def assertion(tickets, teams, now):
            midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = midnight - timedelta(days=midnight.weekday())
            start = end - timedelta(weeks=52)
            items = [t for t in tickets if t["type"] not in ("Epic", "Initiative")]

            def ratio(chosen):
                started = sum(committed_at(t) is not None and start <= committed_at(t) < end for t in chosen)
                done = sum(t["resolu"] is not None and start <= t["resolu"] < end for t in chosen)
                return started / done

            self.assertGreaterEqual(ratio([t for t in items if t["equipe"] == teams[MOBILE]]), 1.5)
            self.assertLessEqual(ratio([t for t in items if t["equipe"] != teams[MOBILE]]), 1.05)
            self.assertLessEqual(ratio(items), 1.1)
        self.check(assertion)


class ReadableHistory(Rebondine):
    def test_six_statuses_and_returns_from_review(self):
        def assertion(tickets, teams, now):
            six = {"To Do", "In Progress", "Done", referentiel.STATUT_PRET, referentiel.WAITING_STATUS, referentiel.REVIEW_STATUS}
            seen = {status for t in tickets for _, origin, to in t["transitions"] for status in (origin, to)}
            self.assertEqual(seen, six)
            self.assertFalse([t["cle"] for t in tickets if t["statut"].startswith("SYN-")])
            self.assertTrue(any((origin, to) == (referentiel.REVIEW_STATUS, "In Progress") for t in tickets for _, origin, to in t["transitions"]))
        self.check(assertion)


if __name__ == "__main__":
    unittest.main()
