# Check pre-match feature history and date-grouped splits.

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from backend.scripts.train_prematch_model import (
    build_prematch_features,
    chronological_splits,
    load_matches,
)


def write_source_data(directory: Path) -> tuple[Path, Path]:
    archive_path = directory / "matches.zip"
    matches_path = directory / "matches.csv"
    rows = [
        ("1", "2020-01-01", "A", "B", "A", "Ground"),
        ("2", "2020-01-01", "B", "C", "C", "Ground"),
        ("3", "2020-01-02", "A", "B", "A", "Ground"),
        ("4", "2020-01-03", "C", "A", "C", "Other"),
        ("5", "2020-01-04", "B", "C", "B", "Ground"),
        ("6", "2020-01-05", "A", "C", "A", "Other"),
    ]
    with ZipFile(archive_path, "w") as archive:
        for match_id, match_date, team_1, team_2, winner, venue in rows:
            record = {
                "info": {
                    "dates": [match_date],
                    "teams": [team_1, team_2],
                    "venue": venue,
                }
            }
            archive.writestr(f"{match_id}.json", json.dumps(record))
    with matches_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "match_id",
                "match_date",
                "team_1",
                "team_2",
                "recorded_winner",
            ],
        )
        writer.writeheader()
        for match_id, match_date, team_1, team_2, winner, _ in rows:
            writer.writerow(
                {
                    "match_id": match_id,
                    "match_date": match_date,
                    "team_1": team_1,
                    "team_2": team_2,
                    "recorded_winner": winner,
                }
            )
    return matches_path, archive_path


class PrematchModelTests(unittest.TestCase):
    def test_features_use_only_results_before_the_match_date(self):
        with TemporaryDirectory() as directory:
            matches_path, archive_path = write_source_data(Path(directory))
            matches = load_matches(matches_path, archive_path)

        features = build_prematch_features(matches)

        self.assertEqual(features["1"]["elo_difference"], 0)
        self.assertEqual(features["2"]["elo_difference"], 0)
        self.assertEqual(features["2"]["venue_win_rate_difference"], 0)
        self.assertGreater(features["3"]["elo_difference"], 0)
        self.assertGreater(features["3"]["venue_win_rate_difference"], 0)
        self.assertEqual(features["3"]["team_1_venue_prior_matches"], 1)

    def test_split_assignments_keep_all_matches_on_the_same_date_together(self):
        matches = [
            {
                "match_id": str(index),
                "match_date": match_date,
                "outcome": index % 2,
            }
            for index, match_date in enumerate(
                [
                    "2020-01-01",
                    "2020-01-01",
                    "2020-01-02",
                    "2020-01-03",
                    "2020-01-04",
                    "2020-01-05",
                ],
                start=1,
            )
        ]

        assignments = chronological_splits(matches)

        self.assertEqual(assignments["1"], assignments["2"])
        date_to_split = {
            match["match_date"]: assignments[match["match_id"]]
            for match in matches
        }
        split_order = {"train": 0, "validation": 1, "test": 2}
        ordered = [split_order[date_to_split[value]] for value in sorted(date_to_split)]
        self.assertEqual(ordered, sorted(ordered))

    def test_franchise_renames_share_prior_strength_history(self):
        matches = [
            {
                "match_id": "old-name",
                "match_date": "2020-01-01",
                "team_1": "Royal Challengers Bangalore",
                "team_2": "Punjab Kings",
                "venue": "Ground",
                "outcome": 1,
            },
            {
                "match_id": "new-name",
                "match_date": "2020-01-02",
                "team_1": "Royal Challengers Bengaluru",
                "team_2": "Punjab Kings",
                "venue": "Ground",
                "outcome": 0,
            },
        ]

        features = build_prematch_features(matches)

        self.assertGreater(features["new-name"]["elo_difference"], 0)
        self.assertEqual(features["new-name"]["team_1_prior_matches"], 1)


if __name__ == "__main__":
    unittest.main()
