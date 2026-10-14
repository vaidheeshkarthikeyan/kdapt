import uuid
from dataclasses import asdict
from typing import Any, Dict, List, Optional

import aiohttp
from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel

from src.globals import (
    ServiceContainer,
    ServiceMetadata,
    get_service_container,
    get_service_metadata,
)
from src.web.v1.services.forecast import (
    ForecastRequest,
    ForecastResponse,
    ForecastResultRequest,
    ForecastResultResponse,
    StopForecastRequest,
    StopForecastResponse,
)


class DetectDataPoint(BaseModel):
    date: str
    value: float


class DetectRequestBody(BaseModel):
    data: List[DetectDataPoint]


class DetectResult(BaseModel):
    frequency: str
    frequency_label: str
    suggested_periods: int
    n_points: int
    recommended_models: List[str]
    warning: Optional[str] = None

router = APIRouter()


@router.post("/forecasts")
async def forecast(
    forecast_request: ForecastRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
    service_metadata: ServiceMetadata = Depends(get_service_metadata),
) -> ForecastResponse:
    query_id = str(uuid.uuid4())
    forecast_request.query_id = query_id
    service_container.forecast_service._forecast_results[query_id] = (
        ForecastResultResponse(status="fetching")
    )

    background_tasks.add_task(
        service_container.forecast_service.forecast,
        forecast_request,
        service_metadata=asdict(service_metadata),
    )
    return ForecastResponse(query_id=query_id)


@router.patch("/forecasts/{query_id}")
async def stop_forecast(
    query_id: str,
    stop_forecast_request: StopForecastRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
) -> StopForecastResponse:
    stop_forecast_request.query_id = query_id
    background_tasks.add_task(
        service_container.forecast_service.stop_forecast,
        stop_forecast_request,
    )
    return StopForecastResponse(query_id=query_id)


@router.get("/forecasts/{query_id}")
async def get_forecast_result(
    query_id: str,
    service_container: ServiceContainer = Depends(get_service_container),
) -> ForecastResultResponse:
    return service_container.forecast_service.get_forecast_result(
        ForecastResultRequest(query_id=query_id)
    )


@router.post("/forecasts/detect")
async def detect_forecast_settings(
    body: DetectRequestBody,
    service_container: ServiceContainer = Depends(get_service_container),
) -> DetectResult:
    """
    Proxy to the darts-prediction /detect endpoint.
    Analyses the time-series data and returns recommended frequency + models.
    """
    darts_endpoint = service_container.forecast_service._pipelines[
        "forecast_generation"
    ]._darts_endpoint

    url = f"{darts_endpoint.rstrip('/')}/detect"
    payload = {"data": [p.dict() for p in body.data]}

    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            async with session.post(url, json=payload) as resp:
                result = await resp.json()
        return DetectResult(**result)
    except Exception as exc:
        # Fallback: return safe defaults
        return DetectResult(
            frequency="MS",
            frequency_label="Monthly",
            suggested_periods=12,
            n_points=len(body.data),
            recommended_models=["exponential_smoothing", "arima", "prophet"],
            warning=f"Auto-detect unavailable: {exc}",
        )
