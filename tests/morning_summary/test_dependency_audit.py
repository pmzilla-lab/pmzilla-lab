"""R-901, "Done when" 3: the result of the dependency audit appears in the morning summary, and never blocks it.

The source is audit-npm.tsv, written by tools/portables_mac.sh (columns debut, sommet, verdict, detail) in <lab folder>/portables-mac/, the lab folder being
the parent of the content folder. The last line is the one reported. No file: no line and no key (same rule as the reminders).
Part and JSON key: `dependency_audit` = {state: healthy | vulnerable | unreachable | not_run | unreadable, date, counts (vulnerable only)}.

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/morning_summary -v
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Labo, HIER, JOUR, SENTINELLE  # noqa: E402

HEADER = "debut\tsommet\tverdict\tdetail"
TIP = "0123456789abcdef0123456789abcdef01234567"
CLEAN = "critical=0 high=0 moderate=0 low=0 info=0"
FOUND = "critical=1 high=6 moderate=0 low=0 info=0"


class DependencyAudit(Labo):
    def audit(self, *rows):
        """rows: (date, verdict, detail); written where the scheduled pass writes them, beside the content folder."""
        folder = self.racine.parent / "portables-mac"
        folder.mkdir(exist_ok=True)
        lines = [HEADER, *(f"{date}T18:00:05\t{TIP}\t{verdict}\t{detail}" for date, verdict, detail in rows)]
        (folder / "audit-npm.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def output(self, *argv, **options):
        code, out, _ = self.lancer(*argv, **options)
        self.assertEqual(code, 0, "the audit result never blocks the summary")
        return out

    def audit_lines(self, *argv):
        return [line for line in self.output(*argv).splitlines() if "udit" in line]

    def test_healthy_audit_is_reported_with_its_date(self):
        self.audit((HIER, "sain", CLEAN))
        self.assertEqual(self.audit_lines(), [f"Audit des dépendances du {HIER} : sain"])
        self.assertEqual(self.audit_lines("--language", "en"), [f"Dependency audit of {HIER}: healthy"])

    def test_vulnerabilities_are_reported_with_their_counts(self):
        self.audit((HIER, "vulnérable", FOUND))
        self.assertEqual(self.audit_lines(), [f"Audit des dépendances du {HIER} : vulnérable (critical=1 high=6 moderate=0 low=0 info=0)"])
        self.assertEqual(self.audit_lines("--language", "en"), [f"Dependency audit of {HIER}: vulnerable (critical=1 high=6 moderate=0 low=0 info=0)"])

    def test_unreachable_registry_and_audit_not_run_are_said(self):
        for verdict, detail, french, english in (("injoignable", "code 1", "registre npm injoignable", "npm registry unreachable"),
                                                 ("non-lancé", "verrou de main illisible", "non lancé", "not run")):
            self.audit((HIER, verdict, detail))
            self.assertEqual(self.audit_lines(), [f"Audit des dépendances du {HIER} : {french}"])
            self.assertEqual(self.audit_lines("--language", "en"), [f"Dependency audit of {HIER}: {english}"])

    def test_only_the_last_line_is_reported(self):
        self.audit(("2026-10-12", "vulnérable", FOUND), (HIER, "sain", CLEAN))
        self.assertEqual(self.audit_lines(), [f"Audit des dépendances du {HIER} : sain"])

    def test_a_file_that_cannot_be_read_is_said_and_its_text_never_printed(self):
        for row in ((HIER, SENTINELLE, CLEAN), (HIER, "vulnérable", SENTINELLE), (SENTINELLE, "sain", CLEAN)):
            self.audit(row)
            out = self.output()
            self.assertIn("Audit des dépendances : état illisible", out.splitlines(), row)
            self.assertNotIn(SENTINELLE, out)
        self.audit()
        self.assertEqual(self.audit_lines(), ["Audit des dépendances : état illisible"])
        self.assertEqual(self.audit_lines("--language", "en"), ["Dependency audit: state unreadable"])

    def test_json_key(self):
        self.audit((HIER, "vulnérable", FOUND))
        part = json.loads(self.output("--json"))["dependency_audit"]
        self.assertEqual(part, {"state": "vulnerable", "date": HIER, "counts": {"critical": 1, "high": 6, "moderate": 0, "low": 0, "info": 0}})
        self.audit((JOUR, "sain", CLEAN))
        self.assertEqual(json.loads(self.output("--json"))["dependency_audit"], {"state": "healthy", "date": JOUR})

    def test_notification_carries_the_line_without_the_commit(self):
        self.audit((HIER, "vulnérable", FOUND))
        code, _, _ = self.lancer_planifie()
        self.assertEqual(code, 0)
        [call] = self.notifications()
        self.assertIn(f"Audit des dépendances du {HIER} : vulnérable", call[-1])
        self.assertNotIn(TIP, call[-1])

    def test_no_file_no_line_and_no_key(self):
        self.tout_connu()
        self.assertEqual(self.audit_lines(), [])
        self.assertNotIn("dependency_audit", json.loads(self.output("--json")))


if __name__ == "__main__":
    unittest.main()
