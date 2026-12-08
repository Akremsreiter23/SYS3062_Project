"""Unit tests for security.py: queue capacity, FIFO order, processing counts."""
import unittest

import helpers
from security import security


class TestSecurity(unittest.TestCase):
    def setUp(self):
        self.sec = security()

    def test_starts_empty(self):
        self.assertEqual(self.sec.queue, [])
        self.assertEqual(self.sec.processed_passengers, 0)
        self.assertTrue(self.sec.has_room())

    def test_capacity_is_10(self):
        self.assertEqual(security.MAX_QUEUE_SIZE, 10)
        for i in range(10):
            self.assertTrue(self.sec.add_passenger(helpers.fake_passenger(i, 1)))
        self.assertFalse(self.sec.has_room())
        self.assertFalse(self.sec.add_passenger(helpers.fake_passenger(99, 1)))
        self.assertEqual(len(self.sec.queue), 10)

    def test_has_room_agrees_with_add_passenger(self):
        # has_room() and add_passenger() should use the same limit
        for i in range(15):
            room = self.sec.has_room()
            self.assertEqual(self.sec.add_passenger(helpers.fake_passenger(i, 1)), room)

    def test_processes_first_in_first_out(self):
        people = [helpers.fake_passenger(i, 1) for i in range(5)]
        for p in people:
            self.sec.add_passenger(p)
        out = [self.sec.process_passenger() for _ in range(5)]
        self.assertEqual(out, people)
        self.assertEqual(self.sec.processed_passengers, 5)

    def test_process_on_empty_queue_returns_none(self):
        self.assertIsNone(self.sec.process_passenger())
        self.assertEqual(self.sec.processed_passengers, 0)

    def test_processing_frees_a_slot(self):
        for i in range(10):
            self.sec.add_passenger(helpers.fake_passenger(i, 1))
        self.sec.process_passenger()
        self.assertTrue(self.sec.has_room())



class TestSecurityServe(helpers.ServeTestsMixin, unittest.TestCase):
    make_lane = security


if __name__ == "__main__":
    unittest.main()
