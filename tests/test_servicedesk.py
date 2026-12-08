"""Unit tests for servicedesk.py: S1/S2 staffing, the S2 threshold,
service rate per step, and FIFO order."""
import unittest

import helpers
from servicedesk import servicedesk

STEP = 30


def desk_with(n):
    d = servicedesk()
    people = [helpers.fake_passenger(i, 1) for i in range(n)]
    for p in people:
        d.add_passenger(p)
    return d, people


class TestServiceDesk(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(servicedesk.SERVICE_TIME, 15)
        self.assertEqual(servicedesk.S2_THRESHOLD, 15)

    def test_empty_desk_serves_nobody(self):
        d = servicedesk()
        self.assertEqual(d.process(STEP), [])
        self.assertFalse(d.s2_on)

    def test_s1_alone_serves_2_per_30s(self):
        d, people = desk_with(10)
        served = d.process(STEP)
        self.assertEqual([p for p, _ in served], people[:2])
        self.assertEqual({a for _, a in served}, {"S1"})
        self.assertFalse(d.s2_on)

    def test_s2_opens_at_threshold(self):
        d, _ = desk_with(15)
        served = d.process(STEP)
        self.assertTrue(d.s2_on)
        self.assertEqual(len(served), 4)
        self.assertEqual(sorted(a for _, a in served), ["S1", "S1", "S2", "S2"])

    def test_s2_stays_off_just_below_threshold(self):
        d, _ = desk_with(14)
        served = d.process(STEP)
        self.assertFalse(d.s2_on)
        self.assertEqual(len(served), 2)

    def test_s2_closes_when_line_drops(self):
        d, _ = desk_with(16)
        d.process(STEP)              # 16 -> 12, S2 was on for this step
        self.assertTrue(d.s2_on)
        d.process(STEP)              # 12 < 15, S2 off
        self.assertFalse(d.s2_on)

    def test_first_in_first_out(self):
        d, people = desk_with(20)
        out = []
        while d.queue:
            out.extend(p for p, _ in d.process(STEP))
        self.assertEqual(out, people)

    def test_processed_count_matches_people_served(self):
        d, _ = desk_with(23)
        total = 0
        while d.queue:
            total += len(d.process(STEP))
        self.assertEqual(total, 23)
        self.assertEqual(d.processed_passengers, 23)

    def test_never_serves_more_than_in_line(self):
        d, _ = desk_with(3)
        served = d.process(STEP)
        self.assertEqual(len(served), 2)
        served = d.process(STEP)
        self.assertEqual(len(served), 1)


if __name__ == "__main__":
    unittest.main()
