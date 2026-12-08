"""Tests for code/security_tables.py (one vs two security lane comparison tables)."""
import io
import math
import re
import unittest
from contextlib import redirect_stdout

import helpers  # noqa: F401  (puts code/ on sys.path)
import main
import main_two_security
import security_tables as st

SEEDS = range(1, 11)


class TestRunSeed(unittest.TestCase):
    def test_counts_match_simulation_result(self):
        # Everyone seen at security is either through or denied in line; late arrivals make up the rest
        for module in (main, main_two_security):
            for seed in (1, 2, 3):
                run = st.run_seed(module, seed)
                res = run["result"]
                in_line = sum(1 for p in run["passengers"] if not p["cleared"])
                late = main.TOTAL_PASSENGERS - len(run["passengers"])
                self.assertEqual(in_line + late, res["denied"])
                self.assertEqual(main.TOTAL_PASSENGERS - res["denied"], res["seated"])

    def test_waits_are_positive_and_only_for_cleared(self):
        run = st.run_seed(main, 4)
        for p in run["passengers"]:
            if p["cleared"]:
                self.assertGreater(p["wait"], 0)
            else:
                self.assertIsNone(p["wait"])

    def test_windows_in_range(self):
        run = st.run_seed(main, 5)
        for p in run["passengers"]:
            self.assertTrue(0 <= p["window"] < st.NUM_WINDOWS)

    def test_does_not_change_simulation(self):
        run = st.run_seed(main, 6)
        self.assertEqual(run["result"], main.simulate(6, verbose=False, realtime=False))


class TestWindowStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.one = st.window_stats(main, SEEDS)
        cls.two = st.window_stats(main_two_security, SEEDS)

    def test_shape(self):
        for stats in (self.one, self.two):
            self.assertEqual(len(stats["rows"]), st.NUM_WINDOWS)
            self.assertEqual(stats["trials"], len(SEEDS))
            self.assertIsNone(stats["rows"][-1]["line_at_end"])  # last window ends at the cutoff

    def test_totals_add_up(self):
        for stats in (self.one, self.two):
            arrivals = sum(r["arrivals"] for r in stats["rows"])
            self.assertAlmostEqual(arrivals + stats["denied_late"], main.TOTAL_PASSENGERS)
            self.assertAlmostEqual(sum(r["denied_in_line"] for r in stats["rows"]), stats["denied_in_line"])
            self.assertAlmostEqual(stats["seated"] + stats["denied"], main.TOTAL_PASSENGERS)

    def test_same_arrivals_in_both_systems(self):
        # Same seeds -> same passengers, so late arrivals are identical
        self.assertAlmostEqual(self.one["denied_late"], self.two["denied_late"])

    def test_one_lane_line_grows(self):
        lines = [r["line_at_end"] for r in self.one["rows"][:-1]]
        self.assertGreater(lines[-1], lines[0] + 15)

    def test_two_lanes_line_stays_short(self):
        for r in self.two["rows"][:-1]:
            self.assertLess(r["line_at_end"], 5)

    def test_two_lanes_cut_wait_and_denials(self):
        for r1, r2 in zip(self.one["rows"], self.two["rows"]):
            self.assertLessEqual(r2["general_wait"], r1["general_wait"])
        self.assertLess(self.two["denied_in_line"], self.one["denied_in_line"] / 5)
        self.assertGreater(self.two["seated"], self.one["seated"])

    def test_precheck_wait_unaffected(self):
        # Precheck is the same lane in both files: wait ~ mean screening time + step resolution
        for stats in (self.one, self.two):
            waits = [r["precheck_wait"] for r in stats["rows"] if not math.isnan(r["precheck_wait"])]
            self.assertLess(max(waits), 3)


class TestFormatTable(unittest.TestCase):
    def test_table_text(self):
        stats = st.window_stats(main, range(1, 3))
        text = st.format_table("Title", stats)
        self.assertIn("Title", text)
        self.assertIn("07:00-07:30", text)
        self.assertIn("(cutoff)", text)
        self.assertIn("Total per trial", text)
        self.assertEqual(len(re.findall(r"\n\| \d\d:\d\d-\d\d:\d\d \|", text)), st.NUM_WINDOWS)  # one row per window

    def test_main_tables_prints_both(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            st.main_tables(2)
        out = buf.getvalue()
        self.assertIn("Table 1", out)
        self.assertIn("Table 2", out)



class TestSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.one = st.summary_stats(main, SEEDS)
        cls.two = st.summary_stats(main_two_security, SEEDS)

    def mean(self, stats, key):
        return stats[key][0]

    def test_every_row_has_mean_and_sd(self):
        for stats in (self.one, self.two):
            for _, key, _ in st.SUMMARY_ROWS:
                mean, sd = stats[key]
                self.assertFalse(math.isnan(mean), key)
                self.assertGreaterEqual(sd, 0)

    def test_outcomes_add_up(self):
        for stats in (self.one, self.two):
            self.assertAlmostEqual(self.mean(stats, "seated") + self.mean(stats, "denied"), main.TOTAL_PASSENGERS)
            self.assertAlmostEqual(self.mean(stats, "denied_in_line") + self.mean(stats, "denied_late"),
                                   self.mean(stats, "denied"))

    def test_matches_simulation_results(self):
        seated = [main.simulate(s, verbose=False, realtime=False)["seated"] for s in SEEDS]
        self.assertAlmostEqual(self.mean(self.one, "seated"), sum(seated) / len(seated))

    def test_one_lane_overloaded(self):
        # arrival rate 0.64/min > capacity 0.5/min -> lane almost always busy, long waits
        self.assertGreater(self.mean(self.one, "busy_pct"), 90)
        self.assertGreater(self.mean(self.one, "gen_wait"), 15)

    def test_two_lanes_near_expected_utilization(self):
        # each lane gets about 0.32/min against 0.5/min capacity -> about 64% busy
        self.assertTrue(45 < self.mean(self.two, "busy_pct") < 75)
        self.assertLess(self.mean(self.two, "gen_wait"), 6)
        self.assertLess(self.mean(self.two, "peak_line"), self.mean(self.one, "peak_line"))

    def test_last_seated_after_boarding_starts(self):
        for stats in (self.one, self.two):
            self.assertGreater(self.mean(stats, "last_seated"), main.BOARDING_START)

    def test_overall_rows_have_values(self):
        for stats in (self.one, self.two):
            for _, key, _ in st.OVERALL_ROWS:
                self.assertFalse(math.isnan(stats[key][0]), key)

    def test_overall_outcomes_add_up(self):
        for stats in (self.one, self.two):
            self.assertEqual(self.mean(stats, "booked"), main.TOTAL_PASSENGERS)
            # booked = arrived in time + arrived too late
            self.assertAlmostEqual(self.mean(stats, "arrived_in_time") + self.mean(stats, "denied_late"),
                                   main.TOTAL_PASSENGERS)
            # everyone who arrived in time either boarded or was stuck in security
            self.assertAlmostEqual(self.mean(stats, "arrived_in_time"),
                                   self.mean(stats, "seated") + self.mean(stats, "denied_in_line"))
            self.assertAlmostEqual(self.mean(stats, "boarded_pct"),
                                   100 * self.mean(stats, "seated") / main.TOTAL_PASSENGERS)

    def test_on_time_boarding_rate(self):
        # one lane: a big share of on-time passengers miss the flight; two lanes: almost nobody does
        self.assertLess(self.mean(self.one, "boarded_on_time_pct"), 90)
        self.assertGreater(self.mean(self.two, "boarded_on_time_pct"), 97)
        self.assertAlmostEqual(self.mean(self.one, "arrived_in_time"), self.mean(self.two, "arrived_in_time"))

    def test_format_overall_summary(self):
        text = st.format_summary(self.one, self.two, len(SEEDS), rows=st.OVERALL_ROWS)
        self.assertIn("Arrived at the airport in time", text)
        self.assertEqual(text.count("\n| ") - 1, len(st.OVERALL_ROWS))

    def test_format_summary(self):
        text = st.format_summary(self.one, self.two, len(SEEDS))
        self.assertIn("One security lane", text)
        self.assertIn("Two security lanes", text)
        self.assertEqual(text.count("\n| ") - 1, len(st.SUMMARY_ROWS))  # header + one row per metric
        self.assertIn("±", text)



class TestSummaryPng(unittest.TestCase):
    def test_export_writes_two_slide_pngs(self):
        import os
        import tempfile
        one = st.summary_stats(main, range(1, 3))
        two = st.summary_stats(main_two_security, range(1, 3))
        with tempfile.TemporaryDirectory() as d:
            paths = st.export_summary_pngs(one, two, 2, out_dir=d)
            self.assertEqual(set(paths), {"one", "comparison"})
            for path in paths.values():
                with open(path, "rb") as f:
                    data = f.read()
                self.assertTrue(data.startswith(b"\x89PNG"))
                # 16:9 at 200 dpi -> 2400 x 1350 pixels (width/height in the IHDR chunk)
                width = int.from_bytes(data[16:20], "big")
                height = int.from_bytes(data[20:24], "big")
                self.assertEqual((width, height), (2400, 1350))
            self.assertNotEqual(os.path.basename(paths["one"]), os.path.basename(paths["comparison"]))



class TestComparisonChange(unittest.TestCase):
    def stats(self, **values):
        return {k: (v, 0.0) for k, v in values.items()}

    def test_more_seated_is_good(self):
        text, color = st._change(self.stats(seated=136.1), self.stats(seated=167.1), "seated", "num")
        self.assertEqual(text, "+31.0")
        self.assertEqual(color, st.GOOD)

    def test_fewer_denied_is_good(self):
        text, color = st._change(self.stats(denied=43.9), self.stats(denied=12.9), "denied", "num")
        self.assertEqual(text, "\u221231.0")
        self.assertEqual(color, st.GOOD)

    def test_later_finish_is_bad_and_in_minutes(self):
        t = main.BOARDING_START
        text, color = st._change(self.stats(last_seated=t), self.stats(last_seated=t + 120), "last_seated", "clock")
        self.assertEqual(text, "+2.0 min")
        self.assertEqual(color, st.BAD)

    def test_percent_points_and_no_change(self):
        text, _ = st._change(self.stats(boarded_pct=75.6), self.stats(boarded_pct=92.8), "boarded_pct", "num")
        self.assertEqual(text, "+17.2 pts")
        text, color = st._change(self.stats(denied_late=11.8), self.stats(denied_late=11.8), "denied_late", "num")
        self.assertEqual((text, color), ("no change", st.NEUTRAL))


if __name__ == "__main__":
    unittest.main()
