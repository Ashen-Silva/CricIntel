# Writes one-match chase rows and the chasing-team outcome to a structured CSV file.

# Write delivery rows and the chasing team's result to a CSV file.

import csv
from pathlib import Path


def write_chase_csv(
    path: Path,
    match_id: str,
    rows: list[dict],
    chasing_team_won: int | None,
) -> None:
    fieldnames = [
        "Match ID",
        "Over",
        "Delivery",
        "Runs added",
        "Score",
        "Total runs",
        "Wickets lost",
        "Extra types",
        "Wicket types",
        "Bowler wickets on delivery",
        "Delivery index",
        "Legal balls",
        "Runs Needed",
        "Balls Left",
        "Wickets in hand",
        "Chase status",
        "Chasing team won",
    ]

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "Match ID": match_id,
                    **row,
                    "Chasing team won": chasing_team_won,
                }
            )
