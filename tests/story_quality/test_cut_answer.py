"""
Tests of `stop_reason` and of the output bound of `analyse` and `coach` (R-20261222-65, point 2): an answer cut at the output limit or
refused by the engine is counted as a refused answer and is NOT recorded as audited, so the next launch sends the item again. Fake
analysis server, fake key, fake store (aide_analyse.py). Invented data.
"""
from __future__ import annotations

import re
import unittest
from unittest import mock

import requests

from aide_analyse import EspaceAnalyse

# Lowest output bound accepted per request: room for the model's own reasoning on top of the JSON answer.
FLOOR = 2048
NOT_USABLE = ("max_tokens", "refusal")
# Slowest ordinary generation speed (tokens per second) the wait must cover: an answer that uses its whole output limit at this
# speed must not end the batch. A hypothesis, not a measure.
SLOW_TOKENS_PER_SECOND = 50


def cut_on(marker: str, reason: str):
    """stop_reason of the fake server: `reason` for the request that holds `marker`, a normal end otherwise."""
    return lambda request: reason if marker in request["messages"][0]["content"] else "end_turn"


class CutAnswer(EspaceAnalyse):
    def two_items(self):
        self.analyse.ajouter("ZZA-001", description="zzcut marker")
        self.analyse.ajouter("ZZA-002", description="plain text")

    def test_cut_or_refused_answer_is_not_recorded_as_audited(self):
        self.two_items()
        for reason in NOT_USABLE:
            with self.subTest(reason):
                self.analyse.verdicts.clear()
                self.analyse.audits.clear()
                # the text is complete and valid on purpose: only stop_reason says it cannot be used
                self.moteur.stop_reason = cut_on("zzcut", reason)
                code, out, _ = self.lancer("analyse", "--language", "en")
                self.assertEqual(code, 0)
                self.assertEqual(self.analyse.audites(), {"ZZA-002"})
                self.assertEqual({v["key"] for v in self.analyse.verdicts}, {"ZZA-002"})
                self.assertIn("engine answers refused: 1", out)

    def test_cut_item_is_sent_again_at_the_next_launch(self):
        self.two_items()
        self.moteur.stop_reason = cut_on("zzcut", "max_tokens")
        self.lancer("analyse", "--language", "en")
        self.moteur.stop_reason = lambda request: "end_turn"
        already = len(self.moteur.requetes)
        self.lancer("analyse", "--language", "en")
        self.assertEqual(len(self.moteur.requetes) - already, 1)
        self.assertIn("zzcut", self.moteur.textes()[-1])
        self.assertEqual(self.analyse.audites(), {"ZZA-001", "ZZA-002"})

    def test_cut_coaching_answer_keeps_the_previous_feedback(self):
        self.two_items()
        self.lancer("coach", "--keys", "ZZA-001", "--language", "en")
        before = list(self.analyse.coaching["ZZA-001"])
        writes = len(self.analyse.coaching_ecritures)
        self.moteur.stop_reason = cut_on("zzcut", "max_tokens")
        code, out, _ = self.lancer("coach", "--keys", "ZZA-001", "--language", "en")
        self.assertEqual(code, 0)
        self.assertEqual(self.analyse.coaching["ZZA-001"], before)
        self.assertEqual(len(self.analyse.coaching_ecritures), writes)
        self.assertIn("engine answers refused: 1", out)


    def test_done_line_counts_the_recorded_item_only(self):
        self.two_items()
        self.moteur.stop_reason = cut_on("zzcut", "max_tokens")
        code, out, _ = self.lancer("analyse", "--language", "en")
        self.assertEqual(code, 0)
        self.assertIn("analysis done: 1 items", out)
        self.assertIn("engine answers refused: 1", out)

    def test_cut_answer_in_a_sample_run_keeps_the_earlier_sample_verdicts(self):
        self.analyse.ajouter("ZZA-001", description="zzcut marker")
        self.lancer("analyse", "--sample", "1", "--language", "en")
        before = [dict(v) for v in self.analyse.verdicts]
        self.assertEqual({(v["sample"], v["verdict"]) for v in before}, {(True, "met")})
        # a different, complete and valid answer: recording it would be visible
        self.moteur.fabriquer = lambda request: self.moteur.valide(request).replace('"met"', '"not_met"')
        self.moteur.stop_reason = cut_on("zzcut", "max_tokens")
        code, out, _ = self.lancer("analyse", "--sample", "1", "--language", "en")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.moteur.requetes), 2)
        self.assertEqual(self.analyse.verdicts, before)
        self.assertIn("sample analysis done: 0 items", out)
        self.assertIn("engine answers refused: 1", out)

    def test_unknown_stop_reason_is_not_recorded(self):
        self.analyse.ajouter("ZZA-001")
        self.moteur.stop_reason = lambda request: "zz_unknown_reason"
        code, out, _ = self.lancer("analyse", "--language", "en")
        self.assertEqual(code, 0)
        self.assertEqual(self.analyse.verdicts, [])
        self.assertEqual(self.analyse.audits, {})
        self.assertIn("engine answers refused: 1", out)


class OutputBound(EspaceAnalyse):
    def test_estimate_output_part_is_the_sum_of_the_limits_sent(self):
        self.two_items()
        code, out, _ = self.lancer("analyse", "--language", "en")
        self.assertEqual(code, 0)
        estimated = int(re.search(r"about \d+ \+ (\d+) tokens", out).group(1))
        self.assertEqual(len(self.moteur.requetes), 2)
        self.assertEqual(estimated, sum(r["max_tokens"] for r in self.moteur.requetes))

    def two_items(self):
        self.analyse.ajouter("ZZA-001")
        self.analyse.ajouter("ZZA-002")

    def test_output_bound_leaves_room_for_audit_and_coaching(self):
        self.analyse.ajouter("ZZA-001")
        self.lancer("analyse", "--language", "en")
        self.lancer("coach", "--keys", "ZZA-001", "--language", "en")
        bounds = [r["max_tokens"] for r in self.moteur.requetes]
        self.assertEqual(len(bounds), 2)
        for bound in bounds:
            self.assertGreaterEqual(bound, FLOOR)


class EngineWait(EspaceAnalyse):
    """The wait given to the engine call follows the output limit sent. The wait is read on the call, nothing is slept."""

    def waits(self, *argv):
        """[(read wait in seconds, output limit)] of the calls of one launch, each one served by the fake server."""
        sent = []
        post = requests.Session.post

        def spy(session, url, **kwargs):
            wait = kwargs["timeout"]
            sent.append((wait[-1] if isinstance(wait, tuple) else wait, kwargs["json"]["max_tokens"]))
            return post(session, url, **kwargs)

        with mock.patch.object(requests.Session, "post", spy):
            code, _, _ = self.lancer(*argv, "--language", "en")
        self.assertEqual(code, 0)
        self.assertEqual(len(sent), 1)
        return sent

    def test_default_wait_covers_the_output_limit_in_audit_and_coaching(self):
        self.analyse.ajouter("ZZA-001")
        for argv in (("analyse",), ("coach", "--keys", "ZZA-001")):
            with self.subTest(argv[0]):
                [(wait, limit)] = self.waits(*argv)
                self.assertGreaterEqual(wait, limit / SLOW_TOKENS_PER_SECOND)

    def test_longer_configured_wait_is_kept(self):
        self.ecrire_moteur(self.PLAFOND + "    timeout_seconds: 900\n")
        self.analyse.ajouter("ZZA-001")
        [(wait, _)] = self.waits("analyse")
        self.assertEqual(wait, 900)


if __name__ == "__main__":
    unittest.main()
