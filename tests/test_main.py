"""Unit and integration tests for main.py.

Unit tests cover clock() and fill_lane(). Integration tests run the full
simulate() pipeline and check conservation of passengers, determinism, and that
the arrival times and precheck share have the expected mean and variance."""
import io
import random
import statistics
import unittest
from contextlib import redirect_stdout
from unittest import mock

import helpers
import main
from passenger import passenger as RealPassenger
from security import security
from precheck import precheck
from servicedesk import servicedesk
from airplane import airplane

# Model specification. These are written out here on purpose (not read from main)
# so the tests fail if the code's parameters drift away from the spec.
SPEC_PRECHECK_CHANCE = 0.2
SPEC_POISSON_MEAN_GAP = 75     # seconds between arrivals (rate 1/75 per second)
SPEC_PRECHECK_TIME = 60        # mean seconds per precheck passenger (lognormal)
SPEC_PRECHECK_SD = 30
SPEC_SECURITY_TIME = 120       # mean seconds per general security passenger (lognormal)
SPEC_SECURITY_SD = 60


# ---------------------------------------------------------------- unit tests

class TestClock(unittest.TestCase):
    def test_formats_hours_minutes_seconds(self):
        self.assertEqual(main.clock(0), "00:00:00")
        self.assertEqual(main.clock(main.START_TIME), "07:00:00")
        self.assertEqual(main.clock(main.BOARDING_START), "10:00:00")
        self.assertEqual(main.clock(main.BOARDING_CUTOFF), "10:30:00")
        self.assertEqual(main.clock(36000 + 3 * 60 + 7), "10:03:07")

    def test_truncates_fractional_seconds(self):
        self.assertEqual(main.clock(36000.9), "10:00:00")


class TestFillLane(unittest.TestCase):
    def test_fills_until_lane_is_full(self):
        waiting = [helpers.fake_passenger(i, 1) for i in range(12)]
        lane = security()
        main.fill_lane(waiting, lane)
        self.assertEqual(len(lane.queue), 10)
        self.assertEqual(len(waiting), 2)

    def test_keeps_order(self):
        waiting = [helpers.fake_passenger(i, 1) for i in range(3)]
        expected = list(waiting)
        lane = precheck()
        main.fill_lane(waiting, lane)
        self.assertEqual(lane.queue, expected)
        self.assertEqual(waiting, [])

    def test_does_nothing_when_lane_is_full(self):
        lane = precheck()
        for i in range(5):
            lane.add_passenger(helpers.fake_passenger(i, 1))
        waiting = [helpers.fake_passenger(9, 1)]
        main.fill_lane(waiting, lane)
        self.assertEqual(len(waiting), 1)


class TestConfig(unittest.TestCase):
    def test_timeline_is_in_order(self):
        self.assertLess(main.START_TIME, main.BOARDING_START)
        self.assertLess(main.BOARDING_START, main.BOARDING_CUTOFF)

    def test_step_is_a_multiple_of_the_aisle_move_time(self):
        self.assertEqual(main.STEP % airplane.MOVE_TIME, 0)


# --------------------------------------------------------- integration tests

def run_quiet(seed):
    return main.simulate(seed, verbose=False, realtime=False)


def run_recording(seed):
    """Run simulate() while recording every passenger it creates."""
    created = []

    class RecordingPassenger(RealPassenger):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            created.append(self)

    with mock.patch.object(main, "passenger", RecordingPassenger):
        result = run_quiet(seed)
    return result, created


class TestSimulateIntegration(unittest.TestCase):
    SEEDS = range(1, 11)

    def test_result_has_expected_keys(self):
        r = run_quiet(1)
        self.assertEqual(set(r), {"seed", "seated", "denied", "finish"})
        self.assertEqual(r["seed"], 1)

    def test_every_passenger_is_seated_or_denied(self):
        for seed in self.SEEDS:
            r = run_quiet(seed)
            self.assertEqual(r["seated"] + r["denied"], main.TOTAL_PASSENGERS, f"seed {seed}")
            self.assertGreaterEqual(r["seated"], 0)
            self.assertGreaterEqual(r["denied"], 0)

    def test_same_seed_gives_same_result(self):
        self.assertEqual(run_quiet(3), run_quiet(3))

    def test_different_seeds_give_different_runs(self):
        results = {tuple(sorted(run_quiet(s).items()))[1:] for s in self.SEEDS}  # drop seed key
        self.assertGreater(len(results), 1)

    def test_finishes_after_boarding_starts_and_on_a_step(self):
        for seed in self.SEEDS:
            r = run_quiet(seed)
            self.assertGreater(r["finish"], main.BOARDING_START)
            self.assertEqual((r["finish"] - main.START_TIME) % main.STEP, 0)

    def test_seated_passengers_have_unique_seats(self):
        _, people = run_recording(4)
        seats = [p.seat_row for p in people]
        self.assertEqual(len(seats), len(set(seats)))

    def test_passengers_created_in_arrival_order(self):
        _, people = run_recording(5)
        times = [p.arrival_time for p in people]
        self.assertEqual(times, sorted(times))
        self.assertEqual([p.index for p in people], list(range(1, len(people) + 1)))

    def test_nobody_arrives_before_the_simulation_starts(self):
        _, people = run_recording(6)
        self.assertTrue(all(p.arrival_time >= main.START_TIME for p in people))

    def test_realtime_false_never_sleeps(self):
        with mock.patch.object(main.time, "sleep", side_effect=AssertionError("slept")):
            run_quiet(1)

    def test_quiet_run_prints_nothing(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            run_quiet(1)
        self.assertEqual(buf.getvalue(), "")

    def test_verbose_run_prints_status_and_final_summary(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            main.simulate(1, verbose=True, realtime=False)
        out = buf.getvalue()
        self.assertIn("===== Status", out)
        self.assertIn("===== Final", out)

    def test_run_one_matches_simulate(self):
        self.assertEqual(main.run_one(2), run_quiet(2))

    def test_main_runs_trials_in_parallel_and_prints_average(self):
        buf = io.StringIO()
        with mock.patch.object(main, "SEEDS", [1, 2]), redirect_stdout(buf):
            main.main()
        out = buf.getvalue()
        self.assertIn("Seed 1:", out)
        self.assertIn("Seed 2:", out)
        self.assertIn("Average of 2 trials", out)

    def test_late_cutoff_denies_people(self):
        # With boarding closing at 8:00, most passengers can't make it
        with mock.patch.object(main, "BOARDING_CUTOFF", 8 * 3600):
            r = run_quiet(1)
        self.assertGreater(r["denied"], 0)
        self.assertEqual(r["seated"] + r["denied"], main.TOTAL_PASSENGERS)


class TestLognormalScreening(unittest.TestCase):
    """Screening times are lognormal: precheck mean 60s / SD 30s,
    security mean 120s / SD 60s."""

    def test_constants_match_spec(self):
        self.assertEqual(main.PRECHECK_TIME, SPEC_PRECHECK_TIME)
        self.assertEqual(main.PRECHECK_SD, SPEC_PRECHECK_SD)
        self.assertEqual(main.SECURITY_TIME, SPEC_SECURITY_TIME)
        self.assertEqual(main.SECURITY_SD, SPEC_SECURITY_SD)

    def draws(self, mean, sd, n=20000, seed=1):
        rng = random.Random(seed)
        return [main.lognormal_time(mean, sd, rng) for _ in range(n)]

    def test_precheck_mean_and_variance(self):
        x = self.draws(SPEC_PRECHECK_TIME, SPEC_PRECHECK_SD)
        helpers.assert_mean_var(self, x, SPEC_PRECHECK_TIME, SPEC_PRECHECK_SD ** 2,
                                mean_tol=1.0, var_tol=0.12 * SPEC_PRECHECK_SD ** 2,
                                label="precheck time (s)")

    def test_security_mean_and_variance(self):
        x = self.draws(SPEC_SECURITY_TIME, SPEC_SECURITY_SD)
        helpers.assert_mean_var(self, x, SPEC_SECURITY_TIME, SPEC_SECURITY_SD ** 2,
                                mean_tol=2.0, var_tol=0.12 * SPEC_SECURITY_SD ** 2,
                                label="security time (s)")

    def test_times_are_positive_and_right_skewed(self):
        x = self.draws(SPEC_SECURITY_TIME, SPEC_SECURITY_SD)
        self.assertTrue(all(v > 0 for v in x))
        self.assertLess(statistics.median(x), statistics.mean(x))   # lognormal: median < mean

    def test_log_of_times_is_normal(self):
        # If T is lognormal, log(T) ~ Normal(mu, sigma^2) with
        # sigma^2 = ln(1 + (sd/mean)^2) and mu = ln(mean) - sigma^2 / 2
        import math
        m, s = SPEC_SECURITY_TIME, SPEC_SECURITY_SD
        sigma2 = math.log(1 + (s / m) ** 2)
        mu = math.log(m) - sigma2 / 2
        logs = [math.log(v) for v in self.draws(m, s)]
        helpers.assert_mean_var(self, logs, mu, sigma2, mean_tol=0.01, var_tol=0.01,
                                label="log(security time)")
        within1 = sum(abs(v - mu) <= sigma2 ** 0.5 for v in logs) / len(logs)
        self.assertAlmostEqual(within1, 0.6827, delta=0.015)

    def test_simulate_draws_match_spec(self):
        # End to end: record every screening time drawn inside simulate()
        recorded = {SPEC_PRECHECK_TIME: [], SPEC_SECURITY_TIME: []}
        real = main.lognormal_time
        def recording(mean, sd, rng=random):
            v = real(mean, sd, rng)
            recorded[mean].append(v)
            return v
        with mock.patch.object(main, "lognormal_time", recording):
            for seed in range(1, 21):
                run_quiet(seed)
        helpers.assert_mean_var(self, recorded[SPEC_SECURITY_TIME], SPEC_SECURITY_TIME,
                                SPEC_SECURITY_SD ** 2, mean_tol=6.0,
                                var_tol=0.25 * SPEC_SECURITY_SD ** 2, label="simulate security")
        helpers.assert_mean_var(self, recorded[SPEC_PRECHECK_TIME], SPEC_PRECHECK_TIME,
                                SPEC_PRECHECK_SD ** 2, mean_tol=4.0,
                                var_tol=0.3 * SPEC_PRECHECK_SD ** 2, label="simulate precheck")

    def test_screening_randomness_does_not_change_passengers(self):
        # Screening uses its own random stream, so arrivals and passengers are
        # the same for a seed even if screening times change
        _, a = run_recording(3)
        with mock.patch.object(main, "SECURITY_SD", 5):
            _, b = run_recording(3)
        n = min(len(a), len(b))
        self.assertEqual([(p.arrival_time, p.precheck, p.seat_row, p.group_number) for p in a[:n]],
                         [(p.arrival_time, p.precheck, p.seat_row, p.group_number) for p in b[:n]])


class TestGroupCallRate(unittest.TestCase):
    """Groups are called one at a time, at most once every 0.25 minutes (15s)."""

    def group_call_times(self, seed):
        calls, prev = [], 0
        def on_step(t, state):
            nonlocal prev
            n = state["groups_called"]
            self.assertLessEqual(n - prev, 1, f"more than one group called at {main.clock(t)}")
            if n > prev:
                calls.append(t)
            prev = n
        main.simulate(seed, verbose=False, realtime=False, on_step=on_step)
        return calls

    def test_interval_constant_is_quarter_minute(self):
        self.assertEqual(main.GROUP_CALL_INTERVAL, 15)

    def test_groups_called_at_most_once_per_interval(self):
        for seed in range(1, 11):
            calls = self.group_call_times(seed)
            self.assertEqual(len(calls), main.NUM_GROUPS, f"seed {seed}")
            gaps = [b - a for a, b in zip(calls, calls[1:])]
            self.assertTrue(all(g >= main.GROUP_CALL_INTERVAL for g in gaps), f"seed {seed}: {gaps}")

    def test_first_group_called_at_boarding_start(self):
        # on_step reports at the end of each step, so the 10:00:00 call shows up at 10:00:30
        self.assertEqual(self.group_call_times(1)[0], main.BOARDING_START + main.STEP)

    def test_longer_interval_spaces_out_calls(self):
        # Proves the guard does something: with a 5-minute interval, calls are >= 5 min apart
        with mock.patch.object(main, "GROUP_CALL_INTERVAL", 300):
            calls = self.group_call_times(1)
        gaps = [b - a for a, b in zip(calls, calls[1:])]
        self.assertTrue(all(g >= 300 for g in gaps), gaps)


class TestPipelineIntegration(unittest.TestCase):
    """Chain the real objects by hand: security -> service desk -> airplane."""

    def test_passengers_flow_through_every_stage(self):
        random.seed(11)
        from passenger import reset_pools
        reset_pools()
        people = [RealPassenger(i, False, 0) for i in range(1, 31)]
        waiting = list(people)
        sec, desk, plane = security(), servicedesk(), airplane()

        for _ in range(1000):
            main.fill_lane(waiting, sec)
            done = sec.process_passenger()
            if done:
                desk.add_passenger(done)
            for p, _ in desk.process(main.STEP):
                plane.add_passenger(p)
            for _ in range(main.STEP // airplane.MOVE_TIME):
                plane.tick()
            if not waiting and not sec.queue and not desk.queue and plane.is_empty():
                break

        self.assertEqual(sec.processed_passengers, 30)
        self.assertEqual(desk.processed_passengers, 30)
        self.assertEqual(sorted(p.index for p in plane.seated), list(range(1, 31)))


class TestArrivalTimes(unittest.TestCase):
    def test_sorted_times_after_start(self):
        random.seed(1)
        times = main.generate_arrival_times()
        self.assertEqual(len(times), main.TOTAL_PASSENGERS)
        self.assertEqual(times, sorted(times))
        self.assertTrue(all(t > main.START_TIME for t in times))


class TestPoissonArrivalStatistics(unittest.TestCase):
    """Poisson process: gaps between arrivals are Exponential with mean 75s,
    so mean = 75 and variance = 75^2 = 5625 (variance = mean^2 is the
    signature of the exponential distribution)."""

    @classmethod
    def setUpClass(cls):
        cls.gaps = []
        cls.counts_per_10min = []
        for seed in range(1, 21):          # 20 x 180 = 3600 gaps
            random.seed(seed)
            times = main.generate_arrival_times()
            prev = main.START_TIME
            for t in times:
                cls.gaps.append(t - prev)
                prev = t
            # Arrivals per 10-minute window over the first 3 hours
            for w in range(18):
                lo = main.START_TIME + w * 600
                cls.counts_per_10min.append(sum(lo <= t < lo + 600 for t in times))

    def test_gap_mean_and_variance(self):
        m = SPEC_POISSON_MEAN_GAP
        helpers.assert_mean_var(self, self.gaps, m, m ** 2,
                                mean_tol=4.0, var_tol=700, label="inter-arrival gap (s)")

    def test_counts_per_window_are_poisson(self):
        # Poisson counts: mean = variance = 600 / 75 = 8 arrivals per 10 minutes
        lam = 600 / SPEC_POISSON_MEAN_GAP
        helpers.assert_mean_var(self, self.counts_per_10min, lam, lam,
                                mean_tol=0.5, var_tol=1.5, label="arrivals per 10 min")

    def test_simulate_uses_poisson_arrivals(self):
        # End to end: arrival times recorded inside simulate() have exponential gaps
        gaps = []
        for seed in range(1, 11):
            _, people = run_recording(seed)
            times = [main.START_TIME] + [p.arrival_time for p in people]
            gaps += [b - a for a, b in zip(times, times[1:])]
        m = SPEC_POISSON_MEAN_GAP
        helpers.assert_mean_var(self, gaps, m, m ** 2,
                                mean_tol=6.0, var_tol=1100, label="simulate() gap (s)")


class TestPassengerStatistics(unittest.TestCase):
    """Pool the passengers from several simulate() runs and check that the
    precheck share and seat assignment match the model's parameters."""
    SEEDS = range(1, 21)   # 20 runs, up to 180 passengers each

    @classmethod
    def setUpClass(cls):
        cls.people = []
        for seed in cls.SEEDS:
            _, created = run_recording(seed)
            cls.people.extend(created)

    def test_enough_passengers_were_sampled(self):
        # Some passengers arrive after the 10:30 cutoff and are never created
        self.assertGreater(len(self.people), 0.85 * main.TOTAL_PASSENGERS * len(self.SEEDS))

    def test_precheck_share_mean_and_variance(self):
        # Bernoulli(p): mean p, variance p(1-p)
        flags = [1 if p.precheck else 0 for p in self.people]
        p = SPEC_PRECHECK_CHANCE
        helpers.assert_mean_var(self, flags, p, p * (1 - p),
                                mean_tol=0.025, var_tol=0.02, label="precheck flag")

    def test_seats_per_run_are_uniform_1_to_180(self):
        # Each full run is a permutation of 1..180: mean 90.5, variance n(n+1)/12
        seats = [p.seat_row for p in self.people]
        n = 180
        helpers.assert_mean_var(self, seats, (n + 1) / 2, n * (n + 1) / 12,
                                mean_tol=2.0, var_tol=100, label="seat_row")


class TestOutcomeStatistics(unittest.TestCase):
    """Across many runs, outcomes should be stable: report their mean and variance
    and check they stay within physically possible bounds."""
    SEEDS = range(1, 31)

    @classmethod
    def setUpClass(cls):
        cls.results = [run_quiet(s) for s in cls.SEEDS]

    def test_finish_time_mean_and_variance_are_reasonable(self):
        finish_min = [(r["finish"] - main.BOARDING_START) / 60 for r in self.results]
        mean = statistics.mean(finish_min)
        var = statistics.variance(finish_min)
        # Boarding 180 people can't take less than 180 aisle entries x 5s = 15 min,
        # and with the cutoff at 10:30 it shouldn't take more than ~2 hours.
        self.assertGreater(mean, 15)
        self.assertLess(mean, 120)
        # Runs should not swing wildly: SD under 15 minutes
        self.assertLess(var, 15 ** 2, f"finish time variance {var:.1f} min^2 is very large")

    def test_seated_mean_is_within_bounds(self):
        seated = [r["seated"] for r in self.results]
        self.assertTrue(0 <= statistics.mean(seated) <= main.TOTAL_PASSENGERS)


if __name__ == "__main__":
    unittest.main()
