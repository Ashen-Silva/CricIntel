# Verify training-only logistic-model preparation and fitting.

import csv
import tempfile
import unittest
from pathlib import Path

from backend.scripts.train_chase_model import (
    collect_training_observations,
    train_chase_model,
)


class TrainChaseModelTests(unittest.TestCase):
    def test_only_training_in_progress_states_are_used(self):
        assignments = {
            "t1": {"split": "train", "outcome": 1},
            "t2": {"split": "train", "outcome": 0},
            "v1": {"split": "validation", "outcome": 1},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "chase_states.csv"
            with path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.DictWriter(
                    output,
                    fieldnames=[
                        "match_id",
                        "runs_needed",
                        "balls_left",
                        "wickets_in_hand",
                        "chase_status",
                    ],
                )
                writer.writeheader()
                writer.writerows(
                    [
                        {
                            "match_id": "t1",
                            "runs_needed": "60",
                            "balls_left": "36",
                            "wickets_in_hand": "5",
                            "chase_status": "In progress",
                        },
                        {
                            "match_id": "t1",
                            "runs_needed": "20",
                            "balls_left": "10",
                            "wickets_in_hand": "5",
                            "chase_status": "Target reached",
                        },
                        {
                            "match_id": "t2",
                            "runs_needed": "80",
                            "balls_left": "40",
                            "wickets_in_hand": "4",
                            "chase_status": "In progress",
                        },
                        {
                            "match_id": "v1",
                            "runs_needed": "50",
                            "balls_left": "30",
                            "wickets_in_hand": "6",
                            "chase_status": "In progress",
                        },
                    ]
                )

            features, outcomes, match_ids = collect_training_observations(
                path, assignments
            )

        self.assertEqual(features, [[60.0, 36.0, 5.0], [80.0, 40.0, 4.0]])
        self.assertEqual(outcomes, [1, 0])
        self.assertEqual(match_ids, {"t1", "t2"})

    def test_fits_logistic_model_on_three_features(self):
        features = [
            [20.0, 30.0, 9.0],
            [30.0, 25.0, 8.0],
            [100.0, 40.0, 4.0],
            [120.0, 35.0, 3.0],
        ]
        outcomes = [1, 1, 0, 0]

        model = train_chase_model(features, outcomes)
        probability = model.predict_proba([[60.0, 36.0, 5.0]])[0][1]

        self.assertGreaterEqual(probability, 0.0)
        self.assertLessEqual(probability, 1.0)
        self.assertEqual(model.n_features_in_, 3)


if __name__ == "__main__":
    unittest.main()
