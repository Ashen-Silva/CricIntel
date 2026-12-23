# Verify player and team analytics attribution and query filtering.

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from fastapi.testclient import TestClient

from backend.api.analytics_service import PlayerAnalyticsService
from backend.api.main import create_app


def write_archive(path: Path) -> None:
    record = {
        "info": {
            "season": "2024",
            "venue": "Sample Ground",
            "teams": ["Team A", "Team B"],
            "outcome": {"winner": "Team A"},
        },
        "innings": [
            {
                "team": "Team A",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [
                            {
                                "batter": "Alice",
                                "bowler": "Bob",
                                "runs": {"batter": 4, "extras": 0, "total": 4},
                            },
                            {
                                "batter": "Alice",
                                "bowler": "Bob",
                                "extras": {"wides": 1},
                                "runs": {"batter": 0, "extras": 1, "total": 1},
                            },
                            {
                                "batter": "Alice",
                                "bowler": "Bob",
                                "extras": {"noballs": 1},
                                "runs": {"batter": 1, "extras": 1, "total": 2},
                            },
                            {
                                "batter": "Alice",
                                "bowler": "Bob",
                                "extras": {"byes": 1},
                                "runs": {"batter": 0, "extras": 1, "total": 1},
                            },
                            {
                                "batter": "Alice",
                                "bowler": "Bob",
                                "runs": {"batter": 0, "extras": 0, "total": 0},
                                "wickets": [
                                    {"kind": "run out", "player_out": "Alice"}
                                ],
                            },
                        ],
                    }
                ],
            },
            {
                "team": "Team B",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [
                            {
                                "batter": "Carol",
                                "bowler": "Alice",
                                "runs": {"batter": 0, "extras": 0, "total": 0},
                                "wickets": [{"kind": "bowled", "player_out": "Carol"}],
                            }
                        ],
                    }
                ],
            },
        ],
    }
    with ZipFile(path, "w") as archive:
        archive.writestr("1.json", json.dumps(record))


class PlayerAnalyticsTests(unittest.TestCase):
    def test_player_stats_use_batting_and_bowling_attribution(self):
        with TemporaryDirectory() as directory:
            archive_path = Path(directory) / "matches.zip"
            write_archive(archive_path)
            analytics = PlayerAnalyticsService.load(archive_path)

        result = analytics.analyze_player("Alice", opponent="Team B")

        self.assertIsNotNone(result)
        self.assertEqual(result["runs"], 5)
        self.assertEqual(result["balls_faced"], 4)
        self.assertEqual(result["fours"], 1)
        self.assertEqual(result["dismissals"], 1)
        self.assertEqual(result["wickets"], 1)
        self.assertEqual(result["legal_balls_bowled"], 1)
        self.assertEqual(result["runs_conceded"], 0)
        self.assertEqual(result["bowling_average"], 0)

    def test_team_metrics_use_team_runs_and_bowler_wicket_attribution(self):
        with TemporaryDirectory() as directory:
            archive_path = Path(directory) / "matches.zip"
            write_archive(archive_path)
            analytics = PlayerAnalyticsService.load(archive_path)

        result = analytics.analyze_team("Team A", season="2024", venue="Sample Ground")

        self.assertIsNotNone(result)
        self.assertEqual(result["matches"], 1)
        self.assertEqual(result["wins"], 1)
        self.assertEqual(result["runs_scored"], 8)
        self.assertEqual(result["wickets_lost"], 1)
        self.assertEqual(result["wickets_taken"], 1)
        self.assertEqual(result["batting_balls"], 3)

    def test_bowling_runs_exclude_byes_and_run_outs_are_not_bowler_wickets(self):
        with TemporaryDirectory() as directory:
            archive_path = Path(directory) / "matches.zip"
            write_archive(archive_path)
            analytics = PlayerAnalyticsService.load(archive_path)

        result = analytics.analyze_player("Bob", opponent="Team A")

        self.assertIsNotNone(result)
        self.assertEqual(result["runs_conceded"], 7)
        self.assertEqual(result["legal_balls_bowled"], 3)
        self.assertEqual(result["wickets"], 0)

    def test_analysis_endpoints_return_options_and_filtered_player_results(self):
        with TemporaryDirectory() as directory:
            archive_path = Path(directory) / "matches.zip"
            write_archive(archive_path)
            with TestClient(
                create_app(analytics_archive_path=archive_path)
            ) as client:
                options = client.get("/api/v1/analysis/options")
                analysis = client.get(
                    "/api/v1/analysis",
                    params={
                        "entity_type": "player",
                        "entity": "Bob",
                        "opponent": "Team A",
                        "phase": "powerplay",
                    },
                )

        self.assertEqual(options.status_code, 200)
        self.assertIn("Alice", options.json()["players"])
        self.assertIn("Sample Ground", options.json()["venues"])
        self.assertEqual(analysis.status_code, 200)
        self.assertEqual(analysis.json()["entity_type"], "player")
        self.assertEqual(analysis.json()["matches"], 1)

    def test_unknown_filtered_entity_returns_clear_not_found_error(self):
        with TemporaryDirectory() as directory:
            archive_path = Path(directory) / "matches.zip"
            write_archive(archive_path)
            with TestClient(
                create_app(analytics_archive_path=archive_path)
            ) as client:
                response = client.get(
                    "/api/v1/analysis",
                    params={"entity_type": "player", "entity": "Missing"},
                )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "analysis_not_found")


if __name__ == "__main__":
    unittest.main()
