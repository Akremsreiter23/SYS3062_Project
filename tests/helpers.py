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
