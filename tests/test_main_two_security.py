"""Tests for main_two_security.py: the two-lane general security variant.

Checks it uses the same environment as main.py, that the shared line feeds the
shorter lane, that both lanes run at the 2-minute rate, that every passenger is
accounted for, and that the second lane statistically reduces denials."""
import random
import statistics
import unittest
from unittest import mock

import helpers
import main
import main_two_security as two
from security import security

SHARED_SETTINGS = [
    "START_TIME", "STEP", "REAL_SECOND_PER_MINUTE", "TOTAL_PASSENGERS",
    "ARRIVAL_RATE", "PRECHECK_CHANCE",
    "BOARDING_START", "BOARDING_CUTOFF", "NUM_GROUPS", "NEXT_GROUP_THRESHOLD",
    "GROUP_CALL_INTERVAL", "PRECHECK_TIME", "PRECHECK_SD", "SECURITY_TIME", "SECURITY_SD",
    "SUMMARY_INTERVAL",
]
STAGE_KEYS = ["precheck_waiting", "precheck_lane", "security_waiting", "security_lane",
              "gate_area", "desk_line", "jet_bridge", "aisle", "seated", "denied"]


def run_quiet(module, seed, **kw):
    return module.simulate(seed, verbose=False, realtime=False, **kw)


def collect(seed):
    steps = []
    def on_step(t, state):
        steps.append((t, {k: (list(v) if isinstance(v, list) else v) for k, v in state.items()}))
    result = run_quiet(two, seed, on_step=on_step)
    return result, steps


# ---------------------------------------------------------------- unit tests

class TestSameEnvironment(unittest.TestCase):
    def test_settings_match_main(self):
        # If someone edits a setting in main.py, the variant must be updated too
        for name in SHARED_SETTINGS:
            self.assertEqual(getattr(two, name), getattr(main, name), name)

    def test_has_two_lanes(self):
        self.assertEqual(two.NUM_SECURITY_LANES, 2)

    def test_same_arrivals_as_main(self):
        random.seed(9)
        a = main.generate_arrival_times()
        random.seed(9)
        b = two.generate_arrival_times()
        self.assertEqual(a, b)


class TestFillShortestLane(unittest.TestCase):
    def test_splits_evenly_between_lanes(self):
        lanes = [security(), security()]
        waiting = [helpers.fake_passenger(i, 1) for i in range(6)]
        two.fill_shortest_lane(waiting, lanes)
        self.assertEqual([len(l.queue) for l in lanes], [3, 3])
        self.assertEqual(waiting, [])

    def test_fills_the_shorter_lane_first(self):
        lanes = [security(), security()]
        for i in range(4):
            lanes[0].add_passenger(helpers.fake_passenger(i, 1))
        waiting = [helpers.fake_passenger(10 + i, 1) for i in range(3)]
        two.fill_shortest_lane(waiting, lanes)
        self.assertEqual([len(l.queue) for l in lanes], [4, 3])

    def test_stops_when_both_lanes_are_full(self):
        lanes = [security(), security()]
        waiting = [helpers.fake_passenger(i, 1) for i in range(25)]
        two.fill_shortest_lane(waiting, lanes)
        self.assertEqual([len(l.queue) for l in lanes], [10, 10])
        self.assertEqual(len(waiting), 5)

    def test_keeps_first_come_first_served(self):
        lanes = [security(), security()]
        people = [helpers.fake_passenger(i, 1) for i in range(4)]
        waiting = list(people)
        two.fill_shortest_lane(waiting, lanes)
        # 0 -> lane 1, 1 -> lane 2, 2 -> lane 1, 3 -> lane 2
        self.assertEqual(lanes[0].queue, [people[0], people[2]])
        self.assertEqual(lanes[1].queue, [people[1], people[3]])


# --------------------------------------------------------- integration tests

class TestTwoLaneSimulation(unittest.TestCase):
    def test_every_passenger_is_seated_or_denied(self):
        for seed in range(1, 11):
            r = run_quiet(two, seed)
            self.assertEqual(r["seated"] + r["denied"], two.TOTAL_PASSENGERS, f"seed {seed}")

    def test_same_seed_gives_same_result(self):
        self.assertEqual(run_quiet(two, 3), run_quiet(two, 3))

    def test_every_passenger_accounted_for_each_step(self):
        _, steps = collect(4)
        for t, state in steps:
            total = sum(len(state[k]) for k in STAGE_KEYS)
            self.assertEqual(total + two.TOTAL_PASSENGERS - state["created"],
                             two.TOTAL_PASSENGERS, two.clock(t))
            ids = [id(p) for k in STAGE_KEYS for p in state[k]]
            self.assertEqual(len(ids), len(set(ids)), f"duplicate at {two.clock(t)}")

    def test_each_lane_holds_at_most_10(self):
        _, steps = collect(5)
        for t, state in steps:
            self.assertEqual(len(state["security_lanes"]), 2)
            for lane in state["security_lanes"]:
                self.assertLessEqual(len(lane), 10, two.clock(t))
            self.assertEqual(len(state["security_lane"]), sum(map(len, state["security_lanes"])))

    def test_lanes_stay_balanced(self):
        # People join the shorter lane; with random screening times the lanes can
        # drift apart briefly, but never by much
        _, steps = collect(6)
        diffs = []
        for t, state in steps:
            a, b = map(len, state["security_lanes"])
            diffs.append(abs(a - b))
            self.assertLessEqual(abs(a - b), 3, two.clock(t))
        self.assertLess(statistics.mean(diffs), 1.0)

    def test_both_lanes_share_the_work(self):
        served = []
        real_serve = security.serve
        def counting_serve(lane, now, step, draw):
            out = real_serve(lane, now, step, draw)
            lane.__dict__.setdefault("n_served", 0)
            lane.n_served += len(out)
            if lane not in served:
                served.append(lane)
            return out
        with mock.patch.object(security, "serve", counting_serve):
            run_quiet(two, 1)
        self.assertEqual(len(served), 2)
        a, b = (lane.n_served for lane in served)
        self.assertGreater(min(a, b), 20)
        self.assertLess(abs(a - b), 0.15 * (a + b))

    def test_cutoff_clears_both_lanes(self):
        _, steps = collect(7)
        after = [s for t, s in steps if t >= two.BOARDING_CUTOFF]
        for state in after:
            self.assertEqual(state["security_lane"], [])
            self.assertEqual(state["security_waiting"], [])

    def test_verbose_summary_shows_both_lanes(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            two.simulate(1, verbose=True, realtime=False)
        self.assertIn("in lanes:", buf.getvalue())

    def test_main_runs_in_parallel(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with mock.patch.object(two, "SEEDS", [1, 2]), redirect_stdout(buf):
            two.main()
        self.assertIn("Average of 2 trials", buf.getvalue())


class TestSecondLaneImprovesOutcomes(unittest.TestCase):
    """Compare the two versions on the same 30 seeds (same arrivals in both)."""
    SEEDS = range(1, 31)

    @classmethod
    def setUpClass(cls):
        cls.one = [run_quiet(main, s) for s in cls.SEEDS]
        cls.two = [run_quiet(two, s) for s in cls.SEEDS]

    def test_never_worse_on_the_same_seed(self):
        for a, b in zip(self.one, self.two):
            self.assertLessEqual(b["denied"], a["denied"], f"seed {a['seed']}")

    def test_mean_denials_drop_significantly(self):
        d1 = [r["denied"] for r in self.one]
        d2 = [r["denied"] for r in self.two]
        diffs = [a - b for a, b in zip(d1, d2)]
        mean_diff = statistics.mean(diffs)
        se = statistics.stdev(diffs) / len(diffs) ** 0.5
        # Paired comparison: improvement should be far more than noise (t > 4)
        self.assertGreater(mean_diff / se, 4, f"mean drop {mean_diff:.1f}, se {se:.2f}")

    @staticmethod
    def denial_parts(module, seed):
        """(denied while still in line at the cutoff, never arrived before the cutoff)"""
        last = {}
        def on_step(t, s):
            last["line"] = len(s["denied"])
            last["late"] = module.TOTAL_PASSENGERS - s["created"]
        run_quiet(module, seed, on_step=on_step)
        return last["line"], last["late"]

    def test_in_line_denials_mean_and_variance_drop(self):
        # The second lane removes the security backlog: people denied while
        # still in line should drop in both mean and variance.
        one = [self.denial_parts(main, s)[0] for s in self.SEEDS]
        two_ = [self.denial_parts(two, s)[0] for s in self.SEEDS]
        self.assertLess(statistics.mean(two_), statistics.mean(one) / 5)
        self.assertLess(statistics.variance(two_), statistics.variance(one) / 5)

    def test_late_arrivals_are_unchanged(self):
        # Security can't affect who arrives after the cutoff: identical on every seed.
        # (This part is what remains of the denials with two lanes, and it is why
        #  total denials vary more between runs once the security backlog is gone.)
        for s in self.SEEDS:
            self.assertEqual(self.denial_parts(main, s)[1], self.denial_parts(two, s)[1], f"seed {s}")


if __name__ == "__main__":
    unittest.main()
