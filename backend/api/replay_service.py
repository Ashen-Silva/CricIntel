"""Load eligible match replays from the validated processed dataset."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterator


class ReplayDatasetError(Exception):
    """Raised when the replay dataset is missing or inconsistent."""


@dataclass(frozen=True)
class ReplayMatch:
    match_id: str
    match_date: str
    season: str
    team_1: str
    team_2: str
    chasing_team: str
    defending_team: str
    target_runs: int
    recorded_winner: str
    chasing_team_won: bool


@dataclass(frozen=True)
class ReplayDelivery:
    delivery_index: int
    over_index: int
    delivery_in_over: int
    team_runs_added: int
    extra_types: tuple[str, ...]
    dismissal_types: tuple[str, ...]
    total_runs: int
    wickets_lost: int
    legal_balls_used: int
    runs_needed: int
    balls_left: int
    wickets_in_hand: int
    chase_status: str


@dataclass(frozen=True)
class ReplayRecord:
    match: ReplayMatch
    deliveries: tuple[ReplayDelivery, ...]


class ReplayService:
    def __init__(self, replays: dict[str, ReplayRecord]) -> None:
        self._replays = replays
        self._matches = tuple(
            sorted(
                (record.match for record in replays.values()),
                key=lambda match: (match.match_date, match.match_id),
                reverse=True,
            )
        )

    @classmethod
    def load(cls, data_dir: Path) -> "ReplayService":
        match_rows = _read_csv(
            data_dir / "matches.csv",
            {
                "match_id",
                "match_date",
                "season",
                "team_1",
                "team_2",
                "recorded_winner",
                "chase_eligible",
                "chasing_team_won",
            },
        )
        eligible = _eligible_matches(match_rows)
        if not eligible:
            raise ReplayDatasetError("No eligible chase matches were found.")

        _add_chase_innings(data_dir / "innings.csv", eligible)
        delivery_rows = _load_delivery_rows(data_dir / "deliveries.csv", eligible)
        replays = _load_chase_states(
            data_dir / "chase_states.csv", eligible, delivery_rows
        )
        return cls(replays)

    @property
    def matches(self) -> tuple[ReplayMatch, ...]:
        return self._matches

    def get(self, match_id: str) -> ReplayRecord | None:
        return self._replays.get(match_id)


def _read_csv(path: Path, required: set[str]) -> list[dict[str, str]]:
    return list(_iter_csv(path, required))


def _iter_csv(path: Path, required: set[str]) -> Iterator[dict[str, str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None:
                raise ReplayDatasetError(f"Dataset file has no header: {path.name}.")
            missing = required - set(reader.fieldnames)
            if missing:
                missing_columns = ", ".join(sorted(missing))
                raise ReplayDatasetError(
                    f"{path.name} is missing required columns: {missing_columns}."
                )
            for row in reader:
                if row and any(
                    value is not None and value != "" for value in row.values()
                ):
                    yield row
    except (OSError, UnicodeError, csv.Error) as error:
        raise ReplayDatasetError(f"Unable to read replay data: {path.name}.") from error


def _eligible_matches(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    eligible = {}
    for row in rows:
        match_id = row["match_id"]
        if row["chase_eligible"] not in {"0", "1"}:
            raise ReplayDatasetError(
                f"Invalid chase eligibility value for match {match_id}."
            )
        if row["chase_eligible"] == "0":
            continue
        if match_id in eligible:
            raise ReplayDatasetError(f"Duplicate match row for match {match_id}.")
        try:
            date.fromisoformat(row["match_date"])
        except (TypeError, ValueError) as error:
            raise ReplayDatasetError(
                f"Invalid match date for eligible match {match_id}."
            ) from error
        if row["chasing_team_won"] not in {"0", "1"}:
            raise ReplayDatasetError(
                f"Invalid chase outcome for eligible match {match_id}."
            )
        eligible[match_id] = row
    return eligible


def _add_chase_innings(
    path: Path, eligible: dict[str, dict[str, str]]
) -> None:
    found = set()
    for row in _iter_csv(
        path,
        {
            "match_id",
            "innings_number",
            "batting_team",
            "scheduled_overs",
            "target_runs",
            "is_super_over",
        },
    ):
        match_id = row["match_id"]
        if match_id not in eligible or row["innings_number"] != "2":
            continue
        if match_id in found:
            raise ReplayDatasetError(f"Duplicate chase innings for match {match_id}.")
        found.add(match_id)
        if row["is_super_over"] != "0" or row["scheduled_overs"] != "20":
            raise ReplayDatasetError(
                f"Eligible match {match_id} has an unsupported chase innings."
            )
        target_runs = _int(row["target_runs"], "target_runs", match_id)
        if target_runs <= 0:
            raise ReplayDatasetError(
                f"Invalid target_runs value for eligible match {match_id}."
            )
        match_row = eligible[match_id]
        chasing_team = row["batting_team"]
        if chasing_team not in {match_row["team_1"], match_row["team_2"]}:
            raise ReplayDatasetError(
                f"Chasing team is not listed for eligible match {match_id}."
            )
        if match_row["recorded_winner"] not in {
            match_row["team_1"],
            match_row["team_2"],
        }:
            raise ReplayDatasetError(
                f"Recorded winner is not listed for eligible match {match_id}."
            )
        if (match_row["recorded_winner"] == chasing_team) != (
            match_row["chasing_team_won"] == "1"
        ):
            raise ReplayDatasetError(
                f"Chase outcome does not match the recorded winner for match {match_id}."
            )
        defending_team = (
            match_row["team_2"]
            if chasing_team == match_row["team_1"]
            else match_row["team_1"]
        )
        eligible[match_id]["_chasing_team"] = chasing_team
        eligible[match_id]["_defending_team"] = defending_team
        eligible[match_id]["_target_runs"] = str(target_runs)
    if found != set(eligible):
        missing = sorted(set(eligible) - found)
        raise ReplayDatasetError(
            f"Eligible matches are missing chase innings: {', '.join(missing[:5])}."
        )


def _load_delivery_rows(
    path: Path, eligible: dict[str, dict[str, str]]
) -> dict[tuple[str, int], dict[str, int | tuple[str, ...]]]:
    deliveries = {}
    for row in _iter_csv(
        path,
        {
            "match_id",
            "innings_number",
            "delivery_index",
            "over_index",
            "delivery_in_over",
            "team_runs_added",
            "extra_types",
            "dismissal_types",
        },
    ):
        match_id = row["match_id"]
        if match_id not in eligible or row["innings_number"] != "2":
            continue
        delivery_index = _int(row["delivery_index"], "delivery_index", match_id)
        key = (match_id, delivery_index)
        if key in deliveries:
            raise ReplayDatasetError(
                f"Duplicate delivery {delivery_index} for match {match_id}."
            )
        deliveries[key] = {
            "over_index": _int(row["over_index"], "over_index", match_id),
            "delivery_in_over": _int(
                row["delivery_in_over"], "delivery_in_over", match_id
            ),
            "team_runs_added": _int(
                row["team_runs_added"], "team_runs_added", match_id
            ),
            "extra_types": _split_types(row["extra_types"]),
            "dismissal_types": _split_types(row["dismissal_types"]),
        }
    return deliveries


def _load_chase_states(
    path: Path,
    eligible: dict[str, dict[str, str]],
    delivery_rows: dict[tuple[str, int], dict[str, int | tuple[str, ...]]],
) -> dict[str, ReplayRecord]:
    grouped: dict[str, list[ReplayDelivery]] = {
        match_id: [] for match_id in eligible
    }
    seen = set()
    for row in _iter_csv(
        path,
        {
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
        },
    ):
        match_id = row["match_id"]
        if match_id not in eligible or row["innings_number"] != "2":
            continue
        delivery_index = _int(row["delivery_index"], "delivery_index", match_id)
        key = (match_id, delivery_index)
        if key in seen:
            raise ReplayDatasetError(
                f"Duplicate chase state {delivery_index} for match {match_id}."
            )
        seen.add(key)
        delivery = delivery_rows.get(key)
        if delivery is None:
            raise ReplayDatasetError(
                f"Delivery {delivery_index} has no matching chase state in match {match_id}."
            )
        total_runs = _int(row["total_runs"], "total_runs", match_id)
        wickets_lost = _int(row["wickets_lost"], "wickets_lost", match_id)
        chase_status = row["chase_status"]
        if chase_status not in {
            "In progress",
            "Target reached",
            "All out",
            "Balls exhausted",
        }:
            raise ReplayDatasetError(
                f"Invalid chase status for match {match_id}, delivery {delivery_index}."
            )
        grouped[match_id].append(
            ReplayDelivery(
                delivery_index=delivery_index,
                over_index=int(delivery["over_index"]),
                delivery_in_over=int(delivery["delivery_in_over"]),
                team_runs_added=int(delivery["team_runs_added"]),
                extra_types=tuple(delivery["extra_types"]),
                dismissal_types=tuple(delivery["dismissal_types"]),
                total_runs=total_runs,
                wickets_lost=wickets_lost,
                legal_balls_used=_int(
                    row["legal_balls_used"], "legal_balls_used", match_id
                ),
                runs_needed=_int(row["runs_needed"], "runs_needed", match_id),
                balls_left=_int(row["balls_left"], "balls_left", match_id),
                wickets_in_hand=_int(
                    row["wickets_in_hand"], "wickets_in_hand", match_id
                ),
                chase_status=chase_status,
            )
        )
    if seen != set(delivery_rows):
        missing = sorted(set(delivery_rows) - seen)
        match_id, delivery_index = missing[0]
        raise ReplayDatasetError(
            f"Delivery {delivery_index} has no chase state in match {match_id}."
        )

    replays = {}
    for match_id, match_row in eligible.items():
        deliveries = tuple(
            sorted(grouped[match_id], key=lambda delivery: delivery.delivery_index)
        )
        if not deliveries:
            raise ReplayDatasetError(
                f"Eligible match {match_id} has no chase deliveries."
            )
        replays[match_id] = ReplayRecord(
            match=ReplayMatch(
                match_id=match_id,
                match_date=match_row["match_date"],
                season=match_row["season"],
                team_1=match_row["team_1"],
                team_2=match_row["team_2"],
                chasing_team=match_row["_chasing_team"],
                defending_team=match_row["_defending_team"],
                target_runs=int(match_row["_target_runs"]),
                recorded_winner=match_row["recorded_winner"],
                chasing_team_won=match_row["chasing_team_won"] == "1",
            ),
            deliveries=deliveries,
        )
    return replays


def _int(value: str | None, column: str, match_id: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise ReplayDatasetError(
            f"Invalid {column} value for match {match_id}."
        ) from error


def _split_types(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())
