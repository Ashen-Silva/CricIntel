# Verify model-comparison metrics and calibration behavior.

import unittest

from backend.scripts.compare_chase_models import (
    calibration_report,
    metric_values,
    stage_name,
)


class CompareChaseModelsTests(unittest.TestCase):
    def test_metrics_are_calculated_for_test_labels(self):
        metrics = metric_values([1, 0, 1], [0.8, 0.2, 0.6])

        self.assertEqual(metrics["observations"], 3)
        self.assertGreaterEqual(metrics["brier_score"], 0.0)
        self.assertGreater(metrics["log_loss"], 0.0)

    def test_calibration_reports_support_and_observed_rate(self):
        report = calibration_report(
            [1, 1, 0, 0],
            [0.65, 0.75, 0.15, 0.25],
            bin_count=10,
        )

        self.assertGreater(len(report), 0)
        self.assertTrue(all("limited_support" in bucket for bucket in report))
        self.assertTrue(all(bucket["limited_support"] for bucket in report))

    def test_stage_buckets_cover_chase_phases(self):
        self.assertEqual(stage_name(100), "opening")
        self.assertEqual(stage_name(60), "middle")
        self.assertEqual(stage_name(36), "death")
        self.assertEqual(stage_name(12), "final")


if __name__ == "__main__":
    unittest.main()
