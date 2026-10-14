import uuid
from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks, Depends

from src.globals import (
    ServiceContainer,
    ServiceMetadata,
    get_service_container,
    get_service_metadata,
)
from src.web.v1.services.drill_down_adjustment import (
    DrillDownAdjustmentRequest,
    DrillDownAdjustmentResponse,
    DrillDownAdjustmentResultRequest,
    DrillDownAdjustmentResultResponse,
    StopDrillDownAdjustmentRequest,
    StopDrillDownAdjustmentResponse,
)

router = APIRouter()


@router.post("/drill-down-adjustments")
async def create_drill_down_adjustment(
    request: DrillDownAdjustmentRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
    service_metadata: ServiceMetadata = Depends(get_service_metadata),
) -> DrillDownAdjustmentResponse:
    query_id = str(uuid.uuid4())
    request.query_id = query_id
    service_container.drill_down_adjustment_service._results[query_id] = (
        DrillDownAdjustmentResultResponse(status="fetching")
    )

    background_tasks.add_task(
        service_container.drill_down_adjustment_service.adjust,
        request,
        service_metadata=asdict(service_metadata),
    )
    return DrillDownAdjustmentResponse(query_id=query_id)


@router.patch("/drill-down-adjustments/{query_id}")
async def stop_drill_down_adjustment(
    query_id: str,
    stop_request: StopDrillDownAdjustmentRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
) -> StopDrillDownAdjustmentResponse:
    stop_request.query_id = query_id
    background_tasks.add_task(
        service_container.drill_down_adjustment_service.stop,
        stop_request,
    )
    return StopDrillDownAdjustmentResponse(query_id=query_id)


@router.get("/drill-down-adjustments/{query_id}")
async def get_drill_down_adjustment_result(
    query_id: str,
    service_container: ServiceContainer = Depends(get_service_container),
) -> DrillDownAdjustmentResultResponse:
    return service_container.drill_down_adjustment_service.get_result(
        DrillDownAdjustmentResultRequest(query_id=query_id)
    )
