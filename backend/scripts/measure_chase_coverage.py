# Calculates exact and nearby-state coverage around 60/36/5, counting observations and outcomes without counting a match twice.

# Measure exact and nearby chase-state coverage in the IPL dataset.

import argparse
import csv
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.api.model_service import DATASET_VERSION

COMPARISON_GROUPS = (
    ("Exact", 60, 36, 5, 0, 0, 0),
    ("Narrow", 60, 36, 5, 5, 6, 1),
    ("Broad", 60, 36, 5, 10, 12, 2),
)
SPLIT_NAMES = {
    "train": "training",
    "validation": "validation",
    "test": "test",
}


def read_matches(matches_path: Path) -> list[dict[str, str]]:
    with matches_path.open(encoding="utf-8", newline="") as matches_file:
        reader = csv.DictReader(matches_file)
        required = {
            "match_id",
            "match_date",
            "chase_eligible",
            "chasing_team_won",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Matches CSV is missing columns: {', '.join(sorted(missing))}"
            )
        return list(reader)


def read_splits(splits_path: Path) -> dict[str, str]:
    with splits_path.open(encoding="utf-8", newline="") as splits_file:
        reader = csv.DictReader(splits_file)
        required = {"match_id", "split"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Match splits CSV is missing columns: {', '.join(sorted(missing))}"
            )
        splits = {}
        for row in reader:
            match_id = row["match_id"]
            if match_id in splits:
                raise ValueError(f"Duplicate match split for match {match_id}.")
            if row["split"] not in SPLIT_NAMES:
                raise ValueError(
                    f"Unsupported split {row['split']!r} for match {match_id}."
                )
            splits[match_id] = row["split"]
        return splits


def read_chase_states(chase_states_path: Path) -> list[dict[str, str]]:
    with chase_states_path.open(encoding="utf-8", newline="") as states_file:
        reader = csv.DictReader(states_file)
        required = {
            "match_id",
            "runs_needed",
            "balls_left",
            "wickets_in_hand",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Chase-state CSV is missing columns: {', '.join(sorted(missing))}"
            )
        return list(reader)


def matches_in_group(
    states: list[dict[str, str]],
    outcomes: dict[str, str],
    runs_needed: int,
    balls_left: int,
    wickets_in_hand: int,
    runs_tolerance: int,
    balls_tolerance: int,
    wickets_tolerance: int,
) -> dict[str, int]:
    matching_ids = set()
    observations = 0

    for row in states:
        row_runs = int(row["runs_needed"])
        row_balls = int(row["balls_left"])
        row_wickets = int(row["wickets_in_hand"])
        if (
            abs(row_runs - runs_needed) <= runs_tolerance
            and abs(row_balls - balls_left) <= balls_tolerance
            and abs(row_wickets - wickets_in_hand) <= wickets_tolerance
        ):
            observations += 1
            matching_ids.add(row["match_id"])

    decided = {}
    for match_id in matching_ids:
        if match_id not in outcomes:
            continue
        outcome = str(outcomes[match_id])
        if outcome in {"0", "1"}:
            decided[match_id] = outcome
    return {
        "observations": observations,
        "distinct_matches": len(matching_ids),
        "decided_matches": len(decided),
        "wins": sum(outcome == "1" for outcome in decided.values()),
        "losses": sum(outcome == "0" for outcome in decided.values()),
    }


def build_coverage_snapshot(
    matches: list[dict[str, str]],
    states: list[dict[str, str]],
    splits: dict[str, str],
    dataset_version: str = DATASET_VERSION,
) -> dict:
    outcomes = {
        row["match_id"]: row["chasing_team_won"]
        for row in matches
    }
    eligible_matches = [
        row for row in matches if row["chase_eligible"] == "1"
    ]
    eligible_ids = {row["match_id"] for row in eligible_matches}
    if set(splits) != eligible_ids:
        raise ValueError(
            "Match splits must contain exactly one assignment for each eligible match."
        )

    split_summary = {}
    for split_label, split_name in SPLIT_NAMES.items():
        rows = [
            row
            for row in eligible_matches
            if splits.get(row["match_id"]) == split_label
        ]
        split_summary[split_name] = {
            "matches": len(rows),
            "date_range": (
                [min(row["match_date"] for row in rows),
                 max(row["match_date"] for row in rows)]
                if rows
                else None
            ),
        }

    state_groups = []
    for name, runs, balls, wickets, runs_tol, balls_tol, wickets_tol in COMPARISON_GROUPS:
        values = matches_in_group(
            states,
            outcomes,
            runs,
            balls,
            wickets,
            runs_tol,
            balls_tol,
            wickets_tol,
        )
        split_support = {}
        for split_label, split_name in SPLIT_NAMES.items():
            split_ids = {
                match_id
                for match_id, split in splits.items()
                if split == split_label
            }
            split_states = [
                row for row in states if row["match_id"] in split_ids
            ]
            split_support[split_name] = matches_in_group(
                split_states,
                outcomes,
                runs,
                balls,
                wickets,
                runs_tol,
                balls_tol,
                wickets_tol,
            )
        state_groups.append(
            {
                "name": name.lower(),
                "center": {
                    "runs_needed": runs,
                    "balls_left": balls,
                    "wickets_in_hand": wickets,
                },
                "tolerance": {
                    "runs_needed": runs_tol,
                    "balls_left": balls_tol,
                    "wickets_in_hand": wickets_tol,
                },
                **values,
                "split_support": split_support,
            }
        )

    return {
        "dataset_version": dataset_version,
        "dataset": {
            "archive_records": len(matches),
            "eligible_matches": len(eligible_matches),
            "excluded_records": len(matches) - len(eligible_matches),
            "date_range": (
                [
                    min(row["match_date"] for row in matches),
                    max(row["match_date"] for row in matches),
                ]
                if matches
                else None
            ),
            "splits": split_summary,
        },
        "state_groups": state_groups,
    }


def format_coverage_report(
    states: list[dict[str, str]], outcomes: dict[str, str]
) -> list[str]:
    lines = ["Chase-state coverage"]
    for name, runs, balls, wickets, runs_tol, balls_tol, wickets_tol in COMPARISON_GROUPS:
        counts = matches_in_group(
            states,
            outcomes,
            runs,
            balls,
            wickets,
            runs_tol,
            balls_tol,
            wickets_tol,
        )
        if name == "Exact":
            label = "60/36/5 exact"
        else:
            label = (
                f"{name.lower()} (runs {runs - runs_tol}-{runs + runs_tol}, "
                f"balls {balls - balls_tol}-{balls + balls_tol}, "
                f"wickets {wickets - wickets_tol}-{wickets + wickets_tol})"
            )

        lines.append(
            f"  {label}: "
            f"{counts['observations']} observations, "
            f"{counts['distinct_matches']} distinct matches, "
            f"{counts['wins']} wins, "
            f"{counts['losses']} losses"
        )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure chase-state coverage.")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=PROJECT_ROOT / "data" / "processed" / "chase_states.csv",
    )
    parser.add_argument(
        "--matches-path",
        type=Path,
        default=PROJECT_ROOT / "data" / "processed" / "matches.csv",
    )
    parser.add_argument(
        "--splits-path",
        type=Path,
        default=PROJECT_ROOT / "data" / "processed" / "match_splits.csv",
    )
    parser.add_argument(
        "--output-path",
        type=Path,
        default=PROJECT_ROOT / "models" / "chase_state_coverage.json",
    )
    args = parser.parse_args()

    for path, description in (
        (args.csv_path, "Chase-state CSV"),
        (args.matches_path, "Matches CSV"),
        (args.splits_path, "Match splits CSV"),
    ):
        if not path.is_file():
            parser.error(f"{description} not found: {path}")

    states = read_chase_states(args.csv_path)
    matches = read_matches(args.matches_path)
    outcomes = {row["match_id"]: row["chasing_team_won"] for row in matches}
    splits = read_splits(args.splits_path)
    print("\n".join(format_coverage_report(states, outcomes)))
    snapshot = build_coverage_snapshot(matches, states, splits)
    args.output_path.parent.mkdir(parents=True, exist_ok=True)
    args.output_path.write_text(
        json.dumps(snapshot, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Saved structured coverage report to {args.output_path}")


if __name__ == "__main__":
    main()
