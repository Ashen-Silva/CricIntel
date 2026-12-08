# Count IPL chases that reached a specific runs, balls, and wickets situation.

import csv
from pathlib import Path


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    csv_path = project_root / "data" / "processed" / "chases_sample.csv"
    target_state = ("60", "36", "5")

    matches = {}
    with csv_path.open(encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            state = (
                row["Runs Needed"],
                row["Balls Left"],
                row["Wickets in hand"],
            )
            if state == target_state:
                matches[row["Match ID"]] = row["Chasing team won"]

    print(f"Matching chases: {len(matches)}")

    decided_outcomes = [
        outcome for outcome in matches.values() if outcome in {"0", "1"}
    ]
    if not decided_outcomes:
        print("Insufficient data to estimate a win probability.")
        return

    wins = decided_outcomes.count("1")
    print(f"Observed win rate: {wins / len(decided_outcomes):.2%}")
    print(f"Chasing-team wins: {wins} of {len(decided_outcomes)} decided matches")


if __name__ == "__main__":
    main()