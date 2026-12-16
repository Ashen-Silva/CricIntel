# Verify chronological splits keep matches and shared dates together.

import unittest

from backend.scripts.create_date_splits import create_split_rows


class DateSplitTests(unittest.TestCase):
    def test_splits_are_chronological_and_keep_same_date_together(self):
        matches = [
            {
                "match_id": str(index),
                "match_date": f"2020-01-{index:02}",
                "chasing_team_won": str(index % 2),
            }
            for index in range(1, 21)
        ]
        matches.append(
            {
                "match_id": "same-date",
                "match_date": "2020-01-14",
                "chasing_team_won": "1",
            }
        )

        split_rows = create_split_rows(matches)
        splits_by_date = {}
        for row in split_rows:
            splits_by_date.setdefault(row["match_date"], set()).add(row["split"])

        self.assertTrue(all(len(splits) == 1 for splits in splits_by_date.values()))
        split_dates = {
            split: sorted(row["match_date"] for row in split_rows if row["split"] == split)
            for split in ("train", "validation", "test")
        }
        self.assertLess(max(split_dates["train"]), min(split_dates["validation"]))
        self.assertLess(max(split_dates["validation"]), min(split_dates["test"]))
        self.assertEqual(len(split_rows), len(matches))

