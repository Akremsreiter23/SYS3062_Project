"""Shared helpers for the test suite.

Puts the code/ folder on the import path and provides statistical assertions
for checking that a sample's mean and variance are close to their expected values.
"""
import os
import sys
import statistics
from types import SimpleNamespace

CODE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "code"))
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)


def fake_passenger(index, seat_row):
    """A minimal stand-in passenger with a fixed seat (no random draws)."""
    return SimpleNamespace(index=index, seat_row=seat_row, group_number=0, precheck=False)


def assert_mean_var(test, sample, exp_mean, exp_var, mean_tol, var_tol, label=""):
    """Check a sample's mean and (sample) variance are within tolerance of the expected values."""
    mean = statistics.mean(sample)
    var = statistics.variance(sample)
    test.assertAlmostEqual(
        mean, exp_mean, delta=mean_tol,
        msg=f"{label} mean {mean:.4f} not within {mean_tol} of expected {exp_mean}")
    test.assertAlmostEqual(
        var, exp_var, delta=var_tol,
        msg=f"{label} variance {var:.4f} not within {var_tol} of expected {exp_var}")
    return mean, var


class ServeTestsMixin:
    """Tests for the serve() method, shared by security and precheck.
    Subclasses set make_lane to the lane class."""
    make_lane = None
    STEP = 30

    def lane_with(self, n):
        lane = type(self).make_lane()
        people = [fake_passenger(i, 1) for i in range(n)]
        for p in people:
            lane.add_passenger(p)
        return lane, people

    def run_steps(self, lane, steps, screen_time, start=0):
        done = []
        for k in range(steps):
            done += lane.serve(start + k * self.STEP, self.STEP, lambda: screen_time)
        return done

    def test_two_minute_screening_finishes_one_per_four_steps(self):
        lane, _ = self.lane_with(5)
        self.assertEqual(len(self.run_steps(lane, 8, 120)), 2)    # done at 120s and 240s

    def test_short_screenings_finish_several_per_step(self):
        lane, _ = self.lane_with(5)
        self.assertEqual(len(lane.serve(0, self.STEP, lambda: 10)), 3)   # 10s, 20s, 30s

    def test_leftover_time_carries_over_between_steps(self):
        # 45s each: done at 45, 90, 135, 180 -> 4 people in 6 steps (180s)
        lane, _ = self.lane_with(5)
        self.assertEqual(len(self.run_steps(lane, 6, 45)), 4)

    def test_first_in_first_out(self):
        lane, people = self.lane_with(4)
        self.assertEqual(self.run_steps(lane, 10, 30), people)

    def test_person_being_screened_stays_in_line(self):
        lane, people = self.lane_with(1)
        self.assertEqual(lane.serve(0, self.STEP, lambda: 100), [])
        self.assertEqual(lane.queue, people)       # still counts toward capacity

    def test_empty_lane_serves_nobody(self):
        lane, _ = self.lane_with(0)
        self.assertEqual(lane.serve(0, self.STEP, lambda: 10), [])

    def test_idle_lane_starts_screening_immediately(self):
        lane, _ = self.lane_with(1)
        self.run_steps(lane, 1, 10)                # lane idle after t=10
        lane.add_passenger(fake_passenger(9, 1))   # arrives at t=600
        self.assertEqual(len(lane.serve(600, self.STEP, lambda: 20)), 1)   # done at 620

    def test_draws_one_time_per_person(self):
        lane, _ = self.lane_with(3)
        draws = []
        def draw():
            draws.append(1)
            return 25
        for k in range(10):
            lane.serve(k * self.STEP, self.STEP, draw)
        self.assertEqual(len(draws), 3)

    def test_processed_count(self):
        lane, _ = self.lane_with(4)
        self.run_steps(lane, 10, 30)
        self.assertEqual(lane.processed_passengers, 4)
