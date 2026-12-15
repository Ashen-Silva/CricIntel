#Command-line entry point for inspecting one IPL chase. It prints chase details and optionally exports them to CSV.
# 
# # Run the IPL chase inspector and optionally export the results to CSV.

import argparse
from pathlib import Path

from chase_display import print_chase
from chase_rows import build_chase_rows
from export_chase_csv import write_chase_csv
from ipl_archive import load_ipl_match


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

    try:
        match = load_ipl_match(archive_path, match_id)
    except KeyError:
        parser.error(f"Match {match_id} was not found in {archive_path.name}.")

    innings = match.get("innings", [])
    if len(innings) < 2 or "target" not in innings[1]:
        parser.error(f"Match {match_id} has no chase with a recorded target.")

    chase = innings[1]
    rows = build_chase_rows(chase)
    print_chase(chase["team"], chase["target"]["runs"], rows)

    if args.csv:
        winner = match["info"]["outcome"].get("winner")
        chasing_team_won = int(winner == chase["team"]) if winner else None

        csv_path = project_root / "data" / "processed" / f"{match_id}.csv"
        write_chase_csv(csv_path, match_id, rows, chasing_team_won)
        print(f"CSV saved to {csv_path}")

if __name__ == "__main__":
    main()
