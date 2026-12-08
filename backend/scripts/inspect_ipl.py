# Read one IPL match from the Cricsheet ZIP and print the running score,
# wickets lost, and legal balls after each delivery in the chase in overs.

import json
from pathlib import Path
from zipfile import ZipFile


def main():
    project_root = Path(__file__).resolve().parents[2]
    archive_path = project_root / "data" / "raw" / "ipl_male_json.zip"

    with ZipFile(archive_path) as archive:
        with archive.open("1082591.json") as match_file:
            match = json.load(match_file)

    chase = match["innings"][1]
    total_runs = 0
    legal_balls = 0
    wickets_lost = 0

    print(f'{chase["team"]} chasing {chase["target"]["runs"]}')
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
            runs_needed = chase["target"]["runs"] - total_runs
            balls_left = chase["target"]["overs"] * 6 - legal_balls
            wickets_in_hand = 10 - wickets_lost
            print(f"{number:>8}  {runs_added:>10}  {score:>7}  {legal_balls:>11}  {runs_needed:>13}  {balls_left:>11}  {wickets_in_hand:>17}")
    print(f'Final score: {total_runs}/{wickets_lost} in {legal_balls // 6}.{legal_balls % 6} overs')

if __name__ == "__main__":
    main()