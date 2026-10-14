import logging
from typing import Any, Dict, List, Literal, Optional

from cachetools import TTLCache
from langfuse.decorators import observe
from pydantic import BaseModel

from src.core.pipeline import BasicPipeline
from src.utils import trace_metadata
from src.web.v1.services import BaseRequest

logger = logging.getLogger("wren-ai-service")


# POST /v1/full-reports
class FullReportRequest(BaseRequest):
    query: str
    sql: str
    rows: List[List[Any]]
    columns: List[Dict[str, Any]]  # [{name, type}, ...]
    custom_instruction: Optional[str] = None


class FullReportResponse(BaseModel):
    query_id: str


# GET /v1/full-reports/{query_id}
class FullReportError(BaseModel):
    code: Literal["NO_DATA", "OTHERS"]
    message: str


class FullReportResultRequest(BaseModel):
    query_id: str


class FullReportPayload(BaseModel):
    row_count: int
    aggregates_summary: Dict[str, Any]
    structured_answer: Dict[str, Any]
    suggested_groupings: Dict[str, Any]


class FullReportResultResponse(BaseModel):
    status: Literal["fetching", "generating", "finished", "failed", "stopped"]
    response: Optional[FullReportPayload] = None
    error: Optional[FullReportError] = None
    trace_id: Optional[str] = None


# PATCH /v1/full-reports/{query_id}
class StopFullReportRequest(BaseRequest):
    status: Literal["stopped"]


class StopFullReportResponse(BaseModel):
    query_id: str


class FullReportService:
    def __init__(
        self,
        pipelines: Dict[str, BasicPipeline],
        maxsize: int = 1_000_000,
        ttl: int = 120,
    ):
        self._pipelines = pipelines
        self._results: Dict[str, FullReportResultResponse] = TTLCache(
            maxsize=maxsize, ttl=ttl
        )

    @observe(name="Generate Full Report")
    @trace_metadata
    async def full_report(
        self,
        request: FullReportRequest,
        **kwargs,
    ):
        trace_id = kwargs.get("trace_id")
        results = {
            "full_report_result": {},
            "metadata": {
                "error_type": "",
                "error_message": "",
                "request_from": request.request_from,
            },
        }

        query_id = request.query_id

        try:
            if not request.rows:
                self._results[query_id] = FullReportResultResponse(
                    status="failed",
                    error=FullReportError(
                        code="NO_DATA",
                        message="No rows were provided for the full report.",
                    ),
                    trace_id=trace_id,
                )
                results["metadata"]["error_type"] = "NO_DATA"
                results["metadata"]["error_message"] = "no rows"
                return results

            self._results[query_id] = FullReportResultResponse(
                status="generating",
                trace_id=trace_id,
            )

            generation_result = await self._pipelines["full_report_generation"].run(
                query=request.query,
                sql=request.sql,
                rows=request.rows,
                columns=request.columns,
                language=request.configurations.language,
                custom_instruction=request.custom_instruction,
            )
            payload = generation_result["post_process"]["results"]

            self._results[query_id] = FullReportResultResponse(
                status="finished",
                response=FullReportPayload(**payload),
                trace_id=trace_id,
            )
            results["full_report_result"] = payload
            return results
        except Exception as e:
            logger.exception(f"full_report pipeline - OTHERS: {e}")
            self._results[query_id] = FullReportResultResponse(
                status="failed",
                error=FullReportError(code="OTHERS", message=str(e)),
                trace_id=trace_id,
            )
            results["metadata"]["error_type"] = "OTHERS"
            results["metadata"]["error_message"] = str(e)
            return results

    def stop_full_report(self, stop_request: StopFullReportRequest):
        self._results[stop_request.query_id] = FullReportResultResponse(
            status="stopped",
        )

    def get_full_report_result(
        self, request: FullReportResultRequest
    ) -> FullReportResultResponse:
        if (result := self._results.get(request.query_id)) is None:
            logger.exception(
                f"full_report pipeline - OTHERS: {request.query_id} is not found"
            )
            return FullReportResultResponse(
                status="failed",
                error=FullReportError(
                    code="OTHERS",
                    message=f"{request.query_id} is not found",
                ),
            )
        return result
