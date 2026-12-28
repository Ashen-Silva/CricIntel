# Define validated API request and response models.

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    legal_balls_used: int = Field(
        ge=0,
        le=120,
        strict=True,
        description=(
            "In-progress forecasts support checkpoints at 36, 60, and 90 "
            "legal balls. A completed innings may end earlier."
        ),
    )
    wickets_lost: int = Field(ge=0, le=10, strict=True)
    scheduled_overs: int = Field(ge=1, le=20, strict=True)
    super_over: bool = Field(strict=True)


class ChaseSimulationRequest(StrictRequest):
    runs_needed: int = Field(ge=1, le=500, strict=True)
    balls_left: int = Field(ge=1, le=120, strict=True)
    wickets_in_hand: int = Field(ge=1, le=10, strict=True)
    scheduled_overs: int = Field(ge=1, le=20, strict=True)
    target_revised: bool = Field(strict=True)
    super_over: bool = Field(strict=True)
    simulation_counts: list[Annotated[int, Field(ge=1, le=20000, strict=True)]] = (
        Field(
            default_factory=lambda: [100, 1000, 5000],
            min_length=2,
            max_length=4,
            description=(
                "Increasing cumulative checkpoints; defaults to 100, 1000, and 5000."
            ),
        )
    )
    seed: int = Field(default=42, ge=0, le=2147483647, strict=True)

    @field_validator("simulation_counts")
    @classmethod
    def counts_must_increase(cls, values: list[int]) -> list[int]:
        if any(current <= previous for previous, current in zip(values, values[1:])):
            raise ValueError("simulation_counts must be strictly increasing.")
        return values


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


class ReplayMatchSummary(BaseModel):
    match_id: str
    match_date: str
    season: str
    team_1: str
    team_2: str
    chasing_team: str
    defending_team: str
    target_runs: int = Field(gt=0)
    recorded_winner: str
    chasing_team_won: bool


class ReplayMatchListResponse(BaseModel):
    matches: list[ReplayMatchSummary]


class AnalysisOptionsResponse(BaseModel):
    players: list[str]
    teams: list[str]
    seasons: list[str]
    venues: list[str]


class PlayerAnalysisResponse(BaseModel):
    entity_type: Literal["player"]
    entity: str
    matches: int = Field(ge=0)
    batting_innings: int = Field(ge=0)
    runs: int = Field(ge=0)
    balls_faced: int = Field(ge=0)
    strike_rate: float | None = Field(default=None, ge=0)
    fours: int = Field(ge=0)
    sixes: int = Field(ge=0)
    dismissals: int = Field(ge=0)
    batting_average: float | None = Field(default=None, ge=0)
    bowling_innings: int = Field(ge=0)
    runs_conceded: int = Field(ge=0)
    legal_balls_bowled: int = Field(ge=0)
    wickets: int = Field(ge=0)
    economy: float | None = Field(default=None, ge=0)
    bowling_average: float | None = Field(default=None, ge=0)


class TeamAnalysisResponse(BaseModel):
    entity_type: Literal["team"]
    entity: str
    matches: int = Field(ge=0)
    wins: int = Field(ge=0)
    losses: int = Field(ge=0)
    unresolved_results: int = Field(ge=0)
    team_innings: int = Field(ge=0)
    runs_scored: int = Field(ge=0)
    batting_balls: int = Field(ge=0)
    run_rate: float | None = Field(default=None, ge=0)
    runs_conceded: int = Field(ge=0)
    bowling_balls: int = Field(ge=0)
    economy: float | None = Field(default=None, ge=0)
    wickets_lost: int = Field(ge=0)
    wickets_taken: int = Field(ge=0)


AnalysisResponse = Annotated[
    PlayerAnalysisResponse | TeamAnalysisResponse,
    Field(discriminator="entity_type"),
]


class ReplayDeliveryResponse(BaseModel):
    delivery_index: int = Field(ge=1)
    over_index: int = Field(ge=0)
    delivery_in_over: int = Field(ge=1)
    team_runs_added: int = Field(ge=0)
    extra_types: list[str]
    dismissal_types: list[str]
    total_runs: int = Field(ge=0)
    wickets_lost: int = Field(ge=0, le=10)
    legal_balls_used: int = Field(ge=0, le=120)
    runs_needed: int = Field(ge=0)
    balls_left: int = Field(ge=0, le=120)
    wickets_in_hand: int = Field(ge=0, le=10)
    chase_status: Literal[
        "In progress", "Target reached", "All out", "Balls exhausted"
    ]
    win_probability: float | None = Field(default=None, ge=0, le=1)
    status: Literal["estimated", "confirmed", "unavailable"]
    model_version: str


class HistoricalMatchReplayResponse(BaseModel):
    match: ReplayMatchSummary
    dataset_version: str
    training_date_range: tuple[str, str]
    replay_estimates_retrospective: bool
    deliveries: list[ReplayDeliveryResponse]


class ChaseSimulationState(BaseModel):
    runs_needed: int
    balls_left: int
    wickets_in_hand: int


class ChaseSimulationCheckpoint(BaseModel):
    simulations: int
    chasing_team_wins: int
    defending_team_wins: int
    chasing_team_win_probability: float = Field(ge=0, le=1)
    change_from_previous: float | None = Field(default=None, ge=0, le=1)
    outcome_distribution: dict[str, int]


class ChaseSimulationResponse(BaseModel):
    state: ChaseSimulationState
    seed: int
    dataset_version: str
    method: Literal["historical_transition_resampling"]
    reference_training_matches: int = Field(ge=1)
    initial_transition_support: int = Field(ge=1)
    checkpoints: list[ChaseSimulationCheckpoint]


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
    code: Literal[
        "invalid_input",
        "unsupported_condition",
        "model_unavailable",
        "dataset_unavailable",
        "simulation_unavailable",
        "match_not_found",
        "analysis_unavailable",
        "analysis_not_found",
    ]
    message: str
    details: dict | None = None


class ApiErrorResponse(BaseModel):
    error: ApiError
