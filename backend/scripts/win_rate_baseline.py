# Estimate a historical chase win rate using chronological training data.

import argparse
import csv
from pathlib import Path


MIN_EXACT_TRAIN_MATCHES = 30
WINDOWS = {
    "exact": (0, 0, 0),
    "narrow": (5, 6, 1),
    "broad": (10, 12, 2),
}


def read_split_assignments(splits_path: Path) -> dict[str, dict[str, str]]:
    with splits_path.open(encoding="utf-8", newline="") as splits_file:
        reader = csv.DictReader(splits_file)
        required = {"match_id", "split", "chasing_team_won"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Splits CSV is missing columns: {', '.join(sorted(missing))}"
            )

        assignments = {}
        for row in reader:
            match_id = row["match_id"]
            if not match_id:
                raise ValueError("Splits CSV contains an empty match_id.")
            if match_id in assignments:
                raise ValueError(f"Duplicate match_id in splits CSV: {match_id}")
            if row["split"] not in {"train", "validation", "test"}:
                raise ValueError(
                    f"Match {match_id} has an invalid split: {row['split']}"
                )
            if row["chasing_team_won"] not in {"0", "1"}:
                raise ValueError(
                    f"Match {match_id} has an invalid chasing-team outcome."
                )
            assignments[match_id] = {
                "split": row["split"],
                "outcome": row["chasing_team_won"],
            }

    missing_splits = {"train", "validation", "test"}.difference(
        row["split"] for row in assignments.values()
    )
    if missing_splits:
        raise ValueError(
            f"Splits CSV is missing assignments for: {', '.join(sorted(missing_splits))}"
        )
    return assignments


def collect_group_members(
    chase_states_path: Path, assignments: dict[str, dict[str, str]]
) -> dict[str, dict[str, set[str]]]:
    members = {
        group: {"train": set(), "validation": set(), "test": set()}
        for group in WINDOWS
    }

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

        for line_number, row in enumerate(reader, start=2):
            match_id = row["match_id"]
            if match_id not in assignments:
                raise ValueError(
                    f"Chase-state row {line_number} has no match split: {match_id}"
                )
            try:
                runs_needed = int(row["runs_needed"])
                balls_left = int(row["balls_left"])
                wickets_in_hand = int(row["wickets_in_hand"])
            except ValueError as error:
                raise ValueError(
                    f"Chase-state row {line_number} has invalid numeric state values."
                ) from error

            split = assignments[match_id]["split"]
            for group, (runs_tolerance, balls_tolerance, wickets_tolerance) in WINDOWS.items():
                if (
                    abs(runs_needed - 60) <= runs_tolerance
                    and abs(balls_left - 36) <= balls_tolerance
                    and abs(wickets_in_hand - 5) <= wickets_tolerance
                ):
                    members[group][split].add(match_id)
    return members


def summarize_matches(
    match_ids: set[str], assignments: dict[str, dict[str, str]]
) -> dict[str, int | float | None]:
    wins = sum(assignments[match_id]["outcome"] == "1" for match_id in match_ids)
    losses = sum(assignments[match_id]["outcome"] == "0" for match_id in match_ids)
    count = wins + losses
    return {
        "matches": count,
        "wins": wins,
        "losses": losses,
        "win_rate": wins / count if count else None,
    }


def brier_score(
    match_ids: set[str],
    probability: float,
    assignments: dict[str, dict[str, str]],
) -> float:
    return sum(
        (probability - int(assignments[match_id]["outcome"])) ** 2
        for match_id in match_ids
    ) / len(match_ids)


def choose_baseline(
    group_members: dict[str, dict[str, set[str]]],
    assignments: dict[str, dict[str, str]],
) -> dict:
    training = {
        group: summarize_matches(splits["train"], assignments)
        for group, splits in group_members.items()
    }
    validation = {
        group: summarize_matches(splits["validation"], assignments)
        for group, splits in group_members.items()
    }
    exact = training["exact"]

    if exact["matches"] >= MIN_EXACT_TRAIN_MATCHES:
        return {
            "selected_group": "exact",
            "training": training,
            "validation": validation,
            "validation_comparison": None,
        }

    validation_cohort = group_members["narrow"]["validation"]
    if not validation_cohort:
        raise ValueError(
            "No validation matches reached the narrow 60/36/5 comparison window."
        )

    comparison = {}
    for group in ("narrow", "broad"):
        rate = training[group]["win_rate"]
        if rate is not None:
            comparison[group] = brier_score(validation_cohort, rate, assignments)
    if not comparison:
        raise ValueError(
            "The training split has no matches in either nearby comparison window."
        )

    selected_group = min(
        comparison,
        key=lambda group: (comparison[group], 0 if group == "narrow" else 1),
    )
    return {
        "selected_group": selected_group,
        "training": training,
        "validation": validation,
        "validation_comparison": {
            "matches": len(validation_cohort),
            "wins": sum(
                assignments[match_id]["outcome"] == "1"
                for match_id in validation_cohort
            ),
            "losses": sum(
                assignments[match_id]["outcome"] == "0"
                for match_id in validation_cohort
            ),
            "brier_scores": comparison,
        },
    }


def format_count_summary(name: str, summary: dict) -> str:
    rate = summary["win_rate"]
    rate_text = "not estimable" if rate is None else f"{rate:.2%}"
    return (
        f"{name}: {summary['matches']} training matches "
        f"({summary['wins']} wins, {summary['losses']} losses), "
        f"win rate {rate_text}"
    )


def format_report(result: dict) -> list[str]:
    lines = [
        "Historical chase win-rate baseline",
        f"Exact-state support threshold: {MIN_EXACT_TRAIN_MATCHES} training matches",
        format_count_summary("Exact 60/36/5", result["training"]["exact"]),
    ]

    if result["validation_comparison"] is not None:
        lines.append("Nearby estimates, fitted on training matches:")
        lines.append(format_count_summary("  Narrow (55-65 / 30-42 / 4-6)", result["training"]["narrow"]))
        lines.append(format_count_summary("  Broad (50-70 / 24-48 / 3-7)", result["training"]["broad"]))
        comparison = result["validation_comparison"]
        lines.append(
            "Validation selection cohort: "
            f"{comparison['matches']} narrow-window matches "
            f"({comparison['wins']} wins, {comparison['losses']} losses)"
        )
        for group in ("narrow", "broad"):
            if group in comparison["brier_scores"]:
                lines.append(
                    f"  {group} validation Brier score: "
                    f"{comparison['brier_scores'][group]:.4f}"
                )

    selected = result["training"][result["selected_group"]]
    lines.append(
        f"Selected baseline: {result['selected_group']} 60/36/5 comparison, "
        f"{selected['win_rate']:.2%} from {selected['matches']} training matches "
        f"({selected['wins']} wins, {selected['losses']} losses)"
    )
    return lines


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Estimate the 60/36/5 chase win rate from training matches."
    )
    parser.add_argument(
        "--chase-states-path",
        type=Path,
        default=project_root / "data" / "processed" / "chase_states.csv",
    )
    parser.add_argument(
        "--splits-path",
        type=Path,
        default=project_root / "data" / "processed" / "match_splits.csv",
    )
    args = parser.parse_args()

    if not args.chase_states_path.is_file():
        parser.error(f"Chase-state CSV not found: {args.chase_states_path}")
    if not args.splits_path.is_file():
        parser.error(
            f"Match splits CSV not found: {args.splits_path}. "
            "Create it with backend/scripts/create_date_splits.py first."
        )

    try:
        assignments = read_split_assignments(args.splits_path)
        group_members = collect_group_members(args.chase_states_path, assignments)
        result = choose_baseline(group_members, assignments)
    except ValueError as error:
        parser.error(str(error))

    print("\n".join(format_report(result)))


if __name__ == "__main__":
    main()
