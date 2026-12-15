# Calculates exact and nearby-state coverage around 60/36/5, counting observations and outcomes without counting a match twice.

# Measure exact and nearby chase-state coverage in the IPL dataset.

import argparse
import csv
from pathlib import Path


COMPARISON_GROUPS = (
    ("Exact", 60, 36, 5, 0, 0, 0),
    ("Narrow", 60, 36, 5, 5, 6, 1),
    ("Broad", 60, 36, 5, 10, 12, 2),
)


def read_outcomes(matches_path: Path) -> dict[str, str]:
    with matches_path.open(encoding="utf-8", newline="") as matches_file:
        reader = csv.DictReader(matches_file)
        required = {"match_id", "chasing_team_won"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Matches CSV is missing columns: {', '.join(sorted(missing))}"
            )

        return {
            row["match_id"]: row["chasing_team_won"]
            for row in reader
        }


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
) -> dict[str, str]:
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
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Measure chase-state coverage.")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=project_root / "data" / "processed" / "chase_states.csv",
    )
    parser.add_argument(
        "--matches-path",
        type=Path,
        default=project_root / "data" / "processed" / "matches.csv",
    )
    args = parser.parse_args()

    if not args.csv_path.is_file():
        parser.error(f"CSV file not found: {args.csv_path}")
    if not args.matches_path.is_file():
        parser.error(f"Matches CSV not found: {args.matches_path}")

    states = read_chase_states(args.csv_path)
    outcomes = read_outcomes(args.matches_path)
    print("\n".join(format_coverage_report(states, outcomes)))


if __name__ == "__main__":
    main()
