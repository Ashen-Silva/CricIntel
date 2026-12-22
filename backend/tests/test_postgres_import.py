# Validate CSV loading, key relationships, and idempotent upsert statements.

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from decimal import Decimal

from backend.scripts.import_dataset_postgres import (
    TABLE_SPECS,
    build_upsert_statement,
    load_dataset,
)


def write_dataset(directory: Path, invalid_innings_reference: bool = False) -> None:
    rows = {
        "matches": [
            {
                "match_id": "match-1",
                "match_date": "2020-01-01",
                "season": "2019/20",
                "team_1": "Team A",
                "team_2": "Team B",
                "recorded_winner": "Team A",
                "chase_eligible": "1",
                "exclusion_reason": "",
                "chasing_team_won": "1",
            }
        ],
        "innings": [
            {
                "match_id": "match-1",
                "innings_number": "2" if invalid_innings_reference else "1",
                "batting_team": "Team A",
                "scheduled_overs": "20",
                "target_runs": "",
                "is_super_over": "0",
            }
        ],
        "deliveries": [
            {
                "match_id": "match-1",
                "innings_number": "1",
                "delivery_index": "1",
                "over_index": "0",
                "delivery_in_over": "1",
                "team_runs_added": "1",
                "extra_types": "",
                "dismissal_types": "",
                "is_legal_ball": "1",
            }
        ],
        "chase_states": [
            {
                "match_id": "match-1",
                "innings_number": "1",
                "delivery_index": "1",
                "total_runs": "1",
                "wickets_lost": "0",
                "legal_balls_used": "1",
                "runs_needed": "100",
                "balls_left": "119",
                "wickets_in_hand": "10",
                "chase_status": "In progress",
            }
        ],
    }

    for table, table_rows in rows.items():
        with (directory / f"{table}.csv").open(
            "w", encoding="utf-8", newline=""
        ) as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=TABLE_SPECS[table]["columns"])
            writer.writeheader()
            writer.writerows(table_rows)


class PostgresImportTests(unittest.TestCase):
    def test_loads_and_converts_valid_dataset(self):
        with TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            write_dataset(data_dir)

            dataset = load_dataset(data_dir)

        self.assertEqual(len(dataset["matches"]), 1)
        self.assertEqual(dataset["matches"][0]["chase_eligible"], True)
        self.assertEqual(dataset["matches"][0]["chasing_team_won"], 1)
        self.assertIsNone(dataset["matches"][0]["exclusion_reason"])
        self.assertEqual(dataset["matches"][0]["match_date"].isoformat(), "2020-01-01")

    def test_rejects_foreign_key_mismatch_before_database_connection(self):
        with TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            write_dataset(data_dir, invalid_innings_reference=True)

            with self.assertRaisesRegex(ValueError, "missing from innings.csv"):
                load_dataset(data_dir)

    def test_upsert_uses_each_tables_primary_key_for_conflict_handling(self):
        for table, spec in TABLE_SPECS.items():
            with self.subTest(table=table):
                statement = build_upsert_statement(table)
                conflict_target = ", ".join(spec["keys"])

                self.assertIn(
                    f"ON CONFLICT ({conflict_target}) DO UPDATE SET",
                    statement,
                )
                self.assertIn(
                    f"{spec['columns'][-1]} = EXCLUDED.{spec['columns'][-1]}",
                    statement,
                )

    def test_loads_fractional_overs_and_empty_delivery_descriptions(self):
        with TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            write_dataset(data_dir)
            innings_path = data_dir / "innings.csv"
            with innings_path.open(encoding="utf-8", newline="") as innings_file:
                rows = list(csv.DictReader(innings_file))
            rows[0]["scheduled_overs"] = "9.2"
            with innings_path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=TABLE_SPECS["innings"]["columns"])
                writer.writeheader()
                writer.writerows(rows)

            dataset = load_dataset(data_dir)

        self.assertEqual(dataset["innings"][0]["scheduled_overs"], Decimal("9.2"))
        self.assertEqual(dataset["deliveries"][0]["extra_types"], "")

