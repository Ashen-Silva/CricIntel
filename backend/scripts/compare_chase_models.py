# Compare the historical baseline and logistic chase model on held-out test matches.

import argparse
import csv
import json
import sys
from pathlib import Path

import joblib
from sklearn.metrics import brier_score_loss, log_loss

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.scripts.win_rate_baseline import (
    collect_group_members,
    read_split_assignments,
    choose_baseline,
)


FEATURE_NAMES = ("runs_needed", "balls_left", "wickets_in_hand")
CALIBRATION_BINS = 10


def metric_values(outcomes: list[int], probabilities: list[float]) -> dict:
    if not outcomes:
        raise ValueError("Cannot calculate metrics without observations.")
    clipped = [min(1.0 - 1e-15, max(1e-15, probability)) for probability in probabilities]
    return {
        "observations": len(outcomes),
        "brier_score": brier_score_loss(outcomes, probabilities),
        "log_loss": log_loss(outcomes, clipped, labels=[0, 1]),
    }


def calibration_report(
    outcomes: list[int], probabilities: list[float], bin_count: int = CALIBRATION_BINS
) -> list[dict]:
    buckets = [[] for _ in range(bin_count)]
    for outcome, probability in zip(outcomes, probabilities):
        bounded = min(1.0, max(0.0, probability))
        bucket = min(bin_count - 1, int(bounded * bin_count))
        buckets[bucket].append((outcome, probability))

    report = []
    for bucket_index, rows in enumerate(buckets):
        if not rows:
            continue
        report.append(
            {
                "probability_bin": (
                    f"{bucket_index / bin_count:.1f}-"
                    f"{(bucket_index + 1) / bin_count:.1f}"
                ),
                "observations": len(rows),
                "mean_predicted_probability": sum(
                    probability for _, probability in rows
                ) / len(rows),
                "observed_win_rate": sum(outcome for outcome, _ in rows) / len(rows),
                "limited_support": len(rows) < 30,
            }
        )
    return report


def stage_name(balls_left: int) -> str:
    if balls_left >= 72:
        return "opening"
    if balls_left >= 48:
        return "middle"
    if balls_left >= 24:
        return "death"
    return "final"


def collect_test_observations(
    chase_states_path: Path,
    assignments: dict[str, dict[str, str]],
) -> list[dict]:
    observations = []
    with chase_states_path.open(encoding="utf-8", newline="") as states_file:
        reader = csv.DictReader(states_file)
        required = {
            "match_id",
            "runs_needed",
            "balls_left",
            "wickets_in_hand",
            "chase_status",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Chase-state CSV is missing columns: {', '.join(sorted(missing))}"
            )

        for line_number, row in enumerate(reader, start=2):
            match_id = row["match_id"]
            if match_id not in assignments:
                raise ValueError(
                    f"Chase-state row {line_number} has no match split: {match_id}"
                )
            if assignments[match_id]["split"] != "test":
                continue
            if row["chase_status"] != "In progress":
                continue
            try:
                state = [int(row[name]) for name in FEATURE_NAMES]
            except ValueError as error:
                raise ValueError(
                    f"Chase-state row {line_number} has invalid numeric state values."
                ) from error
            if any(value < 0 for value in state):
                raise ValueError(
                    f"Chase-state row {line_number} has negative state values."
                )
            observations.append(
                {
                    "match_id": match_id,
                    "outcome": int(assignments[match_id]["outcome"]),
                    "features": state,
                    "stage": stage_name(state[1]),
                }
            )
    if not observations:
        raise ValueError("No in-progress test observations are available.")
    return observations


def compare_observations(
    observations: list[dict],
    model,
    baseline_probability: float,
) -> dict:
    outcomes = [row["outcome"] for row in observations]
    model_probabilities = [
        float(model.predict_proba([row["features"]])[0][1])
        for row in observations
    ]
    baseline_probabilities = [baseline_probability] * len(observations)

    overall = {
        "baseline": metric_values(outcomes, baseline_probabilities),
        "logistic": metric_values(outcomes, model_probabilities),
    }
    stage_metrics = {}
    for stage in ("opening", "middle", "death", "final"):
        rows = [row for row in observations if row["stage"] == stage]
        if not rows:
            continue
        stage_outcomes = [row["outcome"] for row in rows]
        stage_model = [
            float(model.predict_proba([row["features"]])[0][1])
            for row in rows
        ]
        stage_metrics[stage] = {
            "baseline": metric_values(
                stage_outcomes,
                [baseline_probability] * len(rows),
            ),
            "logistic": metric_values(stage_outcomes, stage_model),
        }

    return {
        "overall": overall,
        "calibration": {
            "baseline": calibration_report(outcomes, baseline_probabilities),
            "logistic": calibration_report(outcomes, model_probabilities),
        },
        "stages": stage_metrics,
    }


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Compare the baseline and logistic model on test matches."
    )
    parser.add_argument(
        "--chase-states-path",
        type=Path,
        default=project_root / "data" / "processed" / "chase_states.csv",
    )
    parser.add_argument(
        "--splits-path",
        type=Path,
        default=project_root / "data" / "processed" / "match_splits.csv",
    )
    parser.add_argument(
        "--model-path",
        type=Path,
        default=project_root / "models" / "chase_win_probability.joblib",
    )
    parser.add_argument(
        "--output-path",
        type=Path,
        default=project_root / "models" / "chase_model_comparison.json",
    )
    args = parser.parse_args()

    for path, description in (
        (args.chase_states_path, "Chase-state CSV"),
        (args.splits_path, "Match splits CSV"),
        (args.model_path, "Model artifact"),
    ):
        if not path.is_file():
            parser.error(f"{description} not found: {path}")

    try:
        assignments = read_split_assignments(args.splits_path)
        members = collect_group_members(args.chase_states_path, assignments)
        baseline = choose_baseline(members, assignments)
        selected_group = baseline["selected_group"]
        baseline_probability = baseline["training"][selected_group]["win_rate"]
        if baseline_probability is None:
            raise ValueError("The selected baseline has no win-rate estimate.")
        observations = collect_test_observations(
            args.chase_states_path, assignments
        )
        model = joblib.load(args.model_path)
        comparison = compare_observations(
            observations, model, baseline_probability
        )
    except (ValueError, OSError) as error:
        parser.error(str(error))

    test_match_ids = {row["match_id"] for row in observations}
    test_wins = sum(
        int(assignments[match_id]["outcome"]) == 1
        for match_id in test_match_ids
    )
    report = {
        "model_version": "chase-logistic-v1",
        "baseline": {
            "selected_group": selected_group,
            "training_match_support": baseline["training"][selected_group],
            "win_probability": baseline_probability,
        },
        "evaluation": {
            "split": "test",
            "distinct_matches": len(test_match_ids),
            "wins": test_wins,
            "losses": len(test_match_ids) - test_wins,
            "observation_count": len(observations),
        },
        "comparison": comparison,
    }

    args.output_path.parent.mkdir(parents=True, exist_ok=True)
    args.output_path.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"Compared baseline and logistic model on "
        f"{len(test_match_ids):,} test matches "
        f"({len(observations):,} in-progress observations)"
    )
    print(
        f"Selected baseline: {selected_group}, "
        f"{baseline_probability:.2%}"
    )
    for name in ("baseline", "logistic"):
        metrics = comparison["overall"][name]
        print(
            f"{name}: Brier={metrics['brier_score']:.4f}, "
            f"log loss={metrics['log_loss']:.4f}"
        )
    print(f"Saved comparison report to {args.output_path}")


if __name__ == "__main__":
    main()
