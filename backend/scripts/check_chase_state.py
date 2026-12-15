# Counts matches reaching a configurable runs/balls/wickets state and reports distinct matches, wins, losses, and win rate.

# Count IPL chases that reached a configurable runs, balls, and wickets situation.

import argparse
import csv
from pathlib import Path


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    sample_path = project_root / "data" / "processed" / "chases_sample.csv"

    parser = argparse.ArgumentParser(description="Count chases at a given state.")
    parser.add_argument("--runs-needed", type=int, default=60)
    parser.add_argument("--balls-left", type=int, default=36)
    parser.add_argument("--wickets-in-hand", type=int, default=5)
    parser.add_argument("--csv-path", type=Path, default=sample_path)
    parser.add_argument("--matches-path", type=Path)
    args = parser.parse_args()

    if args.runs_needed < 0:
        parser.error("--runs-needed must be zero or greater.")
    if not 0 <= args.balls_left <= 120:
        parser.error("--balls-left must be between 0 and 120.")
    if not 0 <= args.wickets_in_hand <= 10:
        parser.error("--wickets-in-hand must be between 0 and 10.")
    if not args.csv_path.is_file():
        parser.error(f"CSV file not found: {args.csv_path}")

    target_state = (
        str(args.runs_needed),
        str(args.balls_left),
        str(args.wickets_in_hand),
    )
    outcomes_by_match = None
    if args.matches_path is None:
        state_columns = ("Runs Needed", "Balls Left", "Wickets in hand")
        match_id_column = "Match ID"
        required_columns = {*state_columns, match_id_column, "Chasing team won"}
    else:
        if not args.matches_path.is_file():
            parser.error(f"Matches CSV not found: {args.matches_path}")

        with args.matches_path.open(encoding="utf-8", newline="") as matches_file:
            reader = csv.DictReader(matches_file)
            missing = {"match_id", "chasing_team_won"}.difference(
                reader.fieldnames or []
            )
            if missing:
                parser.error(f"Matches CSV is missing columns: {', '.join(sorted(missing))}")

            outcomes_by_match = {
                row["match_id"]: row["chasing_team_won"] for row in reader
            }

        state_columns = ("runs_needed", "balls_left", "wickets_in_hand")
        match_id_column = "match_id"
        required_columns = {*state_columns, match_id_column}

    matches = {}
    with args.csv_path.open(encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        missing_columns = required_columns.difference(reader.fieldnames or [])
        if missing_columns:
            parser.error(f"CSV is missing columns: {', '.join(sorted(missing_columns))}")

        for row in reader:
            state = tuple(row[column] for column in state_columns)
            if state == target_state:
                match_id = row[match_id_column]
                if outcomes_by_match is None:
                    outcome = row["Chasing team won"]
                else:
                    if match_id not in outcomes_by_match:
                        parser.error(f"Match {match_id} is missing from the matches CSV.")
                    outcome = outcomes_by_match[match_id]
                matches[match_id] = outcome

    print(f"Matching chases: {len(matches)}")

    decided_outcomes = [
        outcome for outcome in matches.values() if outcome in {"0", "1"}
    ]
    print(f"Decided matches: {len(decided_outcomes)}")
    if not decided_outcomes:
        print("Insufficient data to estimate a win probability.")
        return

    wins = decided_outcomes.count("1")
    print(f"Observed win rate: {wins / len(decided_outcomes):.2%}")
    print(f"Chasing-team wins: {wins} of {len(decided_outcomes)} decided matches")
    print(f"Chasing-team losses: {len(decided_outcomes) - wins}")


if __name__ == "__main__":
    main()