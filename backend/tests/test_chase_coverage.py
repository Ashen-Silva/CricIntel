# Tests distinct-match counting, win/loss totals, and exact/narrow/broad coverage-report formatting.

# Verify exact and nearby chase-state coverage calculations.

import unittest

from backend.scripts.measure_chase_coverage import (
    build_coverage_snapshot,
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

    def test_snapshot_reports_dataset_splits_and_exact_state_support(self):
        matches = [
            {
                "match_id": "1",
                "match_date": "2008-04-18",
                "chase_eligible": "1",
                "chasing_team_won": "0",
            },
            {
                "match_id": "2",
                "match_date": "2024-04-18",
                "chase_eligible": "1",
                "chasing_team_won": "1",
            },
            {
                "match_id": "3",
                "match_date": "2024-04-19",
                "chase_eligible": "0",
                "chasing_team_won": "",
            },
        ]
        states = [
            {
                "match_id": "1",
                "runs_needed": "60",
                "balls_left": "36",
                "wickets_in_hand": "5",
            },
            {
                "match_id": "1",
                "runs_needed": "60",
                "balls_left": "36",
                "wickets_in_hand": "5",
            },
            {
                "match_id": "2",
                "runs_needed": "61",
                "balls_left": "36",
                "wickets_in_hand": "5",
            },
        ]

        snapshot = build_coverage_snapshot(
            matches,
            states,
            {"1": "train", "2": "test"},
            dataset_version="test-dataset",
        )

        self.assertEqual(snapshot["dataset_version"], "test-dataset")
        self.assertEqual(snapshot["dataset"]["archive_records"], 3)
        self.assertEqual(snapshot["dataset"]["eligible_matches"], 2)
        self.assertEqual(snapshot["dataset"]["excluded_records"], 1)
        self.assertEqual(snapshot["dataset"]["splits"]["training"]["matches"], 1)
        exact = snapshot["state_groups"][0]
        self.assertEqual(exact["observations"], 2)
        self.assertEqual(exact["distinct_matches"], 1)
        self.assertEqual(exact["wins"], 0)
        self.assertEqual(exact["losses"], 1)
        self.assertEqual(
            exact["split_support"]["training"]["distinct_matches"], 1
        )
        self.assertEqual(
            exact["split_support"]["test"]["distinct_matches"], 0
        )

    def test_snapshot_rejects_missing_eligible_match_split(self):
        matches = [
            {
                "match_id": "1",
                "match_date": "2008-04-18",
                "chase_eligible": "1",
                "chasing_team_won": "0",
            }
        ]

        with self.assertRaisesRegex(ValueError, "exactly one assignment"):
            build_coverage_snapshot(matches, [], {})
