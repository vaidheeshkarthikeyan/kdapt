"""
Synchronous endpoint that generates a single SQL value-expression for a
calculated field from a plain-English description.

POST /v1/sql-expressions
{
  "description": "extract the year from the transaction date",
  "columns": [{"name": "transactiondate", "type": "VARCHAR"}, ...],
  "model_name": "public_vendortransactions",
  "data_source": "postgres"
}
=> {"status": "succeeded", "expression": "EXTRACT(YEAR FROM CAST(\"transactiondate\" AS DATE))"}
"""
from dataclasses import asdict

from fastapi import APIRouter, Depends

from src.globals import (
    ServiceContainer,
    ServiceMetadata,
    get_service_container,
    get_service_metadata,
)
from src.web.v1.services.sql_expression import (
    SqlExpressionRequest,
    SqlExpressionResponse,
)

router = APIRouter()


@router.post("/sql-expressions")
async def generate_sql_expression(
    request: SqlExpressionRequest,
    service_container: ServiceContainer = Depends(get_service_container),
    service_metadata: ServiceMetadata = Depends(get_service_metadata),
) -> SqlExpressionResponse:
    return await service_container.sql_expression_service.generate_sql_expression(
        request,
        service_metadata=asdict(service_metadata),
    )
