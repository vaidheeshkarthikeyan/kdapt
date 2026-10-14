import uuid
from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks, Depends

from src.globals import (
    ServiceContainer,
    ServiceMetadata,
    get_service_container,
    get_service_metadata,
)
from src.web.v1.services.pivot_suggestion import (
    PivotSuggestionRequest,
    PivotSuggestionResponse,
    PivotSuggestionResultRequest,
    PivotSuggestionResultResponse,
    StopPivotSuggestionRequest,
    StopPivotSuggestionResponse,
)

router = APIRouter()


@router.post("/pivot-suggestions")
async def create_pivot_suggestion(
    request: PivotSuggestionRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
    service_metadata: ServiceMetadata = Depends(get_service_metadata),
) -> PivotSuggestionResponse:
    query_id = str(uuid.uuid4())
    request.query_id = query_id
    service_container.pivot_suggestion_service._results[query_id] = (
        PivotSuggestionResultResponse(status="fetching")
    )

    background_tasks.add_task(
        service_container.pivot_suggestion_service.suggest,
        request,
        service_metadata=asdict(service_metadata),
    )
    return PivotSuggestionResponse(query_id=query_id)


@router.patch("/pivot-suggestions/{query_id}")
async def stop_pivot_suggestion(
    query_id: str,
    stop_request: StopPivotSuggestionRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
) -> StopPivotSuggestionResponse:
    stop_request.query_id = query_id
    background_tasks.add_task(
        service_container.pivot_suggestion_service.stop,
        stop_request,
    )
    return StopPivotSuggestionResponse(query_id=query_id)


@router.get("/pivot-suggestions/{query_id}")
async def get_pivot_suggestion_result(
    query_id: str,
    service_container: ServiceContainer = Depends(get_service_container),
) -> PivotSuggestionResultResponse:
    return service_container.pivot_suggestion_service.get_result(
        PivotSuggestionResultRequest(query_id=query_id)
    )
