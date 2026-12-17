# Load the validated processed CSV dataset into PostgreSQL.

import argparse
import csv
import os
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


TABLE_SPECS = {
    "matches": {
        "columns": (
            "match_id",
            "match_date",
            "season",
            "team_1",
            "team_2",
            "recorded_winner",
            "chase_eligible",
            "exclusion_reason",
            "chasing_team_won",
        ),
        "keys": ("match_id",),
        "dates": {"match_date"},
        "decimals": set(),
        "booleans": {"chase_eligible"},
        "integers": {"chasing_team_won"},
        "nullable": {"recorded_winner", "exclusion_reason", "chasing_team_won"},
        "required_text": {"match_id", "season", "team_1", "team_2"},
    },
    "innings": {
        "columns": (
            "match_id",
            "innings_number",
            "batting_team",
            "scheduled_overs",
            "target_runs",
            "is_super_over",
        ),
        "keys": ("match_id", "innings_number"),
        "dates": set(),
        "decimals": {"scheduled_overs"},
        "booleans": {"is_super_over"},
        "integers": {"innings_number", "target_runs"},
        "nullable": {"scheduled_overs", "target_runs"},
        "required_text": {"match_id", "batting_team"},
    },
    "deliveries": {
        "columns": (
            "match_id",
            "innings_number",
            "delivery_index",
            "over_index",
            "delivery_in_over",
            "team_runs_added",
            "extra_types",
            "dismissal_types",
            "is_legal_ball",
        ),
        "keys": ("match_id", "innings_number", "delivery_index"),
        "dates": set(),
        "decimals": set(),
        "booleans": {"is_legal_ball"},
        "integers": {
            "innings_number",
            "delivery_index",
            "over_index",
            "delivery_in_over",
            "team_runs_added",
        },
        "nullable": set(),
        "required_text": {"match_id"},
    },
    "chase_states": {
        "columns": (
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
        ),
        "keys": ("match_id", "innings_number", "delivery_index"),
        "dates": set(),
        "decimals": set(),
        "booleans": set(),
        "integers": {
            "innings_number",
            "delivery_index",
            "total_runs",
            "wickets_lost",
            "legal_balls_used",
            "runs_needed",
            "balls_left",
            "wickets_in_hand",
        },
        "nullable": set(),
        "required_text": {"match_id", "chase_status"},
    },
}


def parse_value(
    table: str, column: str, value: str, line_number: int
) -> object:
    spec = TABLE_SPECS[table]
    if value == "" and column in spec["nullable"]:
        return None
    if value == "" and column in spec["required_text"]:
        raise ValueError(f"{table}.csv row {line_number} has an empty {column}.")

    try:
        if column in spec["dates"]:
            return date.fromisoformat(value)
        if column in spec["decimals"]:
            number = Decimal(value)
            if not number.is_finite():
                raise InvalidOperation
            return number
        if column in spec["booleans"]:
            if value not in {"0", "1"}:
                raise ValueError("expected 0 or 1")
            return value == "1"
        if column in spec["integers"]:
            return int(value)
    except (InvalidOperation, ValueError) as error:
        raise ValueError(
            f"{table}.csv row {line_number} has invalid {column}: {value!r}."
        ) from error
    return value


def read_table(data_dir: Path, table: str) -> list[dict[str, object]]:
    path = data_dir / f"{table}.csv"
    spec = TABLE_SPECS[table]
    with path.open(encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != list(spec["columns"]):
            raise ValueError(
                f"{path.name} has unexpected columns. Expected: "
                f"{', '.join(spec['columns'])}"
            )
        return [
            {
                column: parse_value(table, column, row[column], line_number)
                for column in spec["columns"]
            }
            for line_number, row in enumerate(reader, start=2)
        ]


def row_key(table: str, row: dict[str, object]) -> tuple:
    return tuple(row[column] for column in TABLE_SPECS[table]["keys"])


def validate_unique_keys(table: str, rows: list[dict[str, object]]) -> set[tuple]:
    keys = [row_key(table, row) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError(f"{table}.csv contains duplicate primary keys.")
    return set(keys)


def load_dataset(data_dir: Path) -> dict[str, list[dict[str, object]]]:
    dataset = {
        table: read_table(data_dir, table)
        for table in TABLE_SPECS
    }
    if not dataset["matches"]:
        raise ValueError("matches.csv contains no rows.")

    match_keys = validate_unique_keys("matches", dataset["matches"])
    innings_keys = validate_unique_keys("innings", dataset["innings"])
    delivery_keys = validate_unique_keys("deliveries", dataset["deliveries"])
    validate_unique_keys("chase_states", dataset["chase_states"])

    if any((row["match_id"],) not in match_keys for row in dataset["innings"]):
        raise ValueError("innings.csv contains a match_id missing from matches.csv.")
    if any(
        (row["match_id"], row["innings_number"]) not in innings_keys
        for row in dataset["deliveries"]
    ):
        raise ValueError(
            "deliveries.csv contains an innings key missing from innings.csv."
        )
    if any(
        (row["match_id"], row["innings_number"], row["delivery_index"])
        not in delivery_keys
        for row in dataset["chase_states"]
    ):
        raise ValueError(
            "chase_states.csv contains a delivery key missing from deliveries.csv."
        )
    return dataset


def build_upsert_statement(table: str) -> str:
    spec = TABLE_SPECS[table]
    columns = spec["columns"]
    keys = spec["keys"]
    updates = [column for column in columns if column not in keys]
    placeholders = ", ".join(["%s"] * len(columns))
    assignments = ", ".join(
        f"{column} = EXCLUDED.{column}" for column in updates
    )
    return (
        f"INSERT INTO {table} ({', '.join(columns)}) "
        f"VALUES ({placeholders}) "
        f"ON CONFLICT ({', '.join(keys)}) DO UPDATE SET {assignments}"
    )


def import_dataset(database_url: str, data_dir: Path) -> dict[str, int]:
    dataset = load_dataset(data_dir)
    try:
        import psycopg
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "PostgreSQL support is missing. Install dependencies with "
            "'python -m pip install -r requirements.txt'."
        ) from error

    counts = {table: len(rows) for table, rows in dataset.items()}
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            for table, rows in dataset.items():
                statement = build_upsert_statement(table)
                values = [
                    tuple(row[column] for column in TABLE_SPECS[table]["columns"])
                    for row in rows
                ]
                cursor.executemany(statement, values)

            for table, expected_count in counts.items():
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                actual_count = cursor.fetchone()[0]
                if actual_count != expected_count:
                    raise ValueError(
                        f"{table} contains {actual_count:,} rows after import; "
                        f"expected {expected_count:,}. The transaction was rolled back. "
                        "Use a database containing only this dataset."
                    )
    return counts


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Import validated CSV tables into PostgreSQL."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=project_root / "data" / "processed",
        help="Directory containing matches, innings, deliveries, and chase_states CSVs.",
    )
    args = parser.parse_args()

    database_url = os.environ.get("CRICINTEL_DATABASE_URL")
    if not database_url:
        parser.error(
            "Set CRICINTEL_DATABASE_URL to the PostgreSQL connection URL."
        )
    if not args.data_dir.is_dir():
        parser.error(f"Dataset directory not found: {args.data_dir}")

    try:
        counts = import_dataset(database_url, args.data_dir)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))

    print("PostgreSQL import complete; verified database row counts:")
    for table, count in counts.items():
        print(f"  {table}: {count:,}")


if __name__ == "__main__":
    main()
