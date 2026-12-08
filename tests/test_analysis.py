"""Tests for the on_step hook in main.simulate() and for code/analysis.py."""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import helpers
import main
import analysis

STAGE_KEYS = ["precheck_waiting", "precheck_lane", "security_waiting", "security_lane",
              "gate_area", "desk_line", "jet_bridge", "aisle", "seated", "denied"]


class TestOnStepHook(unittest.TestCase):
    def collect(self, seed):
        steps = []
        def on_step(t, state):
            steps.append((t, {k: list(v) if isinstance(v, list) else v for k, v in state.items()}))
        result = main.simulate(seed, verbose=False, realtime=False, on_step=on_step)
        return result, steps

    def test_hook_is_optional_and_does_not_change_results(self):
        result, _ = self.collect(1)
        self.assertEqual(result, main.simulate(1, verbose=False, realtime=False))

    def test_called_every_step_in_order(self):
        result, steps = self.collect(2)
        times = [t for t, _ in steps]
        self.assertEqual(times, list(range(main.START_TIME + main.STEP, result["finish"] + 1, main.STEP)))

    def test_state_has_every_stage(self):
        _, steps = self.collect(3)
        for key in STAGE_KEYS + ["s2_on", "created", "groups_called"]:
            self.assertIn(key, steps[0][1])

    def test_every_passenger_is_accounted_for_at_every_step(self):
        # Passengers in all stages + not yet arrived == 180 at every step
        _, steps = self.collect(4)
        for t, state in steps:
            in_system = sum(len(state[k]) for k in STAGE_KEYS)
            not_arrived = main.TOTAL_PASSENGERS - state["created"]
            self.assertEqual(in_system + not_arrived, main.TOTAL_PASSENGERS, main.clock(t))

    def test_no_passenger_is_in_two_stages_at_once(self):
        _, steps = self.collect(5)
        for t, state in steps:
            ids = [id(p) for k in STAGE_KEYS for p in state[k]]
            self.assertEqual(len(ids), len(set(ids)), main.clock(t))

    def test_final_state_matches_result(self):
        result, steps = self.collect(6)
        final = steps[-1][1]
        self.assertEqual(len(final["seated"]), result["seated"])
        self.assertEqual(len(final["denied"]) + main.TOTAL_PASSENGERS - final["created"], result["denied"])

    def test_lanes_never_exceed_capacity(self):
        _, steps = self.collect(7)
        for t, state in steps:
            self.assertLessEqual(len(state["security_lane"]), 10)
            self.assertLessEqual(len(state["precheck_lane"]), 5)
            self.assertLessEqual(len(state["aisle"]), 45)


class TestAnalysisHelpers(unittest.TestCase):
    def test_pct(self):
        values = list(range(1, 101))
        self.assertEqual(analysis.pct(values, 0.0), 1)
        self.assertEqual(analysis.pct(values, 0.9), 91)
        self.assertEqual(analysis.pct(values, 1.0), 100)

    def test_stage_times(self):
        # One passenger: arrives at 0, security lane at 60, gate at 300, seated at 900
        seen = {1: {"security_lane": 60, "gate_area": 300, "seated": 900}}
        out = analysis.stage_times(seen, {1: 0})
        self.assertEqual(out["security_lane"], [4.0])   # 60 -> 300 s
        self.assertEqual(out["gate_area"], [10.0])      # 300 -> 900 s
        self.assertEqual(out["total"], [15.0])          # arrival 0 -> seated 900 s

    def test_run_trial_matches_simulate(self):
        result, counts, first_seen, arrival, flags = analysis.run_trial(1)
        self.assertEqual(result, main.simulate(1, verbose=False, realtime=False))
        last = counts[max(counts)]
        self.assertEqual(last["seated"], result["seated"])
        for t, row in counts.items():
            self.assertEqual(sum(row.values()), main.TOTAL_PASSENGERS, main.clock(t))


class TestAnalysisRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.chart = os.path.join(cls.tmp.name, "chart.png")
        buf = io.StringIO()
        with redirect_stdout(buf):
            cls.out = analysis.main_analysis(5, chart_path=cls.chart)
        cls.text = buf.getvalue()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_prints_every_section(self):
        for heading in ["Average number of passengers", "Minutes each passenger spends",
                        "Peak number of people", "Resource utilization", "Key events", "Outcomes"]:
            self.assertIn(heading, self.text)

    def test_chart_is_written(self):
        self.assertTrue(os.path.exists(self.chart))
        self.assertGreater(os.path.getsize(self.chart), 10_000)

    def test_average_counts_add_up_to_all_passengers(self):
        for t, row in self.out["avg_series"].items():
            self.assertAlmostEqual(sum(row.values()), main.TOTAL_PASSENGERS, places=6, msg=main.clock(t))

    def test_utilization_is_a_fraction(self):
        for name, value in self.out["utilization"].items():
            self.assertTrue(0 <= value <= 1, name)

    def test_stage_times_are_not_negative(self):
        for stage, vals in self.out["stage_times"].items():
            self.assertTrue(all(v >= 0 for v in vals), stage)

    def test_security_is_busier_than_precheck(self):
        # The bottleneck finding: general security runs far hotter than precheck
        u = self.out["utilization"]
        self.assertGreater(u["Security lane busy"], u["Precheck lane busy"])



class TestTwoLaneAnalysis(unittest.TestCase):
    def test_run_trial_uses_given_simulation(self):
        import main_two_security
        result_one = analysis.run_trial(1)[0]
        result_two = analysis.run_trial(1, main_two_security)[0]
        self.assertEqual(result_one, main.simulate(1, verbose=False, realtime=False))
        self.assertEqual(result_two, main_two_security.simulate(1, verbose=False, realtime=False))

    def test_two_lane_analysis_has_short_security_line(self):
        import main_two_security
        with redirect_stdout(io.StringIO()):
            one = analysis.main_analysis(5)
            two = analysis.main_analysis(5, sim=main_two_security)
        peak = lambda r: max(c["security_waiting"] + c["security_lane"] for c in r["avg_series"].values())
        self.assertLess(peak(two), peak(one) / 3)
        self.assertGreater(sum(r["seated"] for r in two["results"]), sum(r["seated"] for r in one["results"]))

    def test_chart_title_names_the_system(self):
        import main_two_security
        from unittest import mock
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            path = os.path.join(d, "chart.png")
            with mock.patch("matplotlib.axes.Axes.set_title") as set_title:
                analysis.main_analysis(2, chart_path=path, sim=main_two_security, system_label="Two security lanes")
            self.assertTrue(os.path.exists(path))
            titles = [c.args[0] for c in set_title.call_args_list]
            self.assertTrue(any(t.startswith("Two security lanes:") for t in titles), titles)


if __name__ == "__main__":
    unittest.main()
