# Test prediction endpoints with the trained model artifacts and cricket terminal rules.

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.api.model_service import (
    DATASET_VERSION,
    ModelArtifact,
    PredictionService,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"


class PredictionApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(create_app(models_dir=MODELS_DIR))
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)

    def test_chase_prediction_returns_probability_and_training_support(self):
        response = self.client.post(
            "/api/v1/chase/predict",
            json={
                "runs_needed": 60,
                "balls_left": 36,
                "wickets_in_hand": 5,
                "scheduled_overs": 20,
                "target_revised": False,
                "super_over": False,
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "estimated")
        self.assertGreaterEqual(body["chasing_team_win_probability"], 0)
        self.assertLessEqual(body["chasing_team_win_probability"], 1)
        self.assertEqual(body["model_version"], "chase-logistic-v1")
        self.assertEqual(
            DATASET_VERSION,
            "cricsheet-ipl-male-2026-12-07-sha256-"
            "96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c",
        )
        self.assertEqual(body["dataset_version"], DATASET_VERSION)
        self.assertEqual(body["support"]["training_matches"], 825)
        self.assertEqual(body["support"]["training_observations"], 95136)

    def test_completed_chase_is_confirmed_by_rules(self):
        response = self.client.post(
            "/api/v1/chase/predict",
            json={
                "runs_needed": 0,
                "balls_left": 0,
                "wickets_in_hand": 0,
                "scheduled_overs": 20,
                "target_revised": False,
                "super_over": False,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "confirmed")
        self.assertEqual(response.json()["confirmed_result"], "chasing_team_won")
        self.assertEqual(response.json()["chasing_team_win_probability"], 1.0)

    def test_completed_defense_win_is_confirmed(self):
        response = self.client.post(
            "/api/v1/chase/predict",
            json={
                "runs_needed": 5,
                "balls_left": 0,
                "wickets_in_hand": 4,
                "scheduled_overs": 20,
                "target_revised": False,
                "super_over": False,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["confirmed_result"], "defending_team_won")
        self.assertEqual(response.json()["chasing_team_win_probability"], 0.0)

    def test_invalid_and_unsupported_chase_requests_use_contract_errors(self):
        invalid = self.client.post(
            "/api/v1/chase/predict",
            json={
                "runs_needed": 60,
                "balls_left": 121,
                "wickets_in_hand": 5,
                "scheduled_overs": 20,
                "target_revised": False,
                "super_over": False,
            },
        )
        unsupported = self.client.post(
            "/api/v1/chase/predict",
            json={
                "runs_needed": 60,
                "balls_left": 36,
                "wickets_in_hand": 5,
                "scheduled_overs": 15,
                "target_revised": False,
                "super_over": False,
            },
        )

        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()["error"]["code"], "invalid_input")
        self.assertEqual(unsupported.status_code, 422)
        self.assertEqual(
            unsupported.json()["error"]["code"], "unsupported_condition"
        )

    def test_forecast_endpoint_supports_checkpoint_and_completed_innings(self):
        estimated = self.client.post(
            "/api/v1/first-innings/forecast",
            json={
                "current_runs": 82,
                "legal_balls_used": 60,
                "wickets_lost": 3,
                "scheduled_overs": 20,
                "super_over": False,
            },
        )
        completed = self.client.post(
            "/api/v1/first-innings/forecast",
            json={
                "current_runs": 172,
                "legal_balls_used": 118,
                "wickets_lost": 10,
                "scheduled_overs": 20,
                "super_over": False,
            },
        )

        self.assertEqual(estimated.status_code, 200)
        self.assertEqual(estimated.json()["status"], "estimated")
        self.assertEqual(estimated.json()["model_version"], "first-innings-linear-v1")
        self.assertGreaterEqual(
            estimated.json()["predicted_final_total"], 82
        )
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.json()["status"], "confirmed")
        self.assertEqual(completed.json()["confirmed_final_total"], 172)
        self.assertEqual(completed.json()["completion_reason"], "all_out")

    def test_forecast_rejects_unsupported_checkpoint(self):
        response = self.client.post(
            "/api/v1/first-innings/forecast",
            json={
                "current_runs": 40,
                "legal_balls_used": 30,
                "wickets_lost": 1,
                "scheduled_overs": 20,
                "super_over": False,
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "unsupported_condition")

    def test_unavailable_models_return_a_contract_503(self):
        with TemporaryDirectory() as models_directory:
            with TestClient(create_app(models_dir=Path(models_directory))) as client:
                response = client.post(
                    "/api/v1/chase/predict",
                    json={
                        "runs_needed": 60,
                        "balls_left": 36,
                        "wickets_in_hand": 5,
                        "scheduled_overs": 20,
                        "target_revised": False,
                        "super_over": False,
                    },
                )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "model_unavailable")

    def test_valid_request_without_model_training_evidence_is_unavailable(self):
        service = PredictionService(
            chase=ModelArtifact(
                estimator=None,
                model_version="chase-logistic-v1",
                training_matches=0,
                training_observations=0,
            ),
            first_innings=ModelArtifact(
                estimator=None,
                model_version="first-innings-linear-v1",
                training_matches=None,
                training_observations=0,
                checkpoints_balls=(36, 60, 90),
            ),
        )
        with TestClient(create_app(prediction_service=service)) as client:
            response = client.post(
                "/api/v1/chase/predict",
                json={
                    "runs_needed": 60,
                    "balls_left": 36,
                    "wickets_in_hand": 5,
                    "scheduled_overs": 20,
                    "target_revised": False,
                    "super_over": False,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "unavailable")
        self.assertEqual(response.json()["reason"], "insufficient_evidence")

