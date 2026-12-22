# Verify first-innings forecast data preparation and metrics.

import csv
import tempfile
import unittest
from pathlib import Path

from backend.scripts.forecast_first_innings import (
    absolute_error_quantile,
    calibrate_interval_radii,
    collect_forecast_rows,
    evaluate_interval_coverage,
    forecast_metrics,
    read_first_innings,
    train_forecast_model,
)


class ConstantForecast:
    def predict(self, features):
        return [100.0] * len(features)


class ForecastFirstInningsTests(unittest.TestCase):
    def test_reads_runs_wickets_and_legal_balls_from_deliveries(self):
        with tempfile.TemporaryDirectory() as directory:
            innings_path = Path(directory) / "innings.csv"
            deliveries_path = Path(directory) / "deliveries.csv"
            with innings_path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.DictWriter(
                    output,
                    fieldnames=["match_id", "innings_number", "scheduled_overs"],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "match_id": "match-1",
                        "innings_number": "1",
                        "scheduled_overs": "20",
                    }
                )

            deliveries = []
            for delivery_index in range(1, 38):
                is_wide = delivery_index == 2
                if delivery_index == 4:
                    dismissal_types = "bowled"
                elif delivery_index == 5:
                    dismissal_types = "retired hurt"
                else:
                    dismissal_types = ""
                deliveries.append(
                    {
                        "match_id": "match-1",
                        "innings_number": "1",
                        "delivery_index": delivery_index,
                        "team_runs_added": 2 if is_wide else 1,
                        "dismissal_types": dismissal_types,
                        "is_legal_ball": 0 if is_wide else 1,
                    }
                )

            with deliveries_path.open(
                "w", encoding="utf-8", newline=""
            ) as output:
                writer = csv.DictWriter(
                    output,
                    fieldnames=[
                        "match_id",
                        "innings_number",
                        "delivery_index",
                        "team_runs_added",
                        "dismissal_types",
                        "is_legal_ball",
                    ],
                )
                writer.writeheader()
                writer.writerows(deliveries)

            innings = read_first_innings(
                innings_path,
                deliveries_path,
                {"match-1": "train"},
            )

        checkpoint = innings["match-1"]["checkpoints"][36]
        self.assertEqual(checkpoint["legal_balls_used"], 36)
        self.assertEqual(checkpoint["total_runs"], 38)
        self.assertEqual(checkpoint["wickets_lost"], 1)

    def test_collects_training_rows_at_consistent_checkpoints(self):
        assignments = {
            "test-match": "test",
            "train-match": "train",
        }
        first_innings = {
            "train-match": {
                "final_total": 180,
                "checkpoints": {
                    36: {
                        "total_runs": 50,
                        "wickets_lost": 2,
                        "legal_balls_used": 36,
                    },
                    60: {
                        "total_runs": 90,
                        "wickets_lost": 3,
                        "legal_balls_used": 60,
                    },
                },
            },
            "test-match": {
                "final_total": 150,
                "checkpoints": {
                    36: {
                        "total_runs": 45,
                        "wickets_lost": 1,
                        "legal_balls_used": 36,
                    },
                },
            },
        }

        rows = collect_forecast_rows(first_innings, assignments)

        self.assertEqual(len(rows["train"]), 2)
        self.assertEqual(len(rows["test"]), 1)
        self.assertEqual(rows["train"][0]["checkpoint_balls"], 36)

    def test_uses_actual_legal_balls_when_checkpoint_is_crossed(self):
        first_innings = {
            "match": {
                "final_total": 180,
                "checkpoints": {
                    36: {
                        "total_runs": 53,
                        "wickets_lost": 2,
                        "legal_balls_used": 37,
                    },
                },
            },
        }

        rows = collect_forecast_rows(first_innings, {"match": "train"})

        self.assertEqual(rows["train"][0]["checkpoint_balls"], 36)
        self.assertEqual(rows["train"][0]["legal_balls_used"], 37)

    def test_mae_and_rmse_are_calculated(self):
        metrics = forecast_metrics([100.0, 150.0], [110.0, 140.0])

        self.assertEqual(metrics["observations"], 2)
        self.assertEqual(metrics["mae"], 10.0)
        self.assertEqual(metrics["rmse"], 10.0)

    def test_metrics_reject_mismatched_actual_and_predicted_lengths(self):
        with self.assertRaisesRegex(ValueError, "matching lengths"):
            forecast_metrics([100.0], [100.0, 110.0])

    def test_model_uses_three_forecast_features(self):
        rows = [
            {
                "legal_balls_used": 36,
                "wickets_lost": 2,
                "current_runs": 50,
                "final_total": 180,
            },
            {
                "legal_balls_used": 60,
                "wickets_lost": 3,
                "current_runs": 90,
                "final_total": 180,
            },
            {
                "legal_balls_used": 90,
                "wickets_lost": 4,
                "current_runs": 140,
                "final_total": 180,
            },
        ]

        model = train_forecast_model(rows)

        self.assertEqual(model.n_features_in_, 3)

    def test_interval_quantile_uses_finite_sample_rank(self):
        self.assertEqual(absolute_error_quantile([1.0, 3.0, 2.0, 4.0], 0.6), 3.0)

    def test_interval_calibration_rejects_insufficient_validation_data(self):
        with self.assertRaisesRegex(ValueError, "Not enough validation observations"):
            absolute_error_quantile([2.0], 0.9)

    def test_calibrates_and_measures_interval_coverage(self):
        model = ConstantForecast()
        validation_rows = [
            {
                "checkpoint_balls": 36,
                "legal_balls_used": 36,
                "wickets_lost": 2,
                "current_runs": 50,
                "final_total": 95,
            },
            {
                "checkpoint_balls": 36,
                "legal_balls_used": 36,
                "wickets_lost": 2,
                "current_runs": 51,
                "final_total": 105,
            },
        ]
        test_rows = [
            {
                "match_id": "test-1",
                "checkpoint_balls": 36,
                "legal_balls_used": 36,
                "wickets_lost": 2,
                "current_runs": 50,
                "final_total": 96,
            },
            {
                "match_id": "test-2",
                "checkpoint_balls": 36,
                "legal_balls_used": 36,
                "wickets_lost": 3,
                "current_runs": 52,
                "final_total": 110,
            },
        ]

        radii = calibrate_interval_radii(validation_rows, model, 0.5)
        coverage = evaluate_interval_coverage(test_rows, model, radii, 0.5)

        self.assertEqual(radii, {36: 5.0})
        self.assertEqual(coverage["target_coverage"], 0.5)
        self.assertEqual(coverage["observed_coverage"], 0.5)
        self.assertEqual(coverage["observations"], 2)
        self.assertEqual(coverage["matches"], 2)
        self.assertEqual(coverage["mean_interval_width"], 10.0)


if __name__ == "__main__":
    unittest.main()
