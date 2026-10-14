import uuid
from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks, Depends

from src.globals import (
    ServiceContainer,
    ServiceMetadata,
    get_service_container,
    get_service_metadata,
)
from src.web.v1.services.full_report import (
    FullReportRequest,
    FullReportResponse,
    FullReportResultRequest,
    FullReportResultResponse,
    StopFullReportRequest,
    StopFullReportResponse,
)

router = APIRouter()


@router.post("/full-reports")
async def create_full_report(
    request: FullReportRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
    service_metadata: ServiceMetadata = Depends(get_service_metadata),
) -> FullReportResponse:
    query_id = str(uuid.uuid4())
    request.query_id = query_id
    service_container.full_report_service._results[query_id] = FullReportResultResponse(
        status="fetching",
    )

    background_tasks.add_task(
        service_container.full_report_service.full_report,
        request,
        service_metadata=asdict(service_metadata),
    )
    return FullReportResponse(query_id=query_id)


@router.patch("/full-reports/{query_id}")
async def stop_full_report(
    query_id: str,
    stop_request: StopFullReportRequest,
    background_tasks: BackgroundTasks,
    service_container: ServiceContainer = Depends(get_service_container),
) -> StopFullReportResponse:
    stop_request.query_id = query_id
    background_tasks.add_task(
        service_container.full_report_service.stop_full_report,
        stop_request,
    )
    return StopFullReportResponse(query_id=query_id)


@router.get("/full-reports/{query_id}")
async def get_full_report_result(
    query_id: str,
    service_container: ServiceContainer = Depends(get_service_container),
) -> FullReportResultResponse:
    return service_container.full_report_service.get_full_report_result(
        FullReportResultRequest(query_id=query_id)
    )
