"""Audit R-912, watch inputs: I-2 header, I-3 local addresses, I-4 unbounded answer, I-8 date in a path, I-9 nested archive.
Invented data, fake server, no network. The size bound of I-4 is an assumption: a body of 64 MiB is not an article.

    bash tests/run_all.sh watch_lab
"""
import sys
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from unittest import mock

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "watch_lab"))
sys.path.insert(0, str(ROOT / "tools"))
import test_watch_lab as base  # noqa: E402
import pmzilla_lab_library as library  # noqa: E402

veille = base.veille
PUBLIC = "http://93.184.216.34/post"


class Header(unittest.TestCase):
    def test_a_line_break_in_a_field_writes_no_header_field(self):
        text = veille.article_markdown("Title\n---\nx", "https://blog.test/a", {"key": "blog.test", "name": "Blog"},
                                       "A\nurl: https://evil.test\nsource: evil.test", "2026-10-01", "body", True)
        meta = library.read_meta(text)
        self.assertEqual((meta.get("url"), meta.get("source"), meta.get("published")), ("https://blog.test/a", "blog.test", "2026-10-01"))


class Requests(unittest.TestCase):
    def fetch(self, answer):
        seen = []

        def handle(request):
            seen.append(request.url.host)
            return answer(request)

        real = httpx.Client
        with mock.patch.object(veille.httpx, "Client", lambda *a, **k: real(*a, **{**k, "transport": httpx.MockTransport(handle)})):
            with veille.client() as http:
                return veille.fetch_html(http, PUBLIC), seen

    def test_a_redirect_to_a_local_address_is_not_followed(self):
        for target in ("http://127.0.0.1:8080/secret", "http://192.168.1.1/admin"):
            with self.subTest(target=target):
                text, seen = self.fetch(lambda r: httpx.Response(302, headers={"location": target}) if r.url.host == "93.184.216.34" else httpx.Response(200, text="local"))
                self.assertEqual(text, "")
                self.assertEqual(seen, ["93.184.216.34"])

    def test_an_oversized_answer_is_not_taken(self):
        text, _ = self.fetch(lambda r: httpx.Response(200, content=b"a" * (64 * 1024 * 1024)))
        self.assertEqual(len(text), 0)


class Exports(base.Base):
    def test_a_date_of_the_export_never_leaves_the_folder(self):
        body = "<p>" + "Invented paragraph about flow and discovery. " * 40 + "</p>"
        post = ("<html><head><title>Mine</title></head><body><article><section data-field='body'>" + body
                + "</section><footer><time class='dt-published' datetime='../../out'></time></footer></article></body></html>")
        archive = self.tmp / "medium.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("posts/2025-03-04_Mine-abc.html", post)
        try:
            self.lancer(veille.cmd_import_medium, export=str(archive), source="medium.com/@me", collection=base.OWN, author="An author", min_chars=100)
        except (OSError, SystemExit):
            pass
        folders = {f.parent.name for f in self.tmp.rglob("*.md")}
        self.assertLessEqual(folders, {base.OWN})

    def test_a_nested_archive_overwrites_no_file_of_the_export_folder(self):
        inner = BytesIO()
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("a.json", "{}")
        outer = self.tmp / "export.zip"
        with zipfile.ZipFile(outer, "w") as z:
            z.writestr("nested.zip", inner.getvalue())
        kept = self.tmp / "_tmp_nested.zip"
        kept.write_bytes(b"mine")
        list(veille.json_documents(outer))
        self.assertTrue(kept.exists(), "a file of the export folder was removed")
        self.assertEqual(kept.read_bytes(), b"mine")


if __name__ == "__main__":
    unittest.main()
