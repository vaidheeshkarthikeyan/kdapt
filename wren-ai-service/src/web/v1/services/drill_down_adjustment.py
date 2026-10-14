import logging
from typing import Any, Dict, List, Literal, Optional

from cachetools import TTLCache
from langfuse.decorators import observe
from pydantic import BaseModel

from src.core.pipeline import BasicPipeline
from src.utils import trace_metadata
from src.web.v1.services import BaseRequest

logger = logging.getLogger("wren-ai-service")


# POST /v1/drill-down-adjustments
class DrillDownAdjustmentRequest(BaseRequest):
    query: str
    sql: str
    # Current pivot the user is iterating on. Shape mirrors PivotSuggestionResult.
    prior_pivot_config: Dict[str, Any]
    # Free-form refinement instruction from the user.
    hint: str
    # Optional pre-fetched preview data; when omitted the service runs the
    # SQL itself via the shared sql_executor pipeline (same as
    # PivotSuggestionService).
    data: Optional[Dict[str, Any]] = None


class DrillDownAdjustmentResponse(BaseModel):
    query_id: str


# PATCH /v1/drill-down-adjustments/{query_id}
class StopDrillDownAdjustmentRequest(BaseRequest):
    status: Literal["stopped"]


class StopDrillDownAdjustmentResponse(BaseModel):
    query_id: str


# GET /v1/drill-down-adjustments/{query_id}
class DrillDownAdjustmentError(BaseModel):
    code: Literal["NO_PIVOT", "OTHERS"]
    message: str


class DrillDownAdjustmentResultRequest(BaseModel):
    query_id: str


class DrillDownAdjustmentValuePayload(BaseModel):
    field: str
    aggregation: Literal[
        "sum", "avg", "min", "max", "count", "countDistinct"
    ]


class DrillDownAdjustmentTotalsPayload(BaseModel):
    row_grand_totals: bool = True
    row_sub_totals: bool = False
    col_grand_totals: bool = True
    col_sub_totals: bool = False


class DrillDownAdjustmentResult(BaseModel):
    reasoning: str = ""
    description: str = ""
    rows: List[str]
    cols: List[str] = []
    values: List[DrillDownAdjustmentValuePayload]
    totals: DrillDownAdjustmentTotalsPayload = (
        DrillDownAdjustmentTotalsPayload()
    )


class DrillDownAdjustmentResultResponse(BaseModel):
    status: Literal["fetching", "generating", "finished", "failed", "stopped"]
    response: Optional[DrillDownAdjustmentResult] = None
    error: Optional[DrillDownAdjustmentError] = None
    trace_id: Optional[str] = None


class DrillDownAdjustmentService:
    def __init__(
        self,
        pipelines: Dict[str, BasicPipeline],
        maxsize: int = 1_000_000,
        ttl: int = 120,
    ):
        self._pipelines = pipelines
        self._results: Dict[str, DrillDownAdjustmentResultResponse] = TTLCache(
            maxsize=maxsize, ttl=ttl
        )

    def _is_stopped(self, query_id: str):
        result = self._results.get(query_id)
        return result is not None and result.status == "stopped"

    @observe(name="Adjust Drill Down")
    @trace_metadata
    async def adjust(
        self,
        request: DrillDownAdjustmentRequest,
        **kwargs,
    ):
        trace_id = kwargs.get("trace_id")
        results = {
            "pivot_result": {},
            "metadata": {
                "error_type": "",
                "error_message": "",
                "request_from": request.request_from,
            },
        }

        try:
            query_id = request.query_id

            if not request.data:
                self._results[query_id] = DrillDownAdjustmentResultResponse(
                    status="fetching",
                    trace_id=trace_id,
                )
                execute_sql_result = (
                    await self._pipelines["sql_executor"].run(
                        sql=request.sql,
                        project_id=request.project_id,
                    )
                )["execute_sql"]

                sql_data = execute_sql_result["results"]
                execute_sql_error_message = execute_sql_result.get(
                    "error_message", None
                )
            else:
                sql_data = request.data
                execute_sql_error_message = None

            if execute_sql_error_message:
                self._results[query_id] = DrillDownAdjustmentResultResponse(
                    status="failed",
                    error=DrillDownAdjustmentError(
                        code="OTHERS",
                        message=execute_sql_error_message,
                    ),
                    trace_id=trace_id,
                )
                results["metadata"]["error_type"] = "OTHERS"
                results["metadata"]["error_message"] = execute_sql_error_message
                return results

            self._results[query_id] = DrillDownAdjustmentResultResponse(
                status="generating",
                trace_id=trace_id,
            )

            pipeline_result = await self._pipelines["drill_down_adjustment"].run(
                query=request.query,
                sql=request.sql,
                prior_pivot_config=request.prior_pivot_config,
                hint=request.hint,
                data=sql_data,
                language=request.configurations.language,
            )
            payload = pipeline_result["post_process"]["results"]

            if not payload.get("rows") or not payload.get("values"):
                self._results[query_id] = DrillDownAdjustmentResultResponse(
                    status="failed",
                    error=DrillDownAdjustmentError(
                        code="NO_PIVOT",
                        message="drill down adjustment produced no usable layout",
                    ),
                    trace_id=trace_id,
                )
                results["metadata"]["error_type"] = "NO_PIVOT"
                results["metadata"]["error_message"] = (
                    "drill down adjustment produced no usable layout"
                )
            else:
                self._results[query_id] = DrillDownAdjustmentResultResponse(
                    status="finished",
                    response=DrillDownAdjustmentResult(**payload),
                    trace_id=trace_id,
                )
                results["pivot_result"] = payload

            return results
        except Exception as e:
            logger.exception(f"drill down adjustment - OTHERS: {e}")
            self._results[request.query_id] = DrillDownAdjustmentResultResponse(
                status="failed",
                error=DrillDownAdjustmentError(
                    code="OTHERS",
                    message=str(e),
                ),
                trace_id=trace_id,
            )
            results["metadata"]["error_type"] = "OTHERS"
            results["metadata"]["error_message"] = str(e)
            return results

    def stop(self, request: StopDrillDownAdjustmentRequest):
        self._results[request.query_id] = DrillDownAdjustmentResultResponse(
            status="stopped",
        )

    def get_result(
        self, request: DrillDownAdjustmentResultRequest
    ) -> DrillDownAdjustmentResultResponse:
        result = self._results.get(request.query_id)
        if result is None:
            logger.exception(
                f"drill down adjustment - OTHERS: {request.query_id} is not found"
            )
            return DrillDownAdjustmentResultResponse(
                status="failed",
                error=DrillDownAdjustmentError(
                    code="OTHERS",
                    message=f"{request.query_id} is not found",
                ),
            )
        return result
