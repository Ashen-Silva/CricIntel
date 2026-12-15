#Opens the Cricsheet ZIP and loads a match’s JSON data by match ID.

# Load one IPL match by ID from the Cricsheet ZIP.

import json
from pathlib import Path
from zipfile import ZipFile


def load_ipl_match(archive_path: Path, match_id: str) -> dict:
    with ZipFile(archive_path) as archive:
        with archive.open(f"{match_id}.json") as match_file:
            return json.load(match_file)
