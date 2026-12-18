# Check that the OpenAPI contract exposes both prediction flows and their error cases.

import json
from pathlib import Path
import unittest


CONTRACT_PATH = Path(__file__).resolve().parents[1] / "openapi.json"


class ApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    def test_defines_chase_and_first_innings_operations(self):
        paths = self.contract["paths"]

        self.assertIn("/api/v1/chase/predict", paths)
        self.assertIn("/api/v1/first-innings/forecast", paths)
        self.assertIn("post", paths["/api/v1/chase/predict"])
        self.assertIn("post", paths["/api/v1/first-innings/forecast"])

    def test_defines_historical_replay_operations(self):
        paths = self.contract["paths"]

        self.assertIn("/api/v1/replay/matches", paths)
        self.assertIn("/api/v1/replay/matches/{match_id}", paths)
        self.assertIn("get", paths["/api/v1/replay/matches"])
        self.assertIn("get", paths["/api/v1/replay/matches/{match_id}"])
        schemas = self.contract["components"]["schemas"]
        replay_delivery = schemas["ReplayDeliveryResponse"]
        self.assertIn("win_probability", replay_delivery["required"])
        self.assertEqual(
            replay_delivery["properties"]["status"]["enum"],
            ["estimated", "confirmed", "unavailable"],
        )

    def test_chase_contract_includes_state_and_terminal_response_schemas(self):
        schemas = self.contract["components"]["schemas"]
        request = schemas["ChasePredictionRequest"]

        self.assertTrue(
            {
                "runs_needed",
                "balls_left",
                "wickets_in_hand",
                "scheduled_overs",
                "target_revised",
                "super_over",
            }.issubset(request["required"])
        )
        self.assertIn("ConfirmedChaseResponse", str(
            self.contract["paths"]["/api/v1/chase/predict"]["post"]["responses"]["200"]
        ))

    def test_forecast_contract_covers_checkpoints_and_unavailable_response(self):
        schemas = self.contract["components"]["schemas"]
        request = schemas["FirstInningsForecastRequest"]
        description = request["properties"]["legal_balls_used"]["description"]

        self.assertIn("36, 60, and 90", description)
        self.assertEqual(
            schemas["UnavailableForecastResponse"]["properties"]["reason"]["const"],
            "insufficient_evidence",
        )
        self.assertEqual(
            schemas["ModelSupport"]["required"],
            ["training_matches", "training_observations"],
        )

