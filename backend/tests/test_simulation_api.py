import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.api.model_service import DATASET_VERSION
from backend.api.replay_service import ReplayService
from backend.api.simulator_service import (
    ChaseSimulator,
    DeliveryTransition,
)


class ChaseSimulationApiTests(unittest.TestCase):
    def setUp(self):
        transitions = [
            DeliveryTransition(
                runs_needed=2,
                balls_left=1,
                wickets_in_hand=1,
                runs_added=2,
                wickets_lost=0,
                legal_balls_used=1,
                required_run_rate=12.0,
            ),
            DeliveryTransition(
                runs_needed=2,
                balls_left=1,
                wickets_in_hand=1,
                runs_added=0,
                wickets_lost=1,
                legal_balls_used=1,
                required_run_rate=12.0,
            ),
        ] * 30
        self.simulator = ChaseSimulator(transitions, training_matches=30)
        self.client_context = TestClient(
            create_app(
                replay_service=ReplayService({}),
                chase_simulator=self.simulator,
            )
        )
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)

    def test_simulation_returns_reproducible_checkpoint_outcomes(self):
        payload = {
            "runs_needed": 2,
            "balls_left": 1,
            "wickets_in_hand": 1,
            "scheduled_overs": 20,
            "target_revised": False,
            "super_over": False,
            "simulation_counts": [100, 500],
            "seed": 17,
        }

        first = self.client.post("/api/v1/chase/simulate", json=payload)
        second = self.client.post("/api/v1/chase/simulate", json=payload)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), second.json())
        body = first.json()
        self.assertEqual(body["method"], "historical_transition_resampling")
        self.assertEqual(body["dataset_version"], DATASET_VERSION)
        self.assertEqual(body["reference_training_matches"], 30)
        self.assertEqual(body["checkpoints"][-1]["simulations"], 500)

    def test_terminal_or_invalid_simulation_states_are_rejected(self):
        response = self.client.post(
            "/api/v1/chase/simulate",
            json={
                "runs_needed": 0,
                "balls_left": 36,
                "wickets_in_hand": 5,
                "scheduled_overs": 20,
                "target_revised": False,
                "super_over": False,
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "invalid_input")

    def test_missing_transition_data_returns_service_unavailable(self):
        with TemporaryDirectory() as directory:
            client = TestClient(
                create_app(
                    replay_service=ReplayService({}),
                    data_dir=Path(directory),
                )
            )
            with client:
                response = client.post(
                    "/api/v1/chase/simulate",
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
        self.assertEqual(
            response.json()["error"]["code"],
            "simulation_unavailable",
        )

    def test_non_increasing_simulation_counts_are_rejected(self):
        response = self.client.post(
            "/api/v1/chase/simulate",
            json={
                "runs_needed": 60,
                "balls_left": 36,
                "wickets_in_hand": 5,
                "scheduled_overs": 20,
                "target_revised": False,
                "super_over": False,
                "simulation_counts": [1000, 100],
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "invalid_input")

    def test_shortened_chase_is_rejected_as_unsupported(self):
        response = self.client.post(
            "/api/v1/chase/simulate",
            json={
                "runs_needed": 60,
                "balls_left": 36,
                "wickets_in_hand": 5,
                "scheduled_overs": 15,
                "target_revised": False,
                "super_over": False,
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["error"]["code"],
            "unsupported_condition",
        )


if __name__ == "__main__":
    unittest.main()
