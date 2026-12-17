# Define validated API request and response models.

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChasePredictionRequest(StrictRequest):
    runs_needed: int = Field(ge=0, strict=True)
    balls_left: int = Field(ge=0, le=120, strict=True)
    wickets_in_hand: int = Field(ge=0, le=10, strict=True)
    scheduled_overs: int = Field(ge=1, le=20, strict=True)
    target_revised: bool = Field(strict=True)
    super_over: bool = Field(strict=True)


class FirstInningsForecastRequest(StrictRequest):
    current_runs: int = Field(ge=0, strict=True)
    legal_balls_used: int = Field(ge=0, le=120, strict=True)
    wickets_lost: int = Field(ge=0, le=10, strict=True)
    scheduled_overs: int = Field(ge=1, le=20, strict=True)
    super_over: bool = Field(strict=True)


class ModelSupport(BaseModel):
    training_matches: int | None = Field(ge=0)
    training_observations: int = Field(ge=0)


class EstimatedChaseResponse(BaseModel):
    status: Literal["estimated"]
    chasing_team_win_probability: float = Field(ge=0, le=1)
    model_version: Literal["chase-logistic-v1"]
    dataset_version: str
    support: ModelSupport


class ConfirmedChaseResponse(BaseModel):
    status: Literal["confirmed"]
    chasing_team_win_probability: Literal[0.0, 1.0]
    confirmed_result: Literal["chasing_team_won", "defending_team_won"]
    model_version: Literal["cricket-rules-v1"]
    dataset_version: str
    support: None


class UnavailableChaseResponse(BaseModel):
    status: Literal["unavailable"]
    reason: Literal["insufficient_evidence"]
    chasing_team_win_probability: None
    model_version: Literal["chase-logistic-v1"]
    dataset_version: str
    support: ModelSupport


class EstimatedForecastResponse(BaseModel):
    status: Literal["estimated"]
    predicted_final_total: float = Field(ge=0)
    model_version: Literal["first-innings-linear-v1"]
    dataset_version: str
    support: ModelSupport


class ConfirmedForecastResponse(BaseModel):
    status: Literal["confirmed"]
    confirmed_final_total: int = Field(ge=0)
    completion_reason: Literal["all_out", "scheduled_balls_exhausted"]
    model_version: Literal["cricket-rules-v1"]
    dataset_version: str
    support: None


class UnavailableForecastResponse(BaseModel):
    status: Literal["unavailable"]
    reason: Literal["insufficient_evidence"]
    predicted_final_total: None
    model_version: Literal["first-innings-linear-v1"]
    dataset_version: str
    support: ModelSupport


ChasePredictionResponse = Annotated[
    EstimatedChaseResponse
    | ConfirmedChaseResponse
    | UnavailableChaseResponse,
    Field(discriminator="status"),
]

FirstInningsForecastResponse = Annotated[
    EstimatedForecastResponse
    | ConfirmedForecastResponse
    | UnavailableForecastResponse,
    Field(discriminator="status"),
]


class ApiError(BaseModel):
    code: Literal["invalid_input", "unsupported_condition", "model_unavailable"]
    message: str
    details: dict | None = None


class ApiErrorResponse(BaseModel):
    error: ApiError
