# Expose prediction endpoints and historical chase replay.

from contextlib import asynccontextmanager
import logging
from pathlib import Path
from typing import AsyncIterator, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.api.analytics_service import (
    AnalyticsDatasetError,
    PlayerAnalyticsService,
)
from backend.api.model_service import (
    DATASET_VERSION,
    FORECAST_CHECKPOINTS,
    ModelArtifactError,
    PredictionService,
)
from backend.api.replay_service import (
    ReplayDatasetError,
    ReplayDelivery,
    ReplayMatch,
    ReplayService,
)
from backend.api.schemas import (
    ApiErrorResponse,
    AnalysisOptionsResponse,
    AnalysisResponse,
    ChaseSimulationRequest,
    ChaseSimulationResponse,
    ChasePredictionRequest,
    ChasePredictionResponse,
    ConfirmedChaseResponse,
    ConfirmedForecastResponse,
    EstimatedChaseResponse,
    EstimatedForecastResponse,
    FirstInningsForecastRequest,
    FirstInningsForecastResponse,
    HistoricalMatchReplayResponse,
    PlayerAnalysisResponse,
    ReplayDeliveryResponse,
    ReplayMatchListResponse,
    ReplayMatchSummary,
    TeamAnalysisResponse,
    UnavailableChaseResponse,
    UnavailableForecastResponse,
)
from backend.api.simulator_service import (
    ChaseSimulator,
    ChaseSimulatorError,
    SimulationState,
)


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODELS_DIR = PROJECT_ROOT / "models"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_ANALYTICS_ARCHIVE = PROJECT_ROOT / "data" / "raw" / "ipl_male_json.zip"


class ApiFailure(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def create_app(
    models_dir: Path = DEFAULT_MODELS_DIR,
    prediction_service: PredictionService | None = None,
    data_dir: Path = DEFAULT_DATA_DIR,
    replay_service: ReplayService | None = None,
    analytics_archive_path: Path = DEFAULT_ANALYTICS_ARCHIVE,
    analytics_service: PlayerAnalyticsService | None = None,
    chase_simulator: ChaseSimulator | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if prediction_service is not None:
            app.state.prediction_service = prediction_service
        else:
            try:
                app.state.prediction_service = PredictionService.load(models_dir)
            except ModelArtifactError as error:
                LOGGER.error("Prediction models unavailable: %s", error)
                app.state.prediction_service = None
        if replay_service is not None:
            app.state.replay_service = replay_service
        else:
            try:
                app.state.replay_service = ReplayService.load(data_dir)
            except ReplayDatasetError as error:
                LOGGER.error("Historical replay unavailable: %s", error)
                app.state.replay_service = None
        if chase_simulator is not None:
            app.state.chase_simulator = chase_simulator
        elif app.state.replay_service is not None:
            try:
                app.state.chase_simulator = ChaseSimulator.load(
                    data_dir, app.state.replay_service
                )
            except ChaseSimulatorError as error:
                LOGGER.error("Chase simulation unavailable: %s", error)
                app.state.chase_simulator = None
        else:
            app.state.chase_simulator = None
        app.state.analytics_service = analytics_service
        app.state.analytics_archive_path = analytics_archive_path
        yield

    app = FastAPI(
        title="CricIntel Prediction API",
        version="1.0.0",
        description=(
            "Historical IPL chase-win and first-innings score predictions, "
            "delivery-by-delivery match replay and simulation, and player and team analysis."
        ),
        lifespan=lifespan,
    )

    @app.exception_handler(ApiFailure)
    async def api_failure_handler(
        request: Request, error: ApiFailure
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={
                "error": {
                    "code": error.code,
                    "message": error.message,
                    **(
                        {"details": error.details}
                        if error.details is not None
                        else {}
                    ),
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        first_error = error.errors()[0]
        location = first_error.get("loc", ())
        field = ".".join(str(part) for part in location if part != "body")
        details = {"field": field} if field else None
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "invalid_input",
                    "message": first_error["msg"],
                    **({"details": details} if details is not None else {}),
                }
            },
        )

    @app.get(
        "/api/v1/replay/matches",
        response_model=ReplayMatchListResponse,
        responses={503: {"model": ApiErrorResponse}},
        operation_id="listReplayMatches",
    )
    def list_replay_matches(request: Request) -> ReplayMatchListResponse:
        replay_data = _get_replay_service(request)
        return ReplayMatchListResponse(
            matches=[
                _replay_match_summary(match)
                for match in replay_data.matches
            ]
        )

    @app.get(
            "/api/v1/analysis/options",
            response_model=AnalysisOptionsResponse,
            responses={503: {"model": ApiErrorResponse}},
            operation_id="getAnalysisOptions",
    )
    def get_analysis_options(request: Request) -> AnalysisOptionsResponse:
            analytics = _get_analytics_service(request)
            return AnalysisOptionsResponse(
                players=list(analytics.players),
                teams=list(analytics.teams),
                seasons=list(analytics.seasons),
                venues=list(analytics.venues),
            )

    @app.get(
            "/api/v1/analysis",
            response_model=AnalysisResponse,
            responses={
                404: {"model": ApiErrorResponse},
                422: {"model": ApiErrorResponse},
                503: {"model": ApiErrorResponse},
            },
            operation_id="getPlayerOrTeamAnalysis",
    )
    def get_analysis(
            request: Request,
            entity_type: Literal["player", "team"],
            entity: str = Query(min_length=1),
            season: str | None = None,
            venue: str | None = None,
            opponent: str | None = None,
            phase: Literal["powerplay", "middle", "death"] | None = None,
    ) -> AnalysisResponse:
            analytics = _get_analytics_service(request)
            if entity_type == "player":
                result = analytics.analyze_player(
                    entity, season=season, venue=venue, opponent=opponent, phase=phase
                )
            else:
                result = analytics.analyze_team(
                    entity, season=season, venue=venue, opponent=opponent, phase=phase
                )
            if result is None:
                raise ApiFailure(
                    404,
                    "analysis_not_found",
                    "No matching records were found for the selected entity and filters.",
                )
            if entity_type == "player":
                return PlayerAnalysisResponse.model_validate(result)
            return TeamAnalysisResponse.model_validate(result)

    @app.get(
        "/api/v1/replay/matches/{match_id}",
        response_model=HistoricalMatchReplayResponse,
        responses={
            404: {"model": ApiErrorResponse},
            503: {"model": ApiErrorResponse},
        },
        operation_id="getHistoricalMatchReplay",
    )
    def get_historical_match_replay(
        match_id: str, request: Request
    ) -> HistoricalMatchReplayResponse:
        replay_data = _get_replay_service(request)
        record = replay_data.get(match_id)
        if record is None:
            raise ApiFailure(
                404,
                "match_not_found",
                f"No eligible historical chase was found for match {match_id}.",
            )

        models = _get_prediction_service(request)
        training_date_range = models.chase.training_date_range
        if training_date_range is None:
            raise ApiFailure(
                503,
                "model_unavailable",
                "The chase model training date range is unavailable.",
            )
        return HistoricalMatchReplayResponse(
            match=_replay_match_summary(record.match),
            dataset_version=DATASET_VERSION,
            training_date_range=training_date_range,
            replay_estimates_retrospective=(
                record.match.match_date <= training_date_range[1]
            ),
            deliveries=[
                _replay_delivery_response(delivery, models)
                for delivery in record.deliveries
            ],
        )

    @app.post(
        "/api/v1/chase/simulate",
        summary="Simulate a chase using historical delivery transitions",
        description=(
            "Runs reproducible Monte Carlo paths by resampling transitions from "
            "eligible training-period chases and reports cumulative outcomes."
        ),
        response_model=ChaseSimulationResponse,
        responses={
            422: {"model": ApiErrorResponse},
            503: {"model": ApiErrorResponse},
        },
        operation_id="simulateChase",
    )
    def simulate_chase(
        payload: ChaseSimulationRequest, request: Request
    ) -> ChaseSimulationResponse:
        _validate_supported_conditions(
            scheduled_overs=payload.scheduled_overs,
            super_over=payload.super_over,
            revised=payload.target_revised,
            revised_field="target_revised",
            match_description="chases",
        )
        simulator = _get_chase_simulator(request)
        try:
            result = simulator.simulate(
                SimulationState(
                    runs_needed=payload.runs_needed,
                    balls_left=payload.balls_left,
                    wickets_in_hand=payload.wickets_in_hand,
                ),
                payload.simulation_counts,
                payload.seed,
            )
        except ChaseSimulatorError as error:
            raise ApiFailure(
                503,
                "simulation_unavailable",
                str(error),
            ) from error
        return ChaseSimulationResponse.model_validate(
            {**result, "dataset_version": DATASET_VERSION}
        )

    @app.post(
        "/api/v1/chase/predict",
        response_model=ChasePredictionResponse,
        responses={
            422: {"model": ApiErrorResponse},
            503: {"model": ApiErrorResponse},
        },
        operation_id="predictChaseWin",
    )
    def predict_chase(
        payload: ChasePredictionRequest, request: Request
    ) -> ChasePredictionResponse:
        _validate_supported_conditions(
            scheduled_overs=payload.scheduled_overs,
            super_over=payload.super_over,
            revised=payload.target_revised,
            revised_field="target_revised",
            match_description="chases",
        )

        if payload.runs_needed == 0:
            return ConfirmedChaseResponse(
                status="confirmed",
                chasing_team_win_probability=1.0,
                confirmed_result="chasing_team_won",
                model_version="cricket-rules-v1",
                dataset_version=DATASET_VERSION,
                support=None,
            )
        if payload.balls_left == 0 or payload.wickets_in_hand == 0:
            return ConfirmedChaseResponse(
                status="confirmed",
                chasing_team_win_probability=0.0,
                confirmed_result="defending_team_won",
                model_version="cricket-rules-v1",
                dataset_version=DATASET_VERSION,
                support=None,
            )

        models = _get_prediction_service(request)
        if not models.chase.has_training_evidence:
            return UnavailableChaseResponse(
                status="unavailable",
                reason="insufficient_evidence",
                chasing_team_win_probability=None,
                model_version="chase-logistic-v1",
                dataset_version=DATASET_VERSION,
                support=models.chase.support(),
            )

        return EstimatedChaseResponse(
            status="estimated",
            chasing_team_win_probability=models.predict_chase(
                payload.runs_needed,
                payload.balls_left,
                payload.wickets_in_hand,
            ),
            model_version="chase-logistic-v1",
            dataset_version=DATASET_VERSION,
            support=models.chase.support(),
        )

    @app.post(
        "/api/v1/first-innings/forecast",
        response_model=FirstInningsForecastResponse,
        responses={
            422: {"model": ApiErrorResponse},
            503: {"model": ApiErrorResponse},
        },
        operation_id="forecastFirstInningsTotal",
    )
    def forecast_first_innings(
        payload: FirstInningsForecastRequest, request: Request
    ) -> FirstInningsForecastResponse:
        _validate_supported_conditions(
            scheduled_overs=payload.scheduled_overs,
            super_over=payload.super_over,
            revised=False,
            revised_field="scheduled_overs",
            match_description="first innings",
        )

        if payload.wickets_lost == 10:
            completion_reason = "all_out"
        elif payload.legal_balls_used == 120:
            completion_reason = "scheduled_balls_exhausted"
        else:
            completion_reason = None

        if completion_reason is not None:
            return ConfirmedForecastResponse(
                status="confirmed",
                confirmed_final_total=payload.current_runs,
                completion_reason=completion_reason,
                model_version="cricket-rules-v1",
                dataset_version=DATASET_VERSION,
                support=None,
            )

        if payload.legal_balls_used not in FORECAST_CHECKPOINTS:
            raise ApiFailure(
                422,
                "unsupported_condition",
                "In-progress forecasts are available only at supported legal-ball checkpoints.",
                {
                    "field": "legal_balls_used",
                    "supported_values": list(FORECAST_CHECKPOINTS),
                },
            )

        models = _get_prediction_service(request)
        if not models.first_innings.has_training_evidence:
            return UnavailableForecastResponse(
                status="unavailable",
                reason="insufficient_evidence",
                predicted_final_total=None,
                model_version="first-innings-linear-v1",
                dataset_version=DATASET_VERSION,
                support=models.first_innings.support(),
            )

        return EstimatedForecastResponse(
            status="estimated",
            predicted_final_total=models.forecast_first_innings(
                payload.current_runs,
                payload.legal_balls_used,
                payload.wickets_lost,
            ),
            model_version="first-innings-linear-v1",
            dataset_version=DATASET_VERSION,
            support=models.first_innings.support(),
        )

    return app


def _get_prediction_service(request: Request) -> PredictionService:
    models = getattr(request.app.state, "prediction_service", None)
    if models is None:
        raise ApiFailure(
            503,
            "model_unavailable",
            "Required prediction model artifacts are unavailable.",
        )
    return models


def _get_replay_service(request: Request) -> ReplayService:
    replay_data = getattr(request.app.state, "replay_service", None)
    if replay_data is None:
        raise ApiFailure(
            503,
            "dataset_unavailable",
            "The historical replay dataset is not available.",
        )
    return replay_data


def _get_chase_simulator(request: Request) -> ChaseSimulator:
    simulator = getattr(request.app.state, "chase_simulator", None)
    if simulator is None:
        raise ApiFailure(
            503,
            "simulation_unavailable",
            "Historical delivery data for the chase simulator is unavailable.",
        )
    return simulator


def _get_analytics_service(request: Request) -> PlayerAnalyticsService:
    analytics = getattr(request.app.state, "analytics_service", None)
    if analytics is None:
        try:
            analytics = PlayerAnalyticsService.load(
                request.app.state.analytics_archive_path
            )
        except AnalyticsDatasetError as error:
            LOGGER.error("Player and team analytics unavailable: %s", error)
            raise ApiFailure(
                503,
                "analysis_unavailable",
                "The Cricsheet source archive is not available for player and team analysis.",
            ) from error
        request.app.state.analytics_service = analytics
    return analytics


def _replay_match_summary(match: ReplayMatch) -> ReplayMatchSummary:
    return ReplayMatchSummary(
        match_id=match.match_id,
        match_date=match.match_date,
        season=match.season,
        team_1=match.team_1,
        team_2=match.team_2,
        chasing_team=match.chasing_team,
        defending_team=match.defending_team,
        target_runs=match.target_runs,
        recorded_winner=match.recorded_winner,
        chasing_team_won=match.chasing_team_won,
    )


def _replay_delivery_response(
    delivery: ReplayDelivery, models: PredictionService
) -> ReplayDeliveryResponse:
    if delivery.chase_status == "Target reached":
        status = "confirmed"
        probability = 1.0
        model_version = "cricket-rules-v1"
    elif delivery.chase_status in {"All out", "Balls exhausted"}:
        status = "confirmed"
        probability = 0.0
        model_version = "cricket-rules-v1"
    elif not models.chase.has_training_evidence:
        status = "unavailable"
        probability = None
        model_version = models.chase.model_version
    else:
        status = "estimated"
        probability = models.predict_chase(
            delivery.runs_needed,
            delivery.balls_left,
            delivery.wickets_in_hand,
        )
        model_version = models.chase.model_version
    return ReplayDeliveryResponse(
        delivery_index=delivery.delivery_index,
        over_index=delivery.over_index,
        delivery_in_over=delivery.delivery_in_over,
        team_runs_added=delivery.team_runs_added,
        extra_types=list(delivery.extra_types),
        dismissal_types=list(delivery.dismissal_types),
        total_runs=delivery.total_runs,
        wickets_lost=delivery.wickets_lost,
        legal_balls_used=delivery.legal_balls_used,
        runs_needed=delivery.runs_needed,
        balls_left=delivery.balls_left,
        wickets_in_hand=delivery.wickets_in_hand,
        chase_status=delivery.chase_status,
        win_probability=probability,
        status=status,
        model_version=model_version,
    )


def _validate_supported_conditions(
    scheduled_overs: int,
    super_over: bool,
    revised: bool,
    revised_field: str,
    match_description: str,
) -> None:
    if scheduled_overs != 20:
        raise ApiFailure(
            422,
            "unsupported_condition",
            "Prediction models support only scheduled 20-over regulation play.",
            {"field": "scheduled_overs", "supported_value": 20},
        )
    if revised:
        raise ApiFailure(
            422,
            "unsupported_condition",
            f"Revised-target {match_description} are not supported.",
            {"field": revised_field},
        )
    if super_over:
        raise ApiFailure(
            422,
            "unsupported_condition",
            "Super Overs are not supported.",
            {"field": "super_over"},
        )


app = create_app()
