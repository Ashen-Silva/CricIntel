# Load model artifacts and expose isolated prediction methods.

from dataclasses import dataclass
from datetime import date
import json
import math
from pathlib import Path
from typing import Any

import joblib


CHASE_MODEL_VERSION = "chase-logistic-v1"
FORECAST_MODEL_VERSION = "first-innings-linear-v1"
CHASE_FEATURES = ("runs_needed", "balls_left", "wickets_in_hand")
FORECAST_FEATURES = ("legal_balls_used", "wickets_lost", "current_runs")
FORECAST_CHECKPOINTS = (36, 60, 90)
DATASET_VERSION = (
    "cricsheet-ipl-male-2026-12-07-sha256-"
    "96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c"
)


class ModelArtifactError(Exception):
    pass


@dataclass(frozen=True)
class ModelArtifact:
    estimator: Any
    model_version: str
    training_matches: int | None
    training_observations: int
    checkpoints_balls: tuple[int, ...] = ()
    training_date_range: tuple[str, str] | None = None

    @property
    def has_training_evidence(self) -> bool:
        return (
            self.training_observations > 0
            and (self.training_matches is None or self.training_matches > 0)
        )

    def support(self) -> dict[str, int | None]:
        return {
            "training_matches": self.training_matches,
            "training_observations": self.training_observations,
        }


@dataclass(frozen=True)
class PredictionService:
    chase: ModelArtifact
    first_innings: ModelArtifact

    @classmethod
    def load(cls, models_dir: Path) -> "PredictionService":
        chase_metadata = _read_metadata(models_dir / "chase_win_probability.json")
        forecast_metadata = _read_metadata(
            models_dir / "first_innings_forecast.json"
        )

        chase_split = chase_metadata.get("training_split", {})
        chase = ModelArtifact(
            estimator=_load_estimator(
                models_dir / "chase_win_probability.joblib"
            ),
            model_version=_required_version(
                chase_metadata, CHASE_MODEL_VERSION, "chase model"
            ),
            training_matches=_optional_nonnegative_int(
                chase_split.get("match_count"), "chase training match_count"
            ),
            training_observations=_required_nonnegative_int(
                chase_split.get("observation_count"),
                "chase training observation_count",
            ),
            training_date_range=_required_date_range(
                chase_split.get("date_range"), "chase training date_range"
            ),
        )

        forecast = ModelArtifact(
            estimator=_load_estimator(
                models_dir / "first_innings_forecast.joblib"
            ),
            model_version=_required_version(
                forecast_metadata, FORECAST_MODEL_VERSION, "forecast model"
            ),
            training_matches=_optional_nonnegative_int(
                forecast_metadata.get("training_matches"),
                "forecast training_matches",
            ),
            training_observations=_required_nonnegative_int(
                forecast_metadata.get("training_observations"),
                "forecast training_observations",
            ),
            checkpoints_balls=_required_checkpoints(forecast_metadata),
        )

        if tuple(chase_metadata.get("features", ())) != CHASE_FEATURES:
            raise ModelArtifactError(
                "Chase model features do not match the API prediction inputs."
            )
        if tuple(forecast_metadata.get("features", ())) != FORECAST_FEATURES:
            raise ModelArtifactError(
                "First-innings model features do not match the API prediction inputs."
            )
        if forecast.checkpoints_balls != FORECAST_CHECKPOINTS:
            raise ModelArtifactError(
                "First-innings model checkpoints do not match the API contract."
            )
        return cls(chase=chase, first_innings=forecast)

    def predict_chase(
        self, runs_needed: int, balls_left: int, wickets_in_hand: int
    ) -> float:
        probability = float(
            self.chase.estimator.predict_proba(
                [[runs_needed, balls_left, wickets_in_hand]]
            )[0][1]
        )
        if not 0 <= probability <= 1:
            raise ModelArtifactError(
                "Chase model returned a probability outside the range 0 to 1."
            )
        return probability

    def forecast_first_innings(
        self, current_runs: int, legal_balls_used: int, wickets_lost: int
    ) -> float:
        prediction = float(
            self.first_innings.estimator.predict(
                [[legal_balls_used, wickets_lost, current_runs]]
            )[0]
        )
        if not math.isfinite(prediction):
            raise ModelArtifactError(
                "First-innings model returned a non-finite forecast."
            )
        return max(float(current_runs), prediction)


def _read_metadata(path: Path) -> dict:
    if not path.is_file():
        raise ModelArtifactError(f"Required model metadata is missing: {path.name}.")
    try:
        metadata = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ModelArtifactError(
            f"Unable to read model metadata: {path.name}."
        ) from error
    if not isinstance(metadata, dict):
        raise ModelArtifactError(f"Model metadata must be a JSON object: {path.name}.")
    return metadata


def _load_estimator(path: Path) -> Any:
    if not path.is_file():
        raise ModelArtifactError(f"Required model artifact is missing: {path.name}.")
    return joblib.load(path)


def _required_version(metadata: dict, expected: str, description: str) -> str:
    version = metadata.get("model_version")
    if version != expected:
        raise ModelArtifactError(
            f"Unsupported {description} version: {version!r}; expected {expected!r}."
        )
    return version


def _required_nonnegative_int(value: object, description: str) -> int:
    if type(value) is not int or value < 0:
        raise ModelArtifactError(f"Invalid {description} in model metadata.")
    return value


def _optional_nonnegative_int(value: object, description: str) -> int | None:
    if value is None:
        return None
    return _required_nonnegative_int(value, description)


def _required_checkpoints(metadata: dict) -> tuple[int, ...]:
    checkpoints = metadata.get("checkpoints_balls")
    if (
        not isinstance(checkpoints, list)
        or not checkpoints
        or any(type(value) is not int or value <= 0 for value in checkpoints)
    ):
        raise ModelArtifactError(
            "Invalid first-innings checkpoint list in model metadata."
        )
    return tuple(checkpoints)


def _required_date_range(value: object, description: str) -> tuple[str, str]:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or any(not isinstance(item, str) for item in value)
    ):
        raise ModelArtifactError(f"Invalid {description} in model metadata.")
    try:
        start, end = (date.fromisoformat(item) for item in value)
    except ValueError as error:
        raise ModelArtifactError(f"Invalid {description} in model metadata.") from error
    if start > end:
        raise ModelArtifactError(f"Invalid {description} in model metadata.")
    return value[0], value[1]
