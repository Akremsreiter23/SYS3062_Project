"""Tests for code/tests_table.py (table of how many tests each test file has)."""
import os
import tempfile
import unittest

import helpers  # noqa: F401  (puts code/ on sys.path)
import tests.tests_table as tt

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS_DIR)


class TestTestsTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counts = tt.count_tests()
        cls.rows = tt.table_rows(cls.counts)

    def test_total_matches_unittest_discover(self):
        total = unittest.TestLoader().discover(TESTS_DIR, top_level_dir=TESTS_DIR).countTestCases()
        self.assertEqual(sum(self.counts.values()), total)
        self.assertEqual(sum(r[3] for r in self.rows), total)

    def test_every_test_file_has_a_description(self):
        # a new test file should be added to TEST_FILES so it gets a layer and description
        listed = {f for _, f, _ in tt.TEST_FILES}
        for name in self.counts:
            self.assertIn(name, listed, f"{name} is missing from tests_table.TEST_FILES")

    def test_listed_files_exist(self):
        for _, f, _ in tt.TEST_FILES:
            self.assertTrue(os.path.exists(os.path.join(TESTS_DIR, f)), f)

    def test_unlisted_file_goes_under_other(self):
        rows = tt.table_rows({"test_new_thing.py": 4, "test_main.py": 42})
        self.assertIn(("Other", "test_new_thing.py", "", 4), rows)

    def test_markdown_table(self):
        text = tt.format_table(self.rows)
        self.assertIn("| Layer | Test file | What it tests | Tests |", text)
        self.assertIn(f"**{sum(self.counts.values())}**", text)

    def test_png_saved_in_charts_by_default(self):
        self.assertEqual(os.path.dirname(tt.DEFAULT_PATH), os.path.join(ROOT, "charts"))
        with tempfile.TemporaryDirectory() as d:
            path = tt.save_png(self.rows, os.path.join(d, "sub", "counts.png"))
            with open(path, "rb") as f:
                data = f.read()
            self.assertTrue(data.startswith(b"\x89PNG"))
            self.assertEqual((int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")), (2400, 1350))


if __name__ == "__main__":
    unittest.main()
