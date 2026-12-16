# Assign eligible matches to chronological training, validation, and test splits.

import argparse
import csv
from datetime import date
from pathlib import Path


SPLIT_PROPORTIONS = (("train", 0.70), ("validation", 0.15), ("test", 0.15))


def load_eligible_matches(matches_path: Path) -> list[dict[str, str]]:
    with matches_path.open(encoding="utf-8", newline="") as matches_file:
        reader = csv.DictReader(matches_file)
        required = {"match_id", "match_date", "chase_eligible", "chasing_team_won"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Matches CSV is missing columns: {', '.join(sorted(missing))}"
            )

        matches = []
        seen_ids = set()
        for row in reader:
            if row["chase_eligible"] != "1":
                continue
            match_id = row["match_id"]
            if not match_id:
                raise ValueError("An eligible match has an empty match_id.")
            if match_id in seen_ids:
                raise ValueError(f"Duplicate eligible match_id: {match_id}")
            seen_ids.add(match_id)
            if row["chasing_team_won"] not in {"0", "1"}:
                raise ValueError(
                    f"Eligible match {match_id} has an invalid chasing_team_won label."
                )
            try:
                match_date = date.fromisoformat(row["match_date"])
            except ValueError as error:
                raise ValueError(
                    f"Eligible match {match_id} has an invalid match_date: "
                    f"{row['match_date']}"
                ) from error
            matches.append(
                {
                    "match_id": match_id,
                    "match_date": match_date.isoformat(),
                    "chasing_team_won": row["chasing_team_won"],
                }
            )

    if len(matches) < 3:
        raise ValueError("At least three eligible matches are required for date splits.")
    return matches


def closest_date_cut(
    date_counts: list[tuple[str, int]], target_count: float, minimum: int, maximum: int
) -> tuple[int, str]:
    cumulative = 0
    candidates = []
    for match_date, count in date_counts:
        cumulative += count
        if minimum <= cumulative <= maximum:
            candidates.append((cumulative, match_date))

    if not candidates:
        raise ValueError("Unable to create non-empty chronological splits.")
    count, cutoff_date = min(
        candidates, key=lambda candidate: (abs(candidate[0] - target_count), candidate[0])
    )
    return count, cutoff_date


def create_split_rows(matches: list[dict[str, str]]) -> list[dict[str, str]]:
    date_counts_by_date: dict[str, int] = {}
    for match in matches:
        match_date = match["match_date"]
        date_counts_by_date[match_date] = date_counts_by_date.get(match_date, 0) + 1
    date_counts = sorted(date_counts_by_date.items())
    total_matches = len(matches)

    train_count, train_cutoff = closest_date_cut(
        date_counts, total_matches * 0.70, 1, total_matches - 2
    )
    validation_count, validation_cutoff = closest_date_cut(
        date_counts,
        total_matches * 0.85,
        train_count + 1,
        total_matches - 1,
    )

    split_rows = []
    for match in matches:
        if match["match_date"] <= train_cutoff:
            split = "train"
        elif match["match_date"] <= validation_cutoff:
            split = "validation"
        else:
            split = "test"
        split_rows.append({**match, "split": split})

    return sorted(split_rows, key=lambda row: (row["match_date"], row["match_id"]))


def format_split_report(split_rows: list[dict[str, str]]) -> list[str]:
    lines = ["Chronological match splits (70% / 15% / 15% target)"]
    for split_name, _ in SPLIT_PROPORTIONS:
        rows = [row for row in split_rows if row["split"] == split_name]
        if not rows:
            lines.append(f"  {split_name}: 0 matches")
            continue
        wins = sum(row["chasing_team_won"] == "1" for row in rows)
        losses = sum(row["chasing_team_won"] == "0" for row in rows)
        lines.append(
            f"  {split_name}: {len(rows):,} matches, "
            f"{rows[0]['match_date']} to {rows[-1]['match_date']}, "
            f"{wins:,} chasing-team wins, {losses:,} losses"
        )
    return lines


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Create chronological match-level model data splits."
    )
    parser.add_argument(
        "--matches-path",
        type=Path,
        default=project_root / "data" / "processed" / "matches.csv",
    )
    parser.add_argument(
        "--output-path",
        type=Path,
        default=project_root / "data" / "processed" / "match_splits.csv",
    )
    args = parser.parse_args()

    if not args.matches_path.is_file():
        parser.error(f"Matches CSV not found: {args.matches_path}")

    try:
        split_rows = create_split_rows(load_eligible_matches(args.matches_path))
    except ValueError as error:
        parser.error(str(error))

    args.output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["match_id", "match_date", "split", "chasing_team_won"]
    with args.output_path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(split_rows)

    print(f"Saved {len(split_rows):,} eligible match splits to {args.output_path}")
    print("\n".join(format_split_report(split_rows)))


if __name__ == "__main__":
    main()
