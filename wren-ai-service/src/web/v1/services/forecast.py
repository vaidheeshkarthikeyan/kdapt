"""
ForecastService — orchestrates darts-prediction calls for the AI service.

Mirrors ChartService's background-task / TTL-cache / polling contract so the
UI can use the same status-polling pattern it already uses for new_chart.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional

from cachetools import TTLCache
from langfuse.decorators import observe
from pydantic import BaseModel

from src.core.pipeline import BasicPipeline
from src.utils import trace_metadata
from src.web.v1.services import BaseRequest

logger = logging.getLogger("wren-ai-service")


# POST /v1/forecasts
class ForecastRequest(BaseRequest):
    query: str = ""
    sql: str
    date_column: str
    target_column: str
    periods: int = 12
    frequency: str = "MS"
    models: List[str] = ["exponential_smoothing", "arima", "prophet"]
    train_split: float = 0.85
    num_samples: int = 200
    title: str = "Forecast"


class ForecastResponse(BaseModel):
    query_id: str


# PATCH /v1/forecasts/{query_id}
class StopForecastRequest(BaseRequest):
    status: Literal["stopped"]


class StopForecastResponse(BaseModel):
    query_id: str


# GET /v1/forecasts/{query_id}
class ForecastError(BaseModel):
    code: Literal["NO_DATA", "UPSTREAM_FAILED", "OTHERS"]
    message: str


class ForecastResultRequest(BaseModel):
    query_id: str


class ForecastResult(BaseModel):
    plotly_html: str
    results: Dict[str, Any]
    execution_time_ms: Optional[float] = None


class ForecastResultResponse(BaseModel):
    status: Literal["fetching", "generating", "finished", "failed", "stopped"]
    response: Optional[ForecastResult] = None
    error: Optional[ForecastError] = None
    trace_id: Optional[str] = None


class ForecastService:
    def __init__(
        self,
        pipelines: Dict[str, BasicPipeline],
        maxsize: int = 1_000_000,
        ttl: int = 120,
    ):
        self._pipelines = pipelines
        self._forecast_results: Dict[str, ForecastResultResponse] = TTLCache(
            maxsize=maxsize, ttl=ttl
        )

    def _is_stopped(self, query_id: str) -> bool:
        result = self._forecast_results.get(query_id)
        return result is not None and result.status == "stopped"

    @observe(name="Generate Forecast")
    @trace_metadata
    async def forecast(self, forecast_request: ForecastRequest, **kwargs):
        trace_id = kwargs.get("trace_id")
        results = {
            "forecast_result": {},
            "metadata": {
                "error_type": "",
                "error_message": "",
                "request_from": forecast_request.request_from,
            },
        }

        query_id = forecast_request.query_id

        try:
            self._forecast_results[query_id] = ForecastResultResponse(
                status="fetching",
                trace_id=trace_id,
            )

            execute_sql_result = (
                await self._pipelines["sql_executor"].run(
                    sql=forecast_request.sql,
                    project_id=forecast_request.project_id,
                    limit=10_000,
                )
            )["execute_sql"]

            sql_data = execute_sql_result["results"]
            sql_error = execute_sql_result.get("error_message")

            if sql_error:
                self._forecast_results[query_id] = ForecastResultResponse(
                    status="failed",
                    error=ForecastError(code="OTHERS", message=sql_error),
                    trace_id=trace_id,
                )
                results["metadata"]["error_type"] = "OTHERS"
                results["metadata"]["error_message"] = sql_error
                return results

            if self._is_stopped(query_id):
                return results

            self._forecast_results[query_id] = ForecastResultResponse(
                status="generating",
                trace_id=trace_id,
            )

            forecast_generation_result = await self._pipelines[
                "forecast_generation"
            ].run(
                data=sql_data,
                date_column=forecast_request.date_column,
                target_column=forecast_request.target_column,
                periods=forecast_request.periods,
                frequency=forecast_request.frequency,
                models=forecast_request.models,
                train_split=forecast_request.train_split,
                num_samples=forecast_request.num_samples,
                title=forecast_request.title or forecast_request.query or "Forecast",
            )

            darts_payload = forecast_generation_result["post_process"]["results"]

            if darts_payload.get("status") != "finished" or not darts_payload.get(
                "plotly_html"
            ):
                err_msg = darts_payload.get("error") or "Forecast generation failed."
                err_code = (
                    "NO_DATA"
                    if "No valid time-series points" in err_msg
                    else "UPSTREAM_FAILED"
                )
                self._forecast_results[query_id] = ForecastResultResponse(
                    status="failed",
                    error=ForecastError(code=err_code, message=err_msg),
                    trace_id=trace_id,
                )
                results["metadata"]["error_type"] = err_code
                results["metadata"]["error_message"] = err_msg
                return results

            self._forecast_results[query_id] = ForecastResultResponse(
                status="finished",
                response=ForecastResult(
                    plotly_html=darts_payload["plotly_html"],
                    results=darts_payload.get("results") or {},
                    execution_time_ms=darts_payload.get("execution_time_ms"),
                ),
                trace_id=trace_id,
            )
            results["forecast_result"] = {
                "execution_time_ms": darts_payload.get("execution_time_ms"),
                "models": forecast_request.models,
            }
            return results
        except Exception as exc:
            logger.exception(f"forecast pipeline - OTHERS: {exc}")
            self._forecast_results[forecast_request.query_id] = ForecastResultResponse(
                status="failed",
                error=ForecastError(code="OTHERS", message=str(exc)),
                trace_id=trace_id,
            )
            results["metadata"]["error_type"] = "OTHERS"
            results["metadata"]["error_message"] = str(exc)
            return results

    def stop_forecast(self, stop_forecast_request: StopForecastRequest):
        self._forecast_results[stop_forecast_request.query_id] = ForecastResultResponse(
            status="stopped",
        )

    def get_forecast_result(
        self,
        forecast_result_request: ForecastResultRequest,
    ) -> ForecastResultResponse:
        result = self._forecast_results.get(forecast_result_request.query_id)
        if result is None:
            logger.exception(
                f"forecast pipeline - OTHERS: {forecast_result_request.query_id} is not found"
            )
            return ForecastResultResponse(
                status="failed",
                error=ForecastError(
                    code="OTHERS",
                    message=f"{forecast_result_request.query_id} is not found",
                ),
            )
        return result
