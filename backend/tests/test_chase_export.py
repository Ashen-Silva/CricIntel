# Tests that chase CSV exports contain correct chasing-team win or loss labels.

# Verify the outcome labels written by the IPL CSV exporter.

import csv
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ARCHIVE_PATH = PROJECT_ROOT / "data" / "raw" / "ipl_male_json.zip"


class ChaseExportTests(unittest.TestCase):
    def test_csv_outcome_labels(self):
        cases = [("1082591", "0"), ("1370353", "1"), ("1082625", "")]

        with TemporaryDirectory() as directory:
            project = Path(directory)
            scripts = project / "backend" / "scripts"
            shutil.copytree(PROJECT_ROOT / "backend" / "scripts", scripts)

            raw = project / "data" / "raw"
            raw.mkdir(parents=True)
            shutil.copyfile(ARCHIVE_PATH, raw / ARCHIVE_PATH.name)

            for match_id, expected_label in cases:
                with self.subTest(match_id=match_id):
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(scripts / "inspect_ipl.py"),
                            match_id,
                            "--csv",
                        ],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

                    csv_path = project / "data" / "processed" / f"{match_id}.csv"
                    with csv_path.open(encoding="utf-8", newline="") as csv_file:
                        rows = list(csv.DictReader(csv_file))

                    self.assertTrue(rows, "Expected at least one exported delivery.")
                    labels = {row["Chasing team won"] for row in rows}
                    self.assertEqual(labels, {expected_label})