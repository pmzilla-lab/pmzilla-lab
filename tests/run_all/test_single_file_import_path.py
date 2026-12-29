"""
A python test file run alone (&lt;suite&gt;--&lt;file&gt;, change test-strategy-run-db-suites) finds the modules of tools/, as it does inside its whole suite, where
another file puts tools/ on the import path first.

    python3 -m unittest discover -s tests/run_all -p 'test_single_file_import_path.py' -v
"""
import unittest

from aide_avant_poussee import DepotFaux


class SingleFileImportPath(DepotFaux):
    def test_file_alone_imports_a_tools_module(self):
        self.ecrire("tools/helper_of_tools.py", "VALUE = 1\n")
        self.ecrire("tests/sample/test_alone.py", "import unittest\nimport helper_of_tools\n\n\nclass T(unittest.TestCase):\n"
                                                  "    def test_value(self):\n        self.assertEqual(helper_of_tools.VALUE, 1)\n")
        result = self.lancer("sample--test_alone", session=None, DBTEST_PORT="55432", RUN_ALL_ROOT=str(self.racine))
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
