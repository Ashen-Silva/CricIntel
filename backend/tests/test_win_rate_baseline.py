# Verify training-only win-rate estimates and validation-based window selection.

import unittest

from backend.scripts.win_rate_baseline import choose_baseline


class WinRateBaselineTests(unittest.TestCase):
    def test_selects_nearby_window_using_validation_brier_score(self):
        assignments = {
            "t1": {"split": "train", "outcome": "1"},
            "t2": {"split": "train", "outcome": "0"},
            "t3": {"split": "train", "outcome": "1"},
            "t4": {"split": "train", "outcome": "0"},
            "v1": {"split": "validation", "outcome": "1"},
            "v2": {"split": "validation", "outcome": "0"},
            "test-only": {"split": "test", "outcome": "1"},
        }
        group_members = {
            "exact": {
                "train": set(),
                "validation": set(),
                "test": set(),
            },
            "narrow": {
                "train": {"t1", "t2"},
                "validation": {"v1", "v2"},
                "test": set(),
            },
            "broad": {
                "train": {"t1", "t2", "t3", "t4"},
                "validation": {"v1", "v2"},
                "test": {"test-only"},
            },
        }

        result = choose_baseline(group_members, assignments)

        self.assertEqual(result["selected_group"], "narrow")
        self.assertEqual(result["training"]["narrow"]["matches"], 2)
        self.assertEqual(result["training"]["broad"]["matches"], 4)
        self.assertEqual(result["validation_comparison"]["matches"], 2)

    def test_uses_exact_estimate_when_support_reaches_threshold(self):
        assignments = {
            f"t{index}": {"split": "train", "outcome": str(index % 2)}
            for index in range(30)
        }
        group_members = {
            group: {
                "train": set(assignments),
                "validation": set(),
                "test": set(),
            }
            for group in ("exact", "narrow", "broad")
        }

        result = choose_baseline(group_members, assignments)

        self.assertEqual(result["selected_group"], "exact")
        self.assertEqual(result["training"]["exact"]["matches"], 30)
        self.assertIsNone(result["validation_comparison"])

