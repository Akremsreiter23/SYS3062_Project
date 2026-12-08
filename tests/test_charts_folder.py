"""Rule 5: all charts and diagrams are saved in the project's charts/ folder, never in code/."""
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock

import helpers  # noqa: F401  (puts code/ on sys.path)
import analysis
import architecture_diagram
import main
import main_two_security
import security_tables

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CHARTS = os.path.join(ROOT, "charts")
CODE = os.path.join(ROOT, "code")


class TestChartsFolder(unittest.TestCase):
    def test_every_script_points_at_charts(self):
        for module in (analysis, architecture_diagram, security_tables):
            self.assertEqual(os.path.abspath(module.CHARTS_DIR), CHARTS, module.__name__)

    def test_default_paths_are_in_charts(self):
        for path in (analysis.default_chart_path(), analysis.default_chart_path(two_lanes=True),
                     architecture_diagram.DEFAULT_PATH):
            self.assertEqual(os.path.dirname(os.path.abspath(path)), CHARTS)

    def test_summary_pngs_default_to_charts(self):
        # check where the default export writes without overwriting the real charts
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(security_tables, "save_summary_png", side_effect=lambda *a, **k: a[2]), \
                mock.patch.object(security_tables, "save_comparison_png", side_effect=lambda *a, **k: a[2]):
            stats = {k: (1.0, 0.0) for _, k, _ in security_tables.OVERALL_ROWS}
            paths = security_tables.export_summary_pngs(stats, stats, 1)
            for path in paths.values():
                self.assertEqual(os.path.dirname(os.path.abspath(path)), CHARTS)

    def test_makers_create_missing_folder(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "new_charts", "arch.png")
            architecture_diagram.make_diagram(target)
            self.assertTrue(os.path.exists(target))
            target = os.path.join(d, "other", "stage.png")
            with redirect_stdout(StringIO()):
                analysis.main_analysis(1, chart_path=target)
            self.assertTrue(os.path.exists(target))

    def test_no_images_left_in_code_folder(self):
        images = [f for f in os.listdir(CODE) if f.lower().endswith((".png", ".jpg", ".jpeg", ".svg", ".pdf"))]
        self.assertEqual(images, [], "charts belong in charts/, not code/")


if __name__ == "__main__":
    unittest.main()
