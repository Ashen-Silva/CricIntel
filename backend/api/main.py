# Expose chase prediction and first-innings forecast HTTP endpoints.

from contextlib import asynccontextmanager
import logging
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.api.model_service import (
    DATASET_VERSION,
    FORECAST_CHECKPOINTS,
    ModelArtifactError,
    PredictionService,
)
from backend.api.schemas import (
    ApiErrorResponse,
    ChasePredictionRequest,
    ChasePredictionResponse,
    ConfirmedChaseResponse,
    ConfirmedForecastResponse,
    EstimatedChaseResponse,
    EstimatedForecastResponse,
    FirstInningsForecastRequest,
    FirstInningsForecastResponse,
    UnavailableChaseResponse,
    UnavailableForecastResponse,
)


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODELS_DIR = PROJECT_ROOT / "models"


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
        yield

    app = FastAPI(
        title="CricIntel Prediction API",
        version="1.0.0",
        description="Historical IPL chase-win and first-innings score predictions.",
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
