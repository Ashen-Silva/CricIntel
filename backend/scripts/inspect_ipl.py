# Read an IPL match by ID from the Cricsheet ZIP and print the chase state
# after each delivery, followed by the final score.

import argparse
import json
from pathlib import Path
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser(description="Inspect the chase in an IPL match.")
    parser.add_argument(
        "match_id",
        nargs="?",
        default="1082591",
        help="Cricsheet match ID (default: %(default)s)",
    )
    match_id = parser.parse_args().match_id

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
    target_runs = chase["target"]["runs"]
    scheduled_balls = chase["target"]["overs"] * 6
    total_runs = 0
    legal_balls = 0
    wickets_lost = 0

    print(f'{chase["team"]} chasing {target_runs}')
    for over in chase["overs"]:
        print(f'{"Delivery":>8}  {"Runs added":>10}  {"Score":>7}  {"Legal balls":>11} {"Runs Needed":>13} {"Balls Left":>11} {"Wickets in hand":>17}')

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
            print(f"{number:>8}  {runs_added:>10}  {score:>7}  {legal_balls:>11}  {runs_needed:>13}  {balls_left:>11}  {wickets_in_hand:>17}")
    print(f'Final score: {total_runs}/{wickets_lost} in {legal_balls // 6}.{legal_balls % 6} overs')

if __name__ == "__main__":
    main()
