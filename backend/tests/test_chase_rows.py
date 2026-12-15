# Tests real-match final totals, terminal statuses, and how wides affect runs and legal-ball counts.

# Check chase totals and completion statuses using real IPL matches.

from pathlib import Path
import unittest

from backend.scripts.chase_rows import build_chase_rows
from backend.scripts.ipl_archive import load_ipl_match


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ARCHIVE_PATH = PROJECT_ROOT / "data" / "raw" / "ipl_male_json.zip"


class ChaseRowsTests(unittest.TestCase):
    def test_final_chase_states(self):
        cases = [
            ("1082591", 172, 10, 118, "All out"),
            ("1370353", 171, 5, 90, "Target reached"),
            ("1082595", 142, 9, 120, "Balls exhausted"),
        ]

        for match_id, runs, wickets, balls, status in cases:
            with self.subTest(match_id=match_id):
                match = load_ipl_match(ARCHIVE_PATH, match_id)
                rows = build_chase_rows(match["innings"][1])
                final_row = rows[-1]

                self.assertEqual(final_row["Total runs"], runs)
                self.assertEqual(final_row["Wickets lost"], wickets)
                self.assertEqual(final_row["Legal balls"], balls)
                self.assertEqual(final_row["Chase status"], status)
    
    def test_wide_updates_score_without_using_a_ball(self):
        match = load_ipl_match(ARCHIVE_PATH, "1082591")
        rows = build_chase_rows(match["innings"][1])

        wide_index = next(
            index
            for index, row in enumerate(rows)
            if row["Over"] == 3 and row["Delivery"] == 4
        )
        before_wide = rows[wide_index - 1]
        after_wide = rows[wide_index]

        self.assertEqual(after_wide["Extra types"], "wides")
        self.assertEqual(before_wide["Total runs"], 37)
        self.assertEqual(after_wide["Total runs"], 38)
        self.assertEqual(before_wide["Legal balls"], 21)
        self.assertEqual(after_wide["Legal balls"], 21)