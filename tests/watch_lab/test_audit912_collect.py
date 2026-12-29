"""Audit R-912, second pass, N-1 (collection). Invented data, fake server, fake storage.

    bash tests/run_all.sh watch_lab
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "watch_lab"))
sys.path.insert(0, str(ROOT / "tools"))
import test_watch_lab as base  # noqa: E402

veille, fake_store = base.veille, base.fake_store
LONG = "https://other.test/" + "a" * 4000
REFUSED = "https://other.test/refused"
BODY = base.paragraphes(30)


def linking(target: str) -> str:
    return BODY + f"<p><a href='{target}'>a link</a></p>"


class Refusing(base.Base):
    """The storage refuses one link; as in PostgreSQL, nothing is accepted then until the transaction is rolled back."""

    def refuse(self):
        aborted = []

        def guard(method, refused=lambda *a: False):
            def run(store, *args, **kwargs):
                if aborted:
                    raise RuntimeError("transaction aborted")
                if refused(*args):
                    aborted.append(True)
                    raise RuntimeError("index row too large")
                return method(store, *args, **kwargs)
            return run

        real = fake_store.FakeWatchStore
        rollback = real.rollback

        def roll_back(store):
            aborted.clear()
            rollback(store)

        for name, replacement in (("add_links", guard(real.add_links, lambda url, links: REFUSED in links)),
                                  ("record_run_error", guard(real.record_run_error)),
                                  ("commit", guard(real.commit)), ("rollback", roll_back)):
            patch = mock.patch.object(real, name, replacement)
            patch.start()
            self.addCleanup(patch.stop)


class Collect(Refusing):
    def feed(self, key, link, html):
        self.routes[f"https://{key}/feed"] = base.rss([{"title": key, "link": link, "date": base.il_y_a(1), "html": html}])

    def test_a_refused_write_does_not_stop_the_next_source(self):
        self.refuse()
        self.feed("bad.test", "https://bad.test/a", linking(REFUSED))
        self.feed("good.test", "https://good.test/a", BODY)
        self.activer(self.source("bad.test"), self.source("good.test"))
        self.collecter()
        self.assertEqual([a["source"] for a in self.store.articles()], ["good.test"])
        runs = self.store.source_runs()
        self.assertIsNotNone(runs["bad.test"]["error"])
        self.assertIsNone(runs["good.test"]["error"])
        self.assertTrue((self.dir / "_rapport_collecte.txt").exists())

    def test_an_over_long_address_never_reaches_the_storage(self):
        self.feed("long.test", "https://long.test/" + "b" * 4000, BODY)
        self.feed("cites.test", "https://cites.test/a", linking(LONG))
        self.activer(self.source("long.test"), self.source("cites.test"))
        self.collecter()
        self.assertEqual([a["url"] for a in self.store.articles()], ["https://cites.test/a"])
        self.assertEqual([link for _, link in self.store.all_links() if len(link) > 2700], [])

    def test_a_refused_page_does_not_stop_the_links_command(self):
        self.refuse()
        store = self.data.open_watch()
        for name in ("a", "b"):
            store.add_article(f"https://blog.test/{name}", "blog.test", name, f"{name}.md", "2026-10-01", True,
                              veille.dt.datetime.now().astimezone())
        store.commit()
        self.routes["https://blog.test/a"] = base.page(BODY, f"<a href='{REFUSED}'>x</a>")
        self.routes["https://blog.test/b"] = base.page(BODY, "<a href='https://other.test/ok'>x</a>")
        self.lancer(veille.cmd_links)
        self.assertEqual(self.store.all_links(), [("https://blog.test/b", "https://other.test/ok")])


if __name__ == "__main__":
    unittest.main()
