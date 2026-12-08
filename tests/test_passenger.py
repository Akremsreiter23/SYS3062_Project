"""Unit tests for passenger.py: attributes, seat/group pools, and the
distribution of randomly assigned seats and groups."""
import random
import unittest
from collections import Counter

import helpers
import passenger as passenger_module
from passenger import passenger, reset_pools

EXPECTED_GROUP_SIZES = [10, 10, 10, 30, 30, 30, 30, 30]
N_SEATS = 180


class TestPassengerUnit(unittest.TestCase):
    def setUp(self):
        random.seed(123)
        reset_pools()

    def test_stores_constructor_arguments(self):
        p = passenger(7, True, 30000.5)
        self.assertEqual(p.index, 7)
        self.assertTrue(p.precheck)
        self.assertEqual(p.arrival_time, 30000.5)

    def test_seat_and_group_in_valid_range(self):
        p = passenger(1, False, 0)
        self.assertTrue(1 <= p.seat_row <= N_SEATS)
        self.assertTrue(0 <= p.group_number < len(EXPECTED_GROUP_SIZES))

    def test_creating_a_passenger_uses_up_one_seat_and_one_group_slot(self):
        p = passenger(1, False, 0)
        self.assertNotIn(p.seat_row, passenger_module.possible_seat_rows)
        self.assertEqual(len(passenger_module.possible_seat_rows), N_SEATS - 1)
        self.assertEqual(sum(passenger_module.group_sizes), N_SEATS - 1)

    def test_full_flight_gets_every_seat_exactly_once(self):
        seats = [passenger(i, False, 0).seat_row for i in range(1, N_SEATS + 1)]
        self.assertEqual(sorted(seats), list(range(1, N_SEATS + 1)))

    def test_full_flight_matches_group_sizes(self):
        groups = Counter(passenger(i, False, 0).group_number for i in range(1, N_SEATS + 1))
        self.assertEqual([groups[g] for g in range(8)], EXPECTED_GROUP_SIZES)

    def test_181st_passenger_has_no_seat(self):
        for i in range(N_SEATS):
            passenger(i, False, 0)
        with self.assertRaises(IndexError):
            passenger(N_SEATS + 1, False, 0)

    def test_reset_pools_refills_seats_and_groups(self):
        for i in range(50):
            passenger(i, False, 0)
        reset_pools()
        self.assertEqual(passenger_module.possible_seat_rows, list(range(1, N_SEATS + 1)))
        self.assertEqual(passenger_module.group_sizes, EXPECTED_GROUP_SIZES)

    def test_reset_pools_keeps_same_list_objects(self):
        # passenger reads the module-level lists, so reset must refill them in place
        seats_before = passenger_module.possible_seat_rows
        groups_before = passenger_module.group_sizes
        reset_pools()
        self.assertIs(passenger_module.possible_seat_rows, seats_before)
        self.assertIs(passenger_module.group_sizes, groups_before)


class TestPassengerDistribution(unittest.TestCase):
    """The first passenger of a fresh flight should get a seat uniform on 1..180
    and a group uniform on 0..7."""
    TRIALS = 4000

    @classmethod
    def setUpClass(cls):
        random.seed(2026)
        cls.first_seats, cls.first_groups = [], []
        for _ in range(cls.TRIALS):
            reset_pools()
            p = passenger(1, False, 0)
            cls.first_seats.append(p.seat_row)
            cls.first_groups.append(p.group_number)

    def test_seat_is_uniform_1_to_180(self):
        # Discrete uniform on 1..n: mean (n+1)/2, variance (n^2 - 1)/12
        n = N_SEATS
        helpers.assert_mean_var(self, self.first_seats,
                                exp_mean=(n + 1) / 2, exp_var=(n * n - 1) / 12,
                                mean_tol=3.5, var_tol=250, label="seat_row")

    def test_group_is_uniform_0_to_7(self):
        # Discrete uniform on 0..7: mean 3.5, variance (8^2 - 1)/12 = 5.25
        helpers.assert_mean_var(self, self.first_groups,
                                exp_mean=3.5, exp_var=5.25,
                                mean_tol=0.15, var_tol=0.4, label="group_number")

    def test_full_flight_group_mean_and_variance(self):
        # Over a whole flight the group counts are fixed (10,10,10,30x5), so the
        # mean and variance of group_number are exact.
        sizes = EXPECTED_GROUP_SIZES
        values = [g for g, s in enumerate(sizes) for _ in range(s)]
        exp_mean = sum(values) / len(values)
        exp_var = sum((v - exp_mean) ** 2 for v in values) / (len(values) - 1)
        random.seed(5)
        reset_pools()
        groups = [passenger(i, False, 0).group_number for i in range(N_SEATS)]
        helpers.assert_mean_var(self, groups, exp_mean, exp_var, 1e-9, 1e-9, "flight group_number")


if __name__ == "__main__":
    unittest.main()
