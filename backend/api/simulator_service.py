"""Empirically simulate a chase by resampling historical delivery transitions."""

import csv
from dataclasses import dataclass
from pathlib import Path
import random

from backend.api.replay_service import ReplayService


MIN_REFERENCE_TRANSITIONS = 30
MAX_REFERENCE_TRANSITIONS = 300


class ChaseSimulatorError(Exception):
    """Raised when the historical delivery data cannot support a simulation."""


@dataclass(frozen=True)
class DeliveryTransition:
    runs_needed: int
    balls_left: int
    wickets_in_hand: int
    runs_added: int
    wickets_lost: int
    legal_balls_used: int
    required_run_rate: float


@dataclass(frozen=True)
class SimulationState:
    runs_needed: int
    balls_left: int
    wickets_in_hand: int


class ChaseSimulator:
    def __init__(
        self,
        transitions: list[DeliveryTransition],
        training_matches: int,
    ) -> None:
        self._transitions = transitions
        self._training_matches = training_matches
        self._by_phase_and_wickets: dict[
            tuple[int, int], list[DeliveryTransition]
        ] = {}
        self._pool_cache: dict[
            tuple[int, int, int], tuple[DeliveryTransition, ...]
        ] = {}
        for transition in transitions:
            phase = _overs_remaining_bucket(transition.balls_left)
            key = (phase, transition.wickets_in_hand)
            self._by_phase_and_wickets.setdefault(key, []).append(transition)

    @classmethod
    def load(cls, data_dir: Path, replay_service: ReplayService) -> "ChaseSimulator":
        training_matches = _read_training_match_ids(data_dir / "match_splits.csv")
        transitions = []
        used_matches = 0

        for match in replay_service.matches:
            if match.match_id not in training_matches:
                continue
            record = replay_service.get(match.match_id)
            if record is None:
                raise ChaseSimulatorError(
                    f"Training match {match.match_id} has no eligible replay."
                )
            previous_runs = 0
            previous_wickets = 0
            previous_legal_balls = 0
            previous_in_progress = True
            for delivery in record.deliveries:
                if not previous_in_progress:
                    break
                runs_added = delivery.total_runs - previous_runs
                wickets_lost = delivery.wickets_lost - previous_wickets
                legal_balls_used = (
                    delivery.legal_balls_used - previous_legal_balls
                )
                balls_left = 120 - previous_legal_balls
                runs_needed = match.target_runs - previous_runs
                if (
                    runs_added < 0
                    or wickets_lost not in {0, 1}
                    or legal_balls_used not in {0, 1}
                    or balls_left <= 0
                    or runs_needed <= 0
                ):
                    raise ChaseSimulatorError(
                        f"Invalid delivery transition in training match {match.match_id}."
                    )
                transitions.append(
                    DeliveryTransition(
                        runs_needed=runs_needed,
                        balls_left=balls_left,
                        wickets_in_hand=10 - previous_wickets,
                        runs_added=runs_added,
                        wickets_lost=wickets_lost,
                        legal_balls_used=legal_balls_used,
                        required_run_rate=(
                            runs_needed * 6 / balls_left
                        ),
                    )
                )
                previous_runs = delivery.total_runs
                previous_wickets = delivery.wickets_lost
                previous_legal_balls = delivery.legal_balls_used
                previous_in_progress = delivery.chase_status == "In progress"
            used_matches += 1

        if not transitions:
            raise ChaseSimulatorError(
                "No eligible training deliveries are available for simulation."
            )
        return cls(transitions, used_matches)

    @property
    def training_matches(self) -> int:
        return self._training_matches

    def simulate(
        self,
        state: SimulationState,
        simulation_counts: list[int],
        seed: int,
    ) -> dict:
        pool = self._reference_pool(state)
        if not pool:
            raise ChaseSimulatorError(
                "No historical delivery transitions support this chase state."
            )

        rng = random.Random(seed)
        cumulative_wins = 0
        cumulative_reasons = {
            "target_reached": 0,
            "all_out": 0,
            "balls_exhausted": 0,
        }
        checkpoints = []
        simulations_completed = 0
        for checkpoint in simulation_counts:
            while simulations_completed < checkpoint:
                won, reason = self._simulate_one(state, rng)
                cumulative_wins += int(won)
                cumulative_reasons[reason] += 1
                simulations_completed += 1
            win_probability = cumulative_wins / simulations_completed
            previous_probability = (
                checkpoints[-1]["chasing_team_win_probability"]
                if checkpoints
                else None
            )
            checkpoints.append(
                {
                    "simulations": simulations_completed,
                    "chasing_team_wins": cumulative_wins,
                    "defending_team_wins": (
                        simulations_completed - cumulative_wins
                    ),
                    "chasing_team_win_probability": win_probability,
                    "change_from_previous": (
                        None
                        if previous_probability is None
                        else abs(win_probability - previous_probability)
                    ),
                    "outcome_distribution": dict(cumulative_reasons),
                }
            )
        return {
            "state": {
                "runs_needed": state.runs_needed,
                "balls_left": state.balls_left,
                "wickets_in_hand": state.wickets_in_hand,
            },
            "seed": seed,
            "method": "historical_transition_resampling",
            "reference_training_matches": self._training_matches,
            "initial_transition_support": len(pool),
            "checkpoints": checkpoints,
        }

    def _simulate_one(
        self,
        initial_state: SimulationState,
        rng: random.Random,
    ) -> tuple[bool, str]:
        state = initial_state
        events = 0
        while True:
            events += 1
            if events > 2000:
                raise ChaseSimulatorError(
                    "A simulated innings exceeded the delivery safety limit."
                )
            pool = self._reference_pool(state)
            if not pool:
                raise ChaseSimulatorError(
                    "A simulated chase reached a state without historical "
                    "delivery support."
                )
            transition = rng.choice(pool)
            state = SimulationState(
                runs_needed=max(0, state.runs_needed - transition.runs_added),
                balls_left=max(
                    0, state.balls_left - transition.legal_balls_used
                ),
                wickets_in_hand=max(
                    0, state.wickets_in_hand - transition.wickets_lost
                ),
            )
            if state.runs_needed == 0:
                return True, "target_reached"
            if state.wickets_in_hand == 0:
                return False, "all_out"
            if state.balls_left == 0:
                return False, "balls_exhausted"

    def _reference_pool(
        self, state: SimulationState
    ) -> tuple[DeliveryTransition, ...]:
        phase = _overs_remaining_bucket(state.balls_left)
        rate = state.runs_needed * 6 / state.balls_left
        rate_bucket = int(rate // 2)
        cache_key = (phase, state.wickets_in_hand, rate_bucket)
        if cache_key in self._pool_cache:
            return self._pool_cache[cache_key]

        candidates = []
        for wicket_distance in range(3):
            for phase_distance in range(4):
                for candidate_phase in _nearby_buckets(phase, phase_distance):
                    for candidate_wickets in _nearby_values(
                        state.wickets_in_hand, wicket_distance, 1, 10
                    ):
                        candidates.extend(
                            self._by_phase_and_wickets.get(
                                (candidate_phase, candidate_wickets), ()
                            )
                        )
                if len(candidates) >= MIN_REFERENCE_TRANSITIONS:
                    break
            if len(candidates) >= MIN_REFERENCE_TRANSITIONS:
                break

        candidates.sort(
            key=lambda item: (
                abs(item.required_run_rate - rate),
                abs(_overs_remaining_bucket(item.balls_left) - phase),
                abs(item.wickets_in_hand - state.wickets_in_hand),
            )
        )
        pool = tuple(candidates[:MAX_REFERENCE_TRANSITIONS])
        self._pool_cache[cache_key] = pool
        return pool


def _read_training_match_ids(path: Path) -> set[str]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {"match_id", "split"}
            missing = required - set(reader.fieldnames or ())
            if missing:
                raise ChaseSimulatorError(
                    f"Match splits CSV is missing columns: {', '.join(sorted(missing))}."
                )
            training_ids = set()
            seen = set()
            for row in reader:
                match_id = row["match_id"]
                if not match_id or match_id in seen:
                    raise ChaseSimulatorError(
                        "Match splits CSV contains an empty or duplicate match_id."
                    )
                seen.add(match_id)
                if row["split"] == "train":
                    training_ids.add(match_id)
        return training_ids
    except (OSError, UnicodeError, csv.Error) as error:
        raise ChaseSimulatorError(
            f"Unable to read match splits CSV: {path.name}."
        ) from error


def _overs_remaining_bucket(balls_left: int) -> int:
    return (balls_left + 5) // 6


def _nearby_buckets(value: int, distance: int) -> tuple[int, ...]:
    if distance == 0:
        return (value,)
    return (value - distance, value + distance)


def _nearby_values(
    value: int, distance: int, minimum: int, maximum: int
) -> tuple[int, ...]:
    if distance == 0:
        return (value,)
    return tuple(
        candidate
        for candidate in (value - distance, value + distance)
        if minimum <= candidate <= maximum
    )
