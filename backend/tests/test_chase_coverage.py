# Tests distinct-match counting, win/loss totals, and exact/narrow/broad coverage-report formatting.

# Verify exact and nearby chase-state coverage calculations.

import unittest

from backend.scripts.measure_chase_coverage import (
    format_coverage_report,
    matches_in_group,
)


class ChaseCoverageTests(unittest.TestCase):
    def test_one_match_contributes_once(self):
        states = [
            {"match_id": "1", "runs_needed": "60", "balls_left": "36", "wickets_in_hand": "5"},
            {"match_id": "1", "runs_needed": "60", "balls_left": "36", "wickets_in_hand": "5"},
            {"match_id": "2", "runs_needed": "61", "balls_left": "35", "wickets_in_hand": "4"},
        ]
        outcomes = {"1": "0", "2": "1"}

        counts = matches_in_group(
            states, outcomes, 60, 36, 5, 5, 6, 1
        )

        self.assertEqual(counts["observations"], 3)
        self.assertEqual(counts["distinct_matches"], 2)
        self.assertEqual(counts["decided_matches"], 2)
        self.assertEqual(counts["wins"], 1)
        self.assertEqual(counts["losses"], 1)

    def test_report_contains_exact_and_comparison_groups(self):
        report = format_coverage_report([], {})

        self.assertIn("60/36/5 exact", report[1])
        self.assertTrue(any("narrow" in line for line in report))
        self.assertTrue(any("broad" in line for line in report))
