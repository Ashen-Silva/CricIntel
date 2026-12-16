# Train the first chronological logistic-regression chase win-probability model.

import argparse
import csv
import json
from pathlib import Path

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


FEATURE_NAMES = ("runs_needed", "balls_left", "wickets_in_hand")
MODEL_VERSION = "chase-logistic-v1"
RANDOM_STATE = 42


def read_split_assignments(splits_path: Path) -> dict[str, dict[str, str]]:
    with splits_path.open(encoding="utf-8", newline="") as splits_file:
        reader = csv.DictReader(splits_file)
        required = {"match_id", "match_date", "split", "chasing_team_won"}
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
            if not row["split"]:
                raise ValueError(f"Match {match_id} has no split.")
            if row["split"] not in {"train", "validation", "test"}:
                raise ValueError(
                    f"Match {match_id} has an invalid split: {row['split']}"
                )
            if row["chasing_team_won"] not in {"0", "1"}:
                raise ValueError(
                    f"Match {match_id} has an invalid chasing-team outcome."
                )
            assignments[match_id] = {
                "match_date": row["match_date"],
                "split": row["split"],
                "outcome": int(row["chasing_team_won"]),
            }
    return assignments


def collect_training_observations(
    chase_states_path: Path,
    assignments: dict[str, dict[str, str | int]],
) -> tuple[list[list[float]], list[int], set[str]]:
    with chase_states_path.open(encoding="utf-8", newline="") as states_file:
        reader = csv.DictReader(states_file)
        required = {"match_id", "runs_needed", "balls_left", "wickets_in_hand", "chase_status"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Chase-state CSV is missing columns: {', '.join(sorted(missing))}"
            )

        features = []
        outcomes = []
        training_match_ids = set()
        for line_number, row in enumerate(reader, start=2):
            match_id = row["match_id"]
            if row["chase_status"] != "In progress":
                continue
            if match_id not in assignments:
                raise ValueError(
                    f"Chase-state row {line_number} has no match split: {match_id}"
                )
            assignment = assignments[match_id]
            if assignment["split"] != "train":
                continue
            try:
                state = [float(row[name]) for name in FEATURE_NAMES]
            except ValueError as error:
                raise ValueError(
                    f"Chase-state row {line_number} has invalid numeric state values."
                ) from error
            if any(
                value < 0
                for value in state
            ):
                raise ValueError(
                    f"Chase-state row {line_number} has negative state values."
                )
            features.append(state)
            outcomes.append(int(assignment["outcome"]))
            training_match_ids.add(match_id)

    if not features:
        raise ValueError("No in-progress training observations are available.")
    if set(outcomes) != {0, 1}:
        raise ValueError(
            "Training observations must contain both chasing-team wins and losses."
        )
    return features, outcomes, training_match_ids


def build_model() -> Pipeline:
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "logistic",
                LogisticRegression(
                    solver="lbfgs",
                    alpha=1.0,
                    max_iter=1000,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


def train_chase_model(
    features: list[list[float]],
    outcomes: list[int],
) -> Pipeline:
    model = build_model()
    model.fit(features, outcomes)
    return model


def create_model_metadata(
    assignments: dict[str, dict[str, str | int]],
    training_match_ids: set[str],
    observation_count: int,
) -> dict:
    training_dates = [
        str(assignments[match_id]["match_date"])
        for match_id in training_match_ids
    ]
    return {
        "model_version": MODEL_VERSION,
        "task": "Chasing-team win probability",
        "target": "chasing_team_won",
        "features": list(FEATURE_NAMES),
        "preprocessing": "StandardScaler fitted on training observations",
        "estimator": "LogisticRegression",
        "settings": {
            "solver": "lbfgs",
            "alpha": 1.0,
            "max_iter": 1000,
            "random_state": RANDOM_STATE,
        },
        "excluded_chase_states": [
            "Target reached",
            "Balls exhausted",
            "All out",
        ],
        "training_split": {
            "match_count": len(training_match_ids),
            "observation_count": observation_count,
            "date_range": [
                min(training_dates),
                max(training_dates),
            ] if training_dates else None,
        },
    }


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Train the first logistic chase win-probability model."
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
        "--model-output",
        type=Path,
        default=project_root / "models" / "chase_win_probability.joblib",
    )
    parser.add_argument(
        "--metadata-output",
        type=Path,
        default=project_root / "models" / "chase_win_probability.json",
    )
    args = parser.parse_args()

    if not args.chase_states_path.is_file():
        parser.error(f"Chase-state CSV not found: {args.chase_states_path}")
    if not args.splits_path.is_file():
        parser.error(
            f"Match splits CSV not found: {args.splits_path}. "
            "Create it with backend/scripts/create_date_splits.py first."
        )

    try:
        assignments = read_split_assignments(args.splits_path)
        features, outcomes, training_match_ids = collect_training_observations(
            args.chase_states_path, assignments
        )
        model = train_chase_model(features, outcomes)
    except ValueError as error:
        parser.error(str(error))

    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    args.metadata_output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.model_output)
    metadata = create_model_metadata(
        assignments,
        training_match_ids,
        len(features),
    )
    args.metadata_output.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    probability = model.predict_proba([[60.0, 36.0, 5.0]])[0][1]
    print(
        f"Trained {MODEL_VERSION} on {len(features):,} in-progress observations "
        f"from {len(training_match_ids):,} training matches"
    )
    print(f"Saved model to {args.model_output}")
    print(f"Saved metadata to {args.metadata_output}")
    print(f"60/36/5 training-model probability: {probability:.2%}")


if __name__ == "__main__":
    main()
