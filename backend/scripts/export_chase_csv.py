import csv
from pathlib import Path


def write_chase_csv(path: Path, match_id: str, rows: list[dict]) -> None:
    fieldnames = [
        "Match ID",
        "Over",
        "Delivery",
        "Runs added",
        "Score",
        "Legal balls",
        "Runs Needed",
        "Balls Left",
        "Wickets in hand",
    ]

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({"Match ID": match_id, **row})