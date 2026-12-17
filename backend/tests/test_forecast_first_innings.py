# Verify first-innings forecast data preparation and metrics.

import unittest

from backend.scripts.forecast_first_innings import (
    absolute_error_quantile,
    calibrate_interval_radii,
    collect_forecast_rows,
    evaluate_interval_coverage,
    forecast_metrics,
    train_forecast_model,
)


class ConstantForecast:
    def predict(self, features):
        return [100.0] * len(features)


class ForecastFirstInningsTests(unittest.TestCase):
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

    def test_mae_and_rmse_are_calculated(self):
        metrics = forecast_metrics([100.0, 150.0], [110.0, 140.0])

        self.assertEqual(metrics["observations"], 2)
        self.assertEqual(metrics["mae"], 10.0)
        self.assertEqual(metrics["rmse"], 10.0)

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
