# Imports match, innings, delivery, and chase-state data from the archive, applies eligibility rules, and prints import and chase coverage summaries.

# Check chase eligibility for four IPL matches before running a full import.
import argparse
from collections import Counter
import csv
from pathlib import Path
from zipfile import ZipFile

from chase_rows import build_chase_rows
from ipl_archive import load_ipl_match
from measure_chase_coverage import format_coverage_report


MATCH_IDS = ("1082591", "1082595", "1370353", "1082625")


def classify_chase(match: dict) -> str:
    info = match.get("info", {})
    outcome = info.get("outcome", {})
    innings = match.get("innings", [])

    if outcome.get("result") in {"abandoned", "no result"}:
        return "abandoned_or_no_result"

    if (
        outcome.get("result") == "tie"
        or outcome.get("eliminator")
        or any(innings_record.get("super_over") for innings_record in innings)
    ):
        return "tie_or_super_over"

    chase = innings[1] if len(innings) >= 2 else {}
    target = chase.get("target", {})
    scheduled_overs = target.get("overs")
    if outcome.get("method") in {"D/L", "DLS", "VJD"} or (
        scheduled_overs is not None and scheduled_overs < 20
    ):
        return "shortened_or_revised_target"

    winner = outcome.get("winner")
    chasing_team = chase.get("team")
    teams = info.get("teams", [])
    target_runs = target.get("runs")
    if (
        not winner
        or not chasing_team
        or not teams
        or not chase.get("overs")
        or target_runs is None
        or scheduled_overs is None
    ):
        return "missing_required_data"

    if (
        len(innings) != 2
        or scheduled_overs != 20
        or target_runs <= 0
        or winner not in teams
        or chasing_team not in teams
        or outcome.get("method")
    ):
        return "unsupported_chase"

    try:
        rows = build_chase_rows(chase)
    except KeyError:
        return "missing_required_data"

    if not rows:
        return "missing_required_data"

    final_row = rows[-1]
    status = final_row["Chase status"]
    if winner == chasing_team and status == "Target reached":
        return "eligible"
    if (
        winner != chasing_team
        and status in {"All out", "Balls exhausted"}
        and final_row["Runs Needed"] > 1
    ):
        return "eligible"

    return "unsupported_chase"

def build_delivery_rows(
    match_id: str, innings_number: int, innings_record: dict
) -> list[dict]:
    rows = []

    for over in innings_record["overs"]:
        for delivery_in_over, delivery in enumerate(over["deliveries"], start=1):
            extras = delivery.get("extras", {})
            wickets = delivery.get("wickets", [])
            is_legal_ball = "wides" not in extras and "noballs" not in extras

            rows.append(
                {
                    "match_id": match_id,
                    "innings_number": innings_number,
                    "delivery_index": len(rows) + 1,
                    "over_index": over["over"],
                    "delivery_in_over": delivery_in_over,
                    "team_runs_added": delivery["runs"]["total"],
                    "extra_types": ", ".join(extras),
                    "dismissal_types": ", ".join(wicket["kind"] for wicket in wickets),
                    "is_legal_ball": int(is_legal_ball),
                }
            )

    return rows

def discover_match_ids(archive_path: Path) -> list[str]:
    with ZipFile(archive_path) as archive:
        match_ids = {
            filename.removesuffix(".json")
            for filename in archive.namelist()
            if filename.endswith(".json")
            and filename.removesuffix(".json").isdigit()
        }

    return sorted(match_ids, key=int)

def main() -> None:
    parser = argparse.ArgumentParser(description="Import matches from the IPL archive.")
    parser.add_argument("--all", action="store_true", help="Select all matches in the archive.")
    parser.add_argument(
        "--count-only",
        action="store_true",
        help="Print the selected match count and exit.",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    archive_path = project_root / "data" / "raw" / "ipl_male_json.zip"
    match_ids = discover_match_ids(archive_path) if args.all else MATCH_IDS

    print(f"Selected {len(match_ids):,} unique match IDs.")
    if args.count_only:
        return

    suffix = "" if args.all else "_pilot"
    output_path = project_root / "data" / "processed" / f"matches{suffix}.csv"

    fieldnames = [
        "match_id",
        "match_date",
        "season",
        "team_1",
        "team_2",
        "recorded_winner",
        "chase_eligible",
        "exclusion_reason",
        "chasing_team_won",
    ]
    match_rows = []
    innings_rows = []
    delivery_rows = []
    chase_state_rows = []

    for match_id in match_ids:
        match = load_ipl_match(archive_path, match_id)
        classification = classify_chase(match)
        eligible = classification == "eligible"

        info = match["info"]
        team_1, team_2 = info["teams"]
        winner = info.get("outcome", {}).get("winner")
        win_label = None
        if eligible:
            chasing_team = match["innings"][1]["team"]
            win_label = int(winner == chasing_team)

        match_rows.append(
            {
                "match_id": match_id,
                "match_date": info["dates"][0],
                "season": info["season"],
                "team_1": team_1,
                "team_2": team_2,
                "recorded_winner": winner,
                "chase_eligible": int(eligible),
                "exclusion_reason": "" if eligible else classification,
                "chasing_team_won": win_label,
            }
        )
        for innings_number, innings_record in enumerate(match["innings"], start=1):
            target = innings_record.get("target", {})
            is_super_over = bool(innings_record.get("super_over"))
            scheduled_overs = target.get("overs")

            if scheduled_overs is None and not is_super_over:
                scheduled_overs = info.get("overs")

            innings_rows.append(
                {
                    "match_id": match_id,
                    "innings_number": innings_number,
                    "batting_team": innings_record["team"],
                    "scheduled_overs": scheduled_overs,
                    "target_runs": target.get("runs"),
                    "is_super_over": int(is_super_over),
                }
            )
            delivery_rows.extend(
                build_delivery_rows(match_id, innings_number, innings_record)
            )
        print(f"{match_id}: {classification}")
        if eligible:
            chase = match["innings"][1]
            for row in build_chase_rows(chase):
                chase_state_rows.append(
                    {
                        "match_id": match_id,
                        "innings_number": 2,
                        "delivery_index": row["Delivery index"],
                        "total_runs": row["Total runs"],
                        "wickets_lost": row["Wickets lost"],
                        "legal_balls_used": row["Legal balls"],
                        "runs_needed": row["Runs Needed"],
                        "balls_left": row["Balls Left"],
                        "wickets_in_hand": row["Wickets in hand"],
                        "chase_status": row["Chase status"],
                    }
                )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(match_rows)

    print(f"Saved {len(match_rows)} match rows to {output_path}")
    innings_path = output_path.with_name(f"innings{suffix}.csv")
    innings_fieldnames = [
        "match_id",
        "innings_number",
        "batting_team",
        "scheduled_overs",
        "target_runs",
        "is_super_over",
    ]

    with innings_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=innings_fieldnames)
        writer.writeheader()
        writer.writerows(innings_rows)

    print(f"Saved {len(innings_rows)} innings rows to {innings_path}")

    deliveries_path = output_path.with_name(f"deliveries{suffix}.csv")
    delivery_fieldnames = [
        "match_id",
        "innings_number",
        "delivery_index",
        "over_index",
        "delivery_in_over",
        "team_runs_added",
        "extra_types",
        "dismissal_types",
        "is_legal_ball",
    ]

    with deliveries_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=delivery_fieldnames)
        writer.writeheader()
        writer.writerows(delivery_rows)

    print(f"Saved {len(delivery_rows)} delivery rows to {deliveries_path}")

    chase_states_path = output_path.with_name(f"chase_states{suffix}.csv")
    chase_state_fieldnames = [
        "match_id",
        "innings_number",
        "delivery_index",
        "total_runs",
        "wickets_lost",
        "legal_balls_used",
        "runs_needed",
        "balls_left",
        "wickets_in_hand",
        "chase_status",
    ]

    with chase_states_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=chase_state_fieldnames)
        writer.writeheader()
        writer.writerows(chase_state_rows)

    print(f"Saved {len(chase_state_rows)} chase-state rows to {chase_states_path}")

    eligible_count = sum(row["chase_eligible"] for row in match_rows)
    exclusion_counts = Counter(
        row["exclusion_reason"] for row in match_rows if not row["chase_eligible"]
    )
    excluded_count = sum(exclusion_counts.values())

    print("\nImport summary")
    print(f"Matches selected: {len(match_ids):,}")
    print(f"Matches exported: {len(match_rows):,}")
    print(f"Eligible chases: {eligible_count:,}")
    print(f"Excluded matches: {excluded_count:,}")

    for reason, count in sorted(exclusion_counts.items()):
        print(f"  {reason}: {count:,}")

    outcomes = {
        row["match_id"]: row["chasing_team_won"]
        for row in match_rows
    }
    print()
    for line in format_coverage_report(chase_state_rows, outcomes):
        print(line)

if __name__ == "__main__":
    main()