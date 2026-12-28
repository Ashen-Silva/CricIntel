# Check that the OpenAPI contract exposes both prediction flows and their error cases.

import json
from pathlib import Path
import unittest

from backend.api.main import create_app


CONTRACT_PATH = Path(__file__).resolve().parents[1] / "openapi.json"


class ApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        cls.generated_contract = create_app().openapi()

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

    def test_defines_chase_simulation_operation(self):
        path = "/api/v1/chase/simulate"
        self.assertIn(path, self.contract["paths"])
        self.assertEqual(
            self.contract["paths"][path]["post"],
            self.generated_contract["paths"][path]["post"],
        )
        request = self.contract["components"]["schemas"][
            "ChaseSimulationRequest"
        ]
        generated_request_name = self.generated_contract["paths"][path]["post"][
            "requestBody"
        ]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
        generated_request = self.generated_contract["components"]["schemas"][
            generated_request_name
        ]
        self.assertEqual(request["required"], generated_request["required"])
        self.assertEqual(
            set(request["properties"]),
            set(generated_request["properties"]),
        )
        self.assertTrue(
            {
                "runs_needed",
                "balls_left",
                "wickets_in_hand",
                "scheduled_overs",
                "target_revised",
                "super_over",
                "simulation_counts",
                "seed",
            }.issubset(request["properties"])
        )
        self.assertIn(
            "dataset_version",
            self.contract["components"]["schemas"][
                "ChaseSimulationResponse"
            ]["properties"],
        )

    def test_defines_player_and_team_analysis_operations(self):
        paths = self.contract["paths"]
        for path in ("/api/v1/analysis/options", "/api/v1/analysis"):
            with self.subTest(path=path):
                self.assertIn(path, paths)
                self.assertIn("get", paths[path])
                self.assertEqual(
                    paths[path]["get"],
                    self.generated_contract["paths"][path]["get"],
                )
        schemas = self.contract["components"]["schemas"]
        self.assertIn("AnalysisOptionsResponse", schemas)
        self.assertIn("PlayerAnalysisResponse", schemas)
        self.assertIn("TeamAnalysisResponse", schemas)
        error_codes = schemas["ApiErrorResponse"]["properties"]["error"][
            "properties"
        ]["code"]["enum"]
        self.assertIn("analysis_unavailable", error_codes)
        self.assertIn("analysis_not_found", error_codes)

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

    def test_prediction_contract_matches_fastapi_request_and_response_shapes(self):
        prediction_paths = (
            "/api/v1/chase/predict",
            "/api/v1/first-innings/forecast",
        )
        for path in prediction_paths:
            with self.subTest(path=path):
                documented = self.contract["paths"][path]["post"]
                generated = self.generated_contract["paths"][path]["post"]
                self.assertEqual(
                    set(documented["responses"]),
                    set(generated["responses"]),
                )
                documented_request = documented["requestBody"]["content"][
                    "application/json"
                ]["schema"]["$ref"].rsplit("/", 1)[-1]
                generated_request = generated["requestBody"]["content"][
                    "application/json"
                ]["schema"]["$ref"].rsplit("/", 1)[-1]
                documented_schema = self.contract["components"]["schemas"][
                    documented_request
                ]
                generated_schema = self.generated_contract["components"]["schemas"][
                    generated_request
                ]
                self.assertEqual(documented_schema["required"], generated_schema["required"])
                self.assertEqual(
                    set(documented_schema["properties"]),
                    set(generated_schema["properties"]),
                )

    def test_estimates_and_errors_include_version_support_and_known_codes(self):
        schemas = self.contract["components"]["schemas"]
        expected_responses = {
            "/api/v1/chase/predict": {
                "EstimatedChaseResponse",
                "ConfirmedChaseResponse",
                "UnavailableChaseResponse",
            },
            "/api/v1/first-innings/forecast": {
                "EstimatedForecastResponse",
                "ConfirmedForecastResponse",
                "UnavailableForecastResponse",
            },
        }
        for path, expected in expected_responses.items():
            response = self.contract["paths"][path]["post"]["responses"]["200"][
                "content"
            ]["application/json"]["schema"]["oneOf"]
            actual = {
                item["$ref"].rsplit("/", 1)[-1]
                for item in response
            }
            self.assertEqual(actual, expected)
            for schema_name in expected:
                properties = schemas[schema_name]["properties"]
                self.assertTrue(
                    {"model_version", "dataset_version", "support"}.issubset(
                        properties
                    )
                )

        error_codes = schemas["ApiErrorResponse"]["properties"]["error"][
            "properties"
        ]["code"]["enum"]
        self.assertEqual(
            set(error_codes),
            {
                "invalid_input",
                "unsupported_condition",
                "model_unavailable",
                "dataset_unavailable",
                "match_not_found",
                "analysis_unavailable",
                "analysis_not_found",
                "simulation_unavailable",
            },
        )

