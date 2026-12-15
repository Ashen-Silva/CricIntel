# Combines the two-match CSV exports into chases_sample.csv for basic chase-state checking.

# Combine two IPL chase exports into one sample dataset.

import csv
from pathlib import Path


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    processed_dir = project_root / "data" / "processed"
    match_ids = ("1082591", "1370353")
    output_path = processed_dir / "chases_sample.csv"

    fieldnames = []
    rows = []

    for match_id in match_ids:
        source_path = processed_dir / f"{match_id}.csv"
        with source_path.open(encoding="utf-8", newline="") as source_file:
            reader = csv.DictReader(source_file)
            columns = reader.fieldnames

            if not columns or not {"Match ID", "Chasing team won"}.issubset(columns):
                raise ValueError(f"{source_path.name} is missing required columns.")
            if fieldnames and columns != fieldnames:
                raise ValueError(f"{source_path.name} has a different CSV header.")

            fieldnames = columns
            rows.extend(reader)

    with output_path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved {len(rows)} delivery rows to {output_path}")


if __name__ == "__main__":
    main()