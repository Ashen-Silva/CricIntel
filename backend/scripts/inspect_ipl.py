# Read an IPL match by ID from the Cricsheet ZIP and print the chase state
# after each delivery, followed by the final score.

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from export_chase_csv import write_chase_csv

def build_chase_rows(chase):
    target_runs = chase["target"]["runs"]
    scheduled_balls = chase["target"]["overs"] * 6
    total_runs = 0
    legal_balls = 0
    wickets_lost = 0

    rows = []
    for over in chase["overs"]:
        for number, delivery in enumerate(over["deliveries"], start=1):
            runs_added = delivery["runs"]["total"]
            total_runs += runs_added
            wickets_lost += len(delivery.get("wickets", []))

            extras = delivery.get("extras", {})
            if "wides" not in extras and "noballs" not in extras:
                legal_balls += 1

            score = f"{total_runs}/{wickets_lost}"
            runs_needed = max(0, target_runs - total_runs)
            balls_left = scheduled_balls - legal_balls
            wickets_in_hand = 10 - wickets_lost
            over_number = over["over"]
            rows.append(
                {
                    "Over": over_number,
                    "Delivery": number,
                    "Runs added": runs_added,
                    "Score": score,
                    "Legal balls": legal_balls,
                    "Runs Needed": runs_needed,
                    "Balls Left": balls_left,
                    "Wickets in hand": wickets_in_hand,
                }
            )
    return rows

def main():
    parser = argparse.ArgumentParser(description="Inspect the chase in an IPL match.")
    parser.add_argument(
        "match_id",
        nargs="?",
        default="1082591",
        help="Cricsheet match ID (default: %(default)s)",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="Save the chase rows to data/processed/<match_id>.csv.",
    )
    args = parser.parse_args()
    match_id = args.match_id

    project_root = Path(__file__).resolve().parents[2]
    archive_path = project_root / "data" / "raw" / "ipl_male_json.zip"

    with ZipFile(archive_path) as archive:
        try:
            with archive.open(f"{match_id}.json") as match_file:
                match = json.load(match_file)
        except KeyError:
            parser.error(f"Match {match_id} was not found in {archive_path.name}.")

    innings = match.get("innings", [])
    if len(innings) < 2 or "target" not in innings[1]:
        parser.error(f"Match {match_id} has no chase with a recorded target.")

    chase = innings[1]
    rows = build_chase_rows(chase)
    print(f'{chase["team"]} chasing {chase["target"]["runs"]}')
    print(
        f'{"Delivery record":>15}  {"Runs added":>10}  {"Score":>7}  '
        f'{"Legal balls":>11}  {"Runs needed":>13}  {"Balls left":>11}  '
        f'{"Wickets in hand":>17}'
    )

    for row in rows:
        delivery_record = f'{row["Over"]}.{row["Delivery"]}'
        print(
            f'{delivery_record:>15}  {row["Runs added"]:>10}  {row["Score"]:>7}  '
            f'{row["Legal balls"]:>11}  {row["Runs Needed"]:>13}  '
            f'{row["Balls Left"]:>11}  {row["Wickets in hand"]:>17}'
        )
    print (f'Final score: {rows[-1]["Score"]} in {rows[-1]["Legal balls"]//6}.{rows[-1]["Legal balls"]%6} overs')

    if args.csv:
        csv_path = project_root / "data" / "processed" / f"{match_id}.csv"
        write_chase_csv(csv_path, match_id, rows)
        print(f"CSV saved to {csv_path}")

if __name__ == "__main__":
    main()
