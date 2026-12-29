"""Unit test of decoded_text: a UTF-16 file with its byte order mark is searched.

    bash tests/run_all.sh identifiants_personnels
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import identifiants_personnels as ids  # noqa: E402


class DecodedText(unittest.TestCase):
    def test_utf16_with_a_byte_order_mark_is_read(self):
        self.assertEqual(ids.decoded_text("zz-testperson".encode("utf-16")), "zz-testperson")

    def test_nul_without_a_mark_is_still_read(self):
        self.assertIn("zz-testperson", ids.decoded_text(b"a\0 zz-testperson") or "")


if __name__ == "__main__":
    unittest.main()
