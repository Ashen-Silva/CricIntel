"""Aggregate player and team statistics from the source Cricsheet archive."""

import json
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile, ZipFile


class AnalyticsDatasetError(Exception):
    """Raised when the source archive cannot provide valid analytics data."""


_BOWLER_WICKET_TYPES = {
    "bowled",
    "caught",
    "caught and bowled",
    "hit the ball twice",
    "hit wicket",
    "lbw",
    "stumped",
}
_NON_BOWLER_CONCESSIONS = {"byes", "legbyes", "penalty"}


@dataclass(frozen=True, slots=True)
class _Match:
    season: str
    venue: str
    teams: tuple[str, ...]
    winner: str | None


@dataclass(frozen=True, slots=True)
class _Delivery:
    match_id: str
    innings_number: int
    season: str
    venue: str
    batting_team: str
    bowling_team: str
    batter: str
    bowler: str
    runs: int
    batter_runs: int
    bowling_runs: int
    legal: bool
    batter_faced_ball: bool
    batter_dismissals: int
    bowler_wickets: int
    team_wickets: int
    phase: str


class PlayerAnalyticsService:
    def __init__(
        self,
        matches: dict[str, _Match],
        deliveries: tuple[_Delivery, ...],
        players: tuple[str, ...],
        teams: tuple[str, ...],
        seasons: tuple[str, ...],
        venues: tuple[str, ...],
    ) -> None:
        self._matches = matches
        self._deliveries = deliveries
        self.players = players
        self.teams = teams
        self.seasons = seasons
        self.venues = venues

    @classmethod
    def load(cls, archive_path: Path) -> "PlayerAnalyticsService":
        try:
            with ZipFile(archive_path) as archive:
                match_names = sorted(
                    (
                        name
                        for name in archive.namelist()
                        if name.endswith(".json")
                        and name[:-5].isdigit()
                    ),
                    key=lambda name: int(name[:-5]),
                )
                if not match_names:
                    raise AnalyticsDatasetError(
                        "The Cricsheet archive contains no match records."
                    )

                matches: dict[str, _Match] = {}
                deliveries: list[_Delivery] = []
                players: set[str] = set()
                teams: set[str] = set()
                seasons: set[str] = set()
                venues: set[str] = set()
                for name in match_names:
                    match_id = name[:-5]
                    try:
                        match = json.loads(archive.read(name))
                        info = match["info"]
                        match_teams = tuple(info["teams"])
                        season = str(info["season"])
                        venue = str(info.get("venue") or "Unknown venue")
                        winner = info.get("outcome", {}).get("winner")
                        innings = match["innings"]
                    except (KeyError, TypeError, ValueError) as error:
                        raise AnalyticsDatasetError(
                            f"Invalid match record in {name}."
                        ) from error
                    if len(match_teams) != 2 or not season or not innings:
                        raise AnalyticsDatasetError(
                            f"Invalid match metadata in {name}."
                        )

                    matches[match_id] = _Match(
                        season=season,
                        venue=venue,
                        teams=match_teams,
                        winner=winner if isinstance(winner, str) else None,
                    )
                    teams.update(match_teams)
                    seasons.add(season)
                    venues.add(venue)

                    for innings_number, innings_record in enumerate(innings, start=1):
                        if innings_record.get("super_over"):
                            continue
                        batting_team = innings_record.get("team")
                        if batting_team not in match_teams:
                            raise AnalyticsDatasetError(
                                f"Invalid batting team in match {match_id}."
                            )
                        bowling_team = next(
                            team for team in match_teams if team != batting_team
                        )
                        legal_balls_used = 0
                        try:
                            for over in innings_record["overs"]:
                                for delivery in over["deliveries"]:
                                    batter = delivery["batter"]
                                    bowler = delivery["bowler"]
                                    runs = delivery["runs"]
                                    extras = delivery.get("extras", {})
                                    wickets = delivery.get("wickets", [])
                                    batter_runs = int(runs["batter"])
                                    total_runs = int(runs["total"])
                                    if (
                                        batter_runs < 0
                                        or total_runs < batter_runs
                                        or not isinstance(extras, dict)
                                    ):
                                        raise ValueError("invalid delivery runs")
                                    legal = "wides" not in extras and "noballs" not in extras
                                    phase = (
                                        "powerplay"
                                        if legal_balls_used < 36
                                        else "middle"
                                        if legal_balls_used < 90
                                        else "death"
                                    )
                                    dismissal_types = [
                                        wicket["kind"] for wicket in wickets
                                    ]
                                    batter_dismissals = sum(
                                        1
                                        for wicket in wickets
                                        if wicket.get("player_out") == batter
                                        and wicket["kind"] != "retired hurt"
                                    )
                                    bowler_wickets = sum(
                                        1
                                        for wicket in wickets
                                        if wicket["kind"] in _BOWLER_WICKET_TYPES
                                    )
                                    team_wickets = sum(
                                        kind != "retired hurt"
                                        for kind in dismissal_types
                                    )
                                    excluded_runs = sum(
                                        int(value)
                                        for kind, value in extras.items()
                                        if kind in _NON_BOWLER_CONCESSIONS
                                    )
                                    bowling_runs = total_runs - excluded_runs
                                    if bowling_runs < 0:
                                        raise ValueError("invalid bowling runs")
                                    deliveries.append(
                                        _Delivery(
                                            match_id=match_id,
                                            innings_number=innings_number,
                                            season=season,
                                            venue=venue,
                                            batting_team=batting_team,
                                            bowling_team=bowling_team,
                                            batter=batter,
                                            bowler=bowler,
                                            runs=total_runs,
                                            batter_runs=batter_runs,
                                            bowling_runs=bowling_runs,
                                            legal=legal,
                                            batter_faced_ball="wides" not in extras,
                                            batter_dismissals=batter_dismissals,
                                            bowler_wickets=bowler_wickets,
                                            team_wickets=team_wickets,
                                            phase=phase,
                                        )
                                    )
                                    players.add(batter)
                                    players.add(bowler)
                                    for wicket in wickets:
                                        player_out = wicket.get("player_out")
                                        if player_out:
                                            players.add(player_out)
                                    if legal:
                                        legal_balls_used += 1
                        except (KeyError, TypeError, ValueError) as error:
                            raise AnalyticsDatasetError(
                                f"Invalid delivery data in match {match_id}."
                            ) from error
        except (OSError, BadZipFile) as error:
            raise AnalyticsDatasetError(
                f"Unable to read Cricsheet archive: {archive_path.name}."
            ) from error

        if not deliveries:
            raise AnalyticsDatasetError(
                "The Cricsheet archive contains no regulation deliveries."
            )
        return cls(
            matches=matches,
            deliveries=tuple(deliveries),
            players=tuple(sorted(players)),
            teams=tuple(sorted(teams)),
            seasons=tuple(sorted(seasons)),
            venues=tuple(sorted(venues)),
        )

    def analyze_player(
        self,
        player: str,
        season: str | None = None,
        venue: str | None = None,
        opponent: str | None = None,
        phase: str | None = None,
    ) -> dict[str, object] | None:
        rows = [
            row
            for row in self._deliveries
            if (row.batter == player or row.bowler == player)
            and _matches_filters(
                row, season, venue, opponent, phase, player=player
            )
        ]
        if not rows:
            return None

        batting = [row for row in rows if row.batter == player]
        bowling = [row for row in rows if row.bowler == player]
        runs = sum(row.batter_runs for row in batting)
        balls_faced = sum(row.batter_faced_ball for row in batting)
        dismissals = sum(row.batter_dismissals for row in batting)
        conceded = sum(row.bowling_runs for row in bowling)
        balls_bowled = sum(row.legal for row in bowling)
        wickets = sum(row.bowler_wickets for row in bowling)
        return {
            "entity_type": "player",
            "entity": player,
            "matches": len({row.match_id for row in rows}),
            "batting_innings": len(
                {(row.match_id, row.innings_number) for row in batting}
            ),
            "runs": runs,
            "balls_faced": balls_faced,
            "strike_rate": _rate(runs * 100, balls_faced),
            "fours": sum(row.batter_runs == 4 for row in batting),
            "sixes": sum(row.batter_runs == 6 for row in batting),
            "dismissals": dismissals,
            "batting_average": _rate(runs, dismissals),
            "bowling_innings": len(
                {(row.match_id, row.innings_number) for row in bowling}
            ),
            "runs_conceded": conceded,
            "legal_balls_bowled": balls_bowled,
            "wickets": wickets,
            "economy": _rate(conceded * 6, balls_bowled),
            "bowling_average": _rate(conceded, wickets),
        }

    def analyze_team(
        self,
        team: str,
        season: str | None = None,
        venue: str | None = None,
        opponent: str | None = None,
        phase: str | None = None,
    ) -> dict[str, object] | None:
        match_ids = {
            match_id
            for match_id, match in self._matches.items()
            if team in match.teams
            and (season is None or match.season == season)
            and (venue is None or match.venue == venue)
            and (
                opponent is None
                or (opponent in match.teams and opponent != team)
            )
        }
        if not match_ids:
            return None
        rows = [
            row
            for row in self._deliveries
            if row.match_id in match_ids
            and (row.batting_team == team or row.bowling_team == team)
            and (phase is None or row.phase == phase)
        ]
        match_count = len(match_ids)
        wins = sum(self._matches[match_id].winner == team for match_id in match_ids)
        losses = sum(
            self._matches[match_id].winner is not None
            and self._matches[match_id].winner != team
            for match_id in match_ids
        )
        batting = [row for row in rows if row.batting_team == team]
        bowling = [row for row in rows if row.bowling_team == team]
        runs = sum(row.runs for row in batting)
        batting_balls = sum(row.legal for row in batting)
        conceded = sum(row.bowling_runs for row in bowling)
        bowling_balls = sum(row.legal for row in bowling)
        return {
            "entity_type": "team",
            "entity": team,
            "matches": match_count,
            "wins": wins,
            "losses": losses,
            "unresolved_results": match_count - wins - losses,
            "team_innings": len(
                {(row.match_id, row.innings_number) for row in batting}
            ),
            "runs_scored": runs,
            "batting_balls": batting_balls,
            "run_rate": _rate(runs * 6, batting_balls),
            "runs_conceded": conceded,
            "bowling_balls": bowling_balls,
            "economy": _rate(conceded * 6, bowling_balls),
            "wickets_lost": sum(row.team_wickets for row in batting),
            "wickets_taken": sum(row.bowler_wickets for row in bowling),
        }


def _matches_filters(
    row: _Delivery,
    season: str | None,
    venue: str | None,
    opponent: str | None,
    phase: str | None,
    player: str,
) -> bool:
    player_team = (
        row.batting_team if row.batter == player else row.bowling_team
    )
    opposing_team = (
        row.bowling_team if player_team == row.batting_team else row.batting_team
    )
    return (
        (season is None or row.season == season)
        and (venue is None or row.venue == venue)
        and (opponent is None or opposing_team == opponent)
        and (phase is None or row.phase == phase)
    )


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, 2)
