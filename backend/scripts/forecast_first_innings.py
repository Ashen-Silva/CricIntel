# Compare a current-run-rate forecast with a training-only linear first-innings forecast.

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import joblib
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


CHECKPOINT_BALLS = (36, 60, 90)
MODEL_VERSION = "first-innings-linear-v1"
INTERVAL_COVERAGE = 0.9


def read_split_assignments(splits_path: Path) -> dict[str, dict[str, str]]:
    with splits_path.open(encoding="utf-8", newline="") as splits_file:
        reader = csv.DictReader(splits_file)
        required = {"match_id", "split"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Splits CSV is missing columns: {', '.join(sorted(missing))}"
            )

        assignments = {}
        for row in reader:
            match_id = row["match_id"]
            if not match_id:
                raise ValueError("Splits CSV contains an empty match_id.")
            if match_id in assignments:
                raise ValueError(f"Duplicate match_id in splits CSV: {match_id}")
            if row["split"] not in {"train", "validation", "test"}:
                raise ValueError(
                    f"Match {match_id} has an invalid split: {row['split']}"
                )
            assignments[match_id] = row["split"]
    return assignments


def read_first_innings(
    innings_path: Path,
    deliveries_path: Path,
    assignments: dict[str, str],
) -> dict[str, dict]:
    first_innings_ids = set()
    with innings_path.open(encoding="utf-8", newline="") as innings_file:
        reader = csv.DictReader(innings_file)
        required = {"match_id", "innings_number", "scheduled_overs"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Innings CSV is missing columns: {', '.join(sorted(missing))}"
            )
        for row in reader:
            match_id = row["match_id"]
            if (
                row["innings_number"] == "1"
                and match_id in assignments
                and row["scheduled_overs"] == "20"
            ):
                first_innings_ids.add(match_id)

    deliveries_by_match = {match_id: [] for match_id in first_innings_ids}
    with deliveries_path.open(encoding="utf-8", newline="") as deliveries_file:
        reader = csv.DictReader(deliveries_file)
        required = {
            "match_id",
            "innings_number",
            "delivery_index",
            "team_runs_added",
            "dismissal_types",
            "is_legal_ball",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Deliveries CSV is missing columns: {', '.join(sorted(missing))}"
            )
        for line_number, row in enumerate(reader, start=2):
            match_id = row["match_id"]
            if (
                row["innings_number"] != "1"
                or match_id not in first_innings_ids
            ):
                continue
            try:
                delivery_index = int(row["delivery_index"])
                team_runs_added = int(row["team_runs_added"])
                is_legal_ball = int(row["is_legal_ball"])
            except ValueError as error:
                raise ValueError(
                    f"Delivery row {line_number} has invalid numeric values."
                ) from error
            if delivery_index < 1 or team_runs_added < 0 or is_legal_ball not in {0, 1}:
                raise ValueError(
                    f"Delivery row {line_number} has invalid delivery values."
                )
            deliveries_by_match[match_id].append(
                {
                    "delivery_index": delivery_index,
                    "team_runs_added": team_runs_added,
                    "dismissal_types": row["dismissal_types"],
                    "is_legal_ball": is_legal_ball,
                }
            )

    first_innings = {}
    for match_id, deliveries in deliveries_by_match.items():
        deliveries.sort(key=lambda row: row["delivery_index"])
        delivery_indexes = [row["delivery_index"] for row in deliveries]
        if delivery_indexes != list(range(1, len(deliveries) + 1)):
            raise ValueError(
                f"Match {match_id} has missing or duplicate first-innings delivery indexes."
            )

        total_runs = 0
        wickets_lost = 0
        legal_balls_used = 0
        checkpoints = {}
        for delivery in deliveries:
            total_runs += delivery["team_runs_added"]
            dismissal_types = [
                kind.strip()
                for kind in delivery["dismissal_types"].split(",")
                if kind.strip()
            ]
            wickets_lost += sum(
                dismissal_type != "retired hurt"
                for dismissal_type in dismissal_types
            )
            legal_balls_used += delivery["is_legal_ball"]

            for checkpoint in CHECKPOINT_BALLS:
                if (
                    checkpoint not in checkpoints
                    and legal_balls_used >= checkpoint
                ):
                    checkpoints[checkpoint] = {
                        "total_runs": total_runs,
                        "wickets_lost": wickets_lost,
                        "legal_balls_used": legal_balls_used,
                    }

        first_innings[match_id] = {
            "final_total": total_runs,
            "checkpoints": checkpoints,
        }
    return first_innings


def collect_forecast_rows(
    first_innings: dict[str, dict],
    assignments: dict[str, str],
) -> dict[str, list[dict]]:
    rows = {split: [] for split in ("train", "validation", "test")}
    for match_id, innings in first_innings.items():
        split = assignments.get(match_id)
        if split not in rows:
            continue
        for checkpoint, state in innings["checkpoints"].items():
            if state["legal_balls_used"] != checkpoint:
                raise ValueError(
                    f"Match {match_id} has an inconsistent state for the "
                    f"{checkpoint}-ball checkpoint."
                )
            balls_used = state["legal_balls_used"]
            current_runs = state["total_runs"]
            if balls_used <= 0:
                continue
            rows[split].append(
                {
                    "match_id": match_id,
                    "checkpoint_balls": checkpoint,
                    "legal_balls_used": balls_used,
                    "wickets_lost": state["wickets_lost"],
                    "current_runs": current_runs,
                    "final_total": innings["final_total"],
                }
            )
    return rows


def train_forecast_model(rows: list[dict]) -> Pipeline:
    if len(rows) < 2:
        raise ValueError("At least two training forecast observations are required.")
    features = [
        [
            row["legal_balls_used"],
            row["wickets_lost"],
            row["current_runs"],
        ]
        for row in rows
    ]
    targets = [row["final_total"] for row in rows]
    model = Pipeline(
        [
            ("scale", StandardScaler()),
            ("ridge", Ridge(alpha=1.0)),
        ]
    )
    model.fit(features, targets)
    return model


def forecast_metrics(actual: list[float], predicted: list[float]) -> dict:
    if not actual:
        raise ValueError("Cannot calculate forecast metrics without observations.")
    if len(actual) != len(predicted):
        raise ValueError("Actual and predicted totals must have matching lengths.")
    errors = [
        predicted_value - actual_value
        for actual_value, predicted_value in zip(actual, predicted)
    ]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = (
        sum(error * error for error in errors) / len(errors)
    ) ** 0.5
    return {
        "observations": len(actual),
        "mae": mae,
        "rmse": rmse,
    }


def predict_forecast(row: dict, model: Pipeline) -> float:
    return float(
        model.predict(
            [[
                row["legal_balls_used"],
                row["wickets_lost"],
                row["current_runs"],
            ]]
        )[0]
    )


def absolute_error_quantile(
    residuals: list[float], target_coverage: float
) -> float:
    if not 0 < target_coverage < 1:
        raise ValueError("Target interval coverage must be between 0 and 1.")
    if not residuals:
        raise ValueError(
            "Cannot calibrate an interval without validation residuals."
        )

    rank = math.ceil((len(residuals) + 1) * target_coverage)
    if rank > len(residuals):
        raise ValueError(
            "Not enough validation observations for the requested interval coverage."
        )
    return sorted(residuals)[rank - 1]


def calibrate_interval_radii(
    rows: list[dict],
    model: Pipeline,
    target_coverage: float = INTERVAL_COVERAGE,
) -> dict[int, float]:
    residuals_by_checkpoint: dict[int, list[float]] = {}
    for row in rows:
        prediction = predict_forecast(row, model)
        residuals_by_checkpoint.setdefault(row["checkpoint_balls"], []).append(
            abs(row["final_total"] - prediction)
        )
    if not residuals_by_checkpoint:
        raise ValueError(
            "No validation observations are available for interval calibration."
        )

    return {
        checkpoint: absolute_error_quantile(residuals, target_coverage)
        for checkpoint, residuals in residuals_by_checkpoint.items()
    }


def evaluate_interval_coverage(
    rows: list[dict],
    model: Pipeline,
    interval_radii: dict[int, float],
    target_coverage: float = INTERVAL_COVERAGE,
) -> dict:
    if not rows:
        raise ValueError(
            "No held-out observations are available for interval evaluation."
        )

    covered = 0
    widths = []
    match_ids = set()
    for row in rows:
        checkpoint = row["checkpoint_balls"]
        if checkpoint not in interval_radii:
            raise ValueError(
                f"No validation interval was calibrated for checkpoint {checkpoint}."
            )
        prediction = predict_forecast(row, model)
        radius = interval_radii[checkpoint]
        lower_bound = max(0.0, prediction - radius)
        upper_bound = prediction + radius
        covered += lower_bound <= row["final_total"] <= upper_bound
        widths.append(upper_bound - lower_bound)
        match_ids.add(row["match_id"])

    return {
        "target_coverage": target_coverage,
        "observed_coverage": covered / len(rows),
        "observations": len(rows),
        "matches": len(match_ids),
        "mean_interval_width": sum(widths) / len(widths),
    }


def evaluate_forecast(
    rows: list[dict],
    model: Pipeline,
) -> dict:
    if not rows:
        raise ValueError("No held-out forecast observations are available.")

    actual = [row["final_total"] for row in rows]
    baseline_predictions = [
        row["current_runs"] * 120.0 / row["legal_balls_used"]
        for row in rows
    ]
    model_predictions = [
        predict_forecast(row, model)
        for row in rows
    ]
    match_count = len({row["match_id"] for row in rows})
    return {
        "matches": match_count,
        "baseline": forecast_metrics(actual, baseline_predictions),
        "model": forecast_metrics(actual, model_predictions),
    }


def main() -> None:
    project_root = PROJECT_ROOT
    parser = argparse.ArgumentParser(
        description="Forecast first-innings totals and compare with current run rate."
    )
    parser.add_argument(
        "--innings-path",
        type=Path,
        default=project_root / "data" / "processed" / "innings.csv",
    )
    parser.add_argument(
        "--deliveries-path",
        type=Path,
        default=project_root / "data" / "processed" / "deliveries.csv",
    )
    parser.add_argument(
        "--splits-path",
        type=Path,
        default=project_root / "data" / "processed" / "match_splits.csv",
    )
    parser.add_argument(
        "--model-output",
        type=Path,
        default=project_root / "models" / "first_innings_forecast.joblib",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=project_root / "models" / "first_innings_forecast.json",
    )
    args = parser.parse_args()

    for path, description in (
        (args.innings_path, "Innings CSV"),
        (args.deliveries_path, "Deliveries CSV"),
        (args.splits_path, "Match splits CSV"),
    ):
        if not path.is_file():
            parser.error(f"{description} not found: {path}")

    try:
        assignments = read_split_assignments(args.splits_path)
        first_innings = read_first_innings(
            args.innings_path,
            args.deliveries_path,
            assignments,
        )
        rows = collect_forecast_rows(first_innings, assignments)
        model = train_forecast_model(rows["train"])
        interval_radii = calibrate_interval_radii(
            rows["validation"],
            model,
        )
        interval_coverage_by_checkpoint = {}
        checkpoints = {}
        for checkpoint in CHECKPOINT_BALLS:
            checkpoint_rows = [
                row
                for row in rows["test"]
                if row["checkpoint_balls"] == checkpoint
            ]
            if checkpoint_rows:
                checkpoints[str(checkpoint)] = evaluate_forecast(
                    checkpoint_rows,
                    model,
                )
                interval_coverage_by_checkpoint[str(checkpoint)] = (
                    evaluate_interval_coverage(
                        checkpoint_rows,
                        model,
                        interval_radii,
                    )
                )
        overall = evaluate_forecast(rows["test"], model)
        interval_coverage_overall = evaluate_interval_coverage(
            rows["test"],
            model,
            interval_radii,
        )
    except ValueError as error:
        parser.error(str(error))

    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    args.report_output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.model_output)

    report = {
        "model_version": MODEL_VERSION,
        "target": "final first-innings total",
        "features": [
            "legal_balls_used",
            "wickets_lost",
            "current_runs",
        ],
        "estimator": "Ridge",
        "preprocessing": "StandardScaler fitted on training observations",
        "settings": {
            "alpha": 1.0,
        },
        "checkpoints_balls": list(CHECKPOINT_BALLS),
        "training_matches": len({row["match_id"] for row in rows["train"]}),
        "training_observations": len(rows["train"]),
        "test_observations": len(rows["test"]),
        "test_matches": len({row["match_id"] for row in rows["test"]}),
        "overall": overall,
        "by_checkpoint": checkpoints,
        "prediction_intervals": {
            "method": "split conformal intervals using absolute validation residuals",
            "calibration_split": "validation",
            "target_coverage": INTERVAL_COVERAGE,
            "radii_by_checkpoint": {
                str(checkpoint): radius
                for checkpoint, radius in interval_radii.items()
            },
            "test_coverage": interval_coverage_overall,
            "test_coverage_by_checkpoint": interval_coverage_by_checkpoint,
        },
    }
    args.report_output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"Trained first-innings forecast on {len(rows['train']):,} "
        f"training observations"
    )
    print(
        f"Evaluated {len(rows['test']):,} test observations "
        f"from {len({row['match_id'] for row in rows['test']}):,} test matches"
    )
    for name in ("baseline", "model"):
        metrics = overall[name]
        print(
            f"{name}: MAE={metrics['mae']:.2f}, RMSE={metrics['rmse']:.2f}"
        )
    print(
        f"90% interval test coverage: "
        f"{interval_coverage_overall['observed_coverage']:.2%} "
        f"({interval_coverage_overall['observations']:,} observations)"
    )
    print(f"Saved model to {args.model_output}")
    print(f"Saved report to {args.report_output}")


if __name__ == "__main__":
    main()
