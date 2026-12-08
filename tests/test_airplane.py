"""Unit tests for airplane.py: seat-to-row mapping, aisle timing, blocking,
and the no-passing rule."""
import random
import unittest

import helpers
from airplane import airplane


def ticks_until_empty(plane, limit=10000):
    n = 0
    while not plane.is_empty():
        plane.tick()
        n += 1
        if n > limit:
            raise AssertionError("plane never finished boarding")
    return n


class TestAirplaneUnit(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(airplane.NUM_ROWS * airplane.SEATS_PER_ROW, 180)
        self.assertEqual(airplane.MOVE_TIME, 5)
        self.assertEqual(airplane.SIT_TIME, 15)

    def test_row_of(self):
        plane = airplane()
        cases = {1: 0, 4: 0, 5: 1, 8: 1, 9: 2, 177: 44, 180: 44}
        for seat, row in cases.items():
            self.assertEqual(plane.row_of(helpers.fake_passenger(0, seat)), row, f"seat {seat}")

    def test_new_plane_is_empty(self):
        plane = airplane()
        self.assertTrue(plane.is_empty())
        self.assertEqual(plane.tick(), [])

    def test_add_passenger_goes_to_jet_bridge(self):
        plane = airplane()
        p = helpers.fake_passenger(1, 10)
        plane.add_passenger(p)
        self.assertEqual(plane.jet_bridge, [p])
        self.assertFalse(plane.is_empty())

    def test_row_1_passenger_timing(self):
        # tick 1: enter aisle; ticks 2-4: sit (15s = 3 ticks)
        plane = airplane()
        plane.add_passenger(helpers.fake_passenger(1, 1))
        self.assertEqual(ticks_until_empty(plane), 1 + 3)

    def test_last_row_passenger_timing(self):
        # tick 1: enter at row 1; 44 ticks to walk to row 45; 3 ticks to sit
        plane = airplane()
        plane.add_passenger(helpers.fake_passenger(1, 180))
        self.assertEqual(ticks_until_empty(plane), 1 + 44 + 3)

    def test_event_sequence(self):
        plane = airplane()
        p = helpers.fake_passenger(1, 5)   # row index 1
        plane.add_passenger(p)
        events = []
        while not plane.is_empty():
            events.extend(e for e, _ in plane.tick())
        self.assertEqual(events, ["entered", "sitting", "seated"])
        self.assertEqual(plane.seated, [p])

    def test_sitting_passenger_blocks_the_aisle(self):
        # A sits in row 1; B (row 45) is stuck behind A until A is seated
        plane = airplane()
        a = helpers.fake_passenger(1, 1)
        b = helpers.fake_passenger(2, 180)
        plane.add_passenger(a)
        plane.add_passenger(b)
        plane.tick()                         # A enters row 1
        for _ in range(3):                   # A sits for 3 ticks
            self.assertIs(plane.aisle[0], a)
            self.assertNotIn(b, plane.aisle)  # B can't enter while A blocks row 1
            plane.tick()
        self.assertIn(a, plane.seated)

    def test_only_one_person_enters_per_tick(self):
        plane = airplane()
        for i in range(5):
            plane.add_passenger(helpers.fake_passenger(i, 180))
        plane.tick()
        self.assertEqual(len(plane.jet_bridge), 4)

    def test_aisle_never_exceeds_45_people(self):
        plane = airplane()
        for i in range(180):
            plane.add_passenger(helpers.fake_passenger(i, 180 - (i % 4)))
        for _ in range(200):
            plane.tick()
            self.assertEqual(len(plane.aisle), 45)


class TestAirplaneFullFlight(unittest.TestCase):
    """Board a full random flight and check conservation and the no-passing rule."""

    def run_flight(self, seed):
        rng = random.Random(seed)
        seats = list(range(1, 181))
        rng.shuffle(seats)
        people = [helpers.fake_passenger(i, s) for i, s in enumerate(seats)]
        plane = airplane()
        for p in people:
            plane.add_passenger(p)

        entry_order = {}
        ticks = 0
        while not plane.is_empty():
            for event, p in plane.tick():
                if event == "entered":
                    entry_order[p.index] = len(entry_order)
            ticks += 1
            # No passing: reading the aisle from front to back, entry order must increase
            in_aisle = [entry_order[p.index] for p in reversed(plane.aisle) if p is not None]
            self.assertEqual(in_aisle, sorted(in_aisle), f"someone passed at tick {ticks}")
            self.assertLess(ticks, 10000)
        return people, plane, ticks

    def test_everyone_is_seated_exactly_once(self):
        for seed in range(5):
            people, plane, _ = self.run_flight(seed)
            self.assertEqual(len(plane.seated), 180)
            self.assertEqual({id(p) for p in plane.seated}, {id(p) for p in people})

    def test_people_enter_in_jet_bridge_order(self):
        people, plane, _ = self.run_flight(42)
        # Nobody passes, and jet bridge is FIFO, so entry order == boarding order
        plane2 = airplane()
        for p in people:
            plane2.add_passenger(p)
        entered = []
        while not plane2.is_empty():
            entered.extend(p for e, p in plane2.tick() if e == "entered")
        self.assertEqual(entered, people)

    def test_random_flight_time_is_bounded(self):
        # Lower bound: 180 people enter one per tick. Upper bound: fully serial boarding.
        _, _, ticks = self.run_flight(7)
        self.assertGreaterEqual(ticks, 180)
        self.assertLessEqual(ticks, 180 * (1 + 44 + 3))


if __name__ == "__main__":
    unittest.main()
