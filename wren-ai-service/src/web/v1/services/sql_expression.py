"""
SQL Expression service.

Synchronously generates a single SQL value-expression from an English
description, the columns of a source model, and the project's data source.
Used by the Modeling page's calculated-field "AI assist" UI.
"""
import logging
from typing import Dict, List, Literal, Optional

from langfuse.decorators import observe
from pydantic import BaseModel

from src.core.pipeline import BasicPipeline
from src.utils import trace_metadata

logger = logging.getLogger("wren-ai-service")


class SqlExpressionColumn(BaseModel):
    name: str
    type: str
    description: Optional[str] = None


# POST /v1/sql-expressions
class SqlExpressionRequest(BaseModel):
    description: str
    columns: List[SqlExpressionColumn]
    model_name: str = ""
    data_source: str = "postgres"


class SqlExpressionResponse(BaseModel):
    class SqlExpressionError(BaseModel):
        code: Literal["OTHERS"]
        message: str

    status: Literal["succeeded", "failed"]
    expression: Optional[str] = None
    reason: Optional[str] = None
    error: Optional[SqlExpressionError] = None
    trace_id: Optional[str] = None


class SqlExpressionService:
    def __init__(self, pipelines: Dict[str, BasicPipeline], **_):
        self._pipelines = pipelines

    @observe(name="SQL Expression Generation")
    @trace_metadata
    async def generate_sql_expression(
        self,
        request: SqlExpressionRequest,
        **kwargs,
    ) -> SqlExpressionResponse:
        trace_id = kwargs.get("trace_id")
        try:
            res = await self._pipelines["sql_expression"].run(
                description=request.description,
                columns=[c.model_dump() for c in request.columns],
                model_name=request.model_name,
                data_source=request.data_source,
            )
            payload = res.get("post_process", {})
            return SqlExpressionResponse(
                status="succeeded",
                expression=payload.get("expression") or "",
                reason=payload.get("reason"),
                trace_id=trace_id,
            )
        except Exception as e:
            logger.exception("sql_expression pipeline - OTHERS: %s", e)
            return SqlExpressionResponse(
                status="failed",
                error=SqlExpressionResponse.SqlExpressionError(
                    code="OTHERS",
                    message=str(e),
                ),
                trace_id=trace_id,
            )
