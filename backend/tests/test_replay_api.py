# Test historical replay loading, delivery probabilities, and API responses.

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.api.replay_service import ReplayDatasetError, ReplayService


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_replay_dataset(
    data_dir: Path, match_date: str = "2008-04-18"
) -> None:
    write_csv(
        data_dir / "matches.csv",
        [
            "match_id",
            "match_date",
            "season",
            "team_1",
            "team_2",
            "recorded_winner",
            "chase_eligible",
            "exclusion_reason",
            "chasing_team_won",
        ],
        [
            {
                "match_id": "100",
                "match_date": match_date,
                "season": "2007/08",
                "team_1": "Red",
                "team_2": "Blue",
                "recorded_winner": "Blue",
                "chase_eligible": "1",
                "exclusion_reason": "",
                "chasing_team_won": "1",
            },
            {
                "match_id": "101",
                "match_date": "2008-04-19",
                "season": "2007/08",
                "team_1": "Green",
                "team_2": "Gold",
                "recorded_winner": "Green",
                "chase_eligible": "0",
                "exclusion_reason": "tie_or_super_over",
                "chasing_team_won": "",
            },
        ],
    )
    write_csv(
        data_dir / "innings.csv",
        [
            "match_id",
            "innings_number",
            "batting_team",
            "scheduled_overs",
            "target_runs",
            "is_super_over",
        ],
        [
            {
                "match_id": "100",
                "innings_number": "1",
                "batting_team": "Red",
                "scheduled_overs": "20",
                "target_runs": "",
                "is_super_over": "0",
            },
            {
                "match_id": "100",
                "innings_number": "2",
                "batting_team": "Blue",
                "scheduled_overs": "20",
                "target_runs": "3",
                "is_super_over": "0",
            },
        ],
    )
    write_csv(
        data_dir / "deliveries.csv",
        [
            "match_id",
            "innings_number",
            "delivery_index",
            "over_index",
            "delivery_in_over",
            "team_runs_added",
            "extra_types",
            "dismissal_types",
            "is_legal_ball",
        ],
        [
            {
                "match_id": "100",
                "innings_number": "2",
                "delivery_index": "1",
                "over_index": "0",
                "delivery_in_over": "1",
                "team_runs_added": "2",
                "extra_types": "",
                "dismissal_types": "",
                "is_legal_ball": "1",
            },
            {
                "match_id": "100",
                "innings_number": "2",
                "delivery_index": "2",
                "over_index": "0",
                "delivery_in_over": "2",
                "team_runs_added": "1",
                "extra_types": "byes",
                "dismissal_types": "",
                "is_legal_ball": "1",
            },
        ],
    )
    write_csv(
        data_dir / "chase_states.csv",
        [
            "match_id",
            "innings_number",
            "delivery_index",
            "total_runs",
            "wickets_lost",
            "legal_balls_used",
            "runs_needed",
            "balls_left",
            "wickets_in_hand",
            "chase_status",
        ],
        [
            {
                "match_id": "100",
                "innings_number": "2",
                "delivery_index": "1",
                "total_runs": "2",
                "wickets_lost": "0",
                "legal_balls_used": "1",
                "runs_needed": "1",
                "balls_left": "119",
                "wickets_in_hand": "10",
                "chase_status": "In progress",
            },
            {
                "match_id": "100",
                "innings_number": "2",
                "delivery_index": "2",
                "total_runs": "3",
                "wickets_lost": "0",
                "legal_balls_used": "2",
                "runs_needed": "0",
                "balls_left": "118",
                "wickets_in_hand": "10",
                "chase_status": "Target reached",
            },
        ],
    )


class ReplayApiTests(unittest.TestCase):
    def test_replay_lists_eligible_matches_and_returns_delivery_probabilities(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            write_replay_dataset(data_dir)
            with TestClient(create_app(models_dir=MODELS_DIR, data_dir=data_dir)) as client:
                listing = client.get("/api/v1/replay/matches")
                replay = client.get("/api/v1/replay/matches/100")

        self.assertEqual(listing.status_code, 200)
        self.assertEqual([row["match_id"] for row in listing.json()["matches"]], ["100"])
        self.assertEqual(replay.status_code, 200)
        body = replay.json()
        self.assertEqual(body["match"]["chasing_team"], "Blue")
        self.assertEqual(body["match"]["target_runs"], 3)
        self.assertTrue(body["replay_estimates_retrospective"])
        self.assertEqual(body["training_date_range"], ["2008-04-18", "2021-10-13"])
        self.assertEqual(len(body["deliveries"]), 2)
        self.assertEqual(body["deliveries"][0]["status"], "estimated")
        self.assertGreaterEqual(body["deliveries"][0]["win_probability"], 0)
        self.assertLessEqual(body["deliveries"][0]["win_probability"], 1)
        self.assertEqual(body["deliveries"][1]["status"], "confirmed")
        self.assertEqual(body["deliveries"][1]["win_probability"], 1)
        self.assertEqual(body["deliveries"][1]["model_version"], "cricket-rules-v1")
        self.assertEqual(body["deliveries"][1]["extra_types"], ["byes"])

    def test_unknown_match_returns_not_found(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            write_replay_dataset(data_dir)
            with TestClient(create_app(models_dir=MODELS_DIR, data_dir=data_dir)) as client:
                response = client.get("/api/v1/replay/matches/999")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "match_not_found")

    def test_match_after_training_period_is_not_marked_retrospective(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            write_replay_dataset(data_dir, match_date="2026-04-18")
            with TestClient(create_app(models_dir=MODELS_DIR, data_dir=data_dir)) as client:
                response = client.get("/api/v1/replay/matches/100")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["replay_estimates_retrospective"])

    def test_replay_loader_rejects_missing_matching_chase_state(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            write_replay_dataset(data_dir)
            write_csv(
                data_dir / "chase_states.csv",
                [
                    "match_id",
                    "innings_number",
                    "delivery_index",
                    "total_runs",
                    "wickets_lost",
                    "legal_balls_used",
                    "runs_needed",
                    "balls_left",
                    "wickets_in_hand",
                    "chase_status",
                ],
                [],
            )

            with self.assertRaisesRegex(ReplayDatasetError, "no chase state"):
                ReplayService.load(data_dir)
