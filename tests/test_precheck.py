"""Unit tests for precheck.py: queue capacity, FIFO order, processing counts."""
import unittest

import helpers
from precheck import precheck


class TestPrecheck(unittest.TestCase):
    def setUp(self):
        self.pre = precheck()

    def test_starts_empty(self):
        self.assertEqual(self.pre.queue, [])
        self.assertEqual(self.pre.processed_passengers, 0)
        self.assertTrue(self.pre.has_room())

    def test_capacity_is_5(self):
        self.assertEqual(precheck.MAX_QUEUE_SIZE, 5)
        for i in range(5):
            self.assertTrue(self.pre.add_passenger(helpers.fake_passenger(i, 1)))
        self.assertFalse(self.pre.has_room())
        self.assertFalse(self.pre.add_passenger(helpers.fake_passenger(99, 1)))
        self.assertEqual(len(self.pre.queue), 5)

    def test_has_room_agrees_with_add_passenger(self):
        for i in range(8):
            room = self.pre.has_room()
            self.assertEqual(self.pre.add_passenger(helpers.fake_passenger(i, 1)), room)

    def test_processes_first_in_first_out(self):
        people = [helpers.fake_passenger(i, 1) for i in range(5)]
        for p in people:
            self.pre.add_passenger(p)
        out = [self.pre.process_passenger() for _ in range(5)]
        self.assertEqual(out, people)
        self.assertEqual(self.pre.processed_passengers, 5)

    def test_process_on_empty_queue_returns_none(self):
        self.assertIsNone(self.pre.process_passenger())
        self.assertEqual(self.pre.processed_passengers, 0)



class TestPrecheckServe(helpers.ServeTestsMixin, unittest.TestCase):
    make_lane = precheck


if __name__ == "__main__":
    unittest.main()
