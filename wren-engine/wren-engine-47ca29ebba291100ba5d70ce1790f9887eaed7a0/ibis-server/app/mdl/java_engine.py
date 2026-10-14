import anyio
import httpcore
import httpx
from orjson import orjson

from app.config import get_config

wren_engine_endpoint = get_config().wren_engine_endpoint


class JavaEngineConnector:
    def __init__(self):
        self.client = httpx.AsyncClient(
            base_url=wren_engine_endpoint,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=httpx.Timeout(
                connect=5.0,  # 5 seconds to establish connection
                read=60.0,    # 60 seconds to read response (planning can be slow)
                write=10.0,   # 10 seconds to send request
                pool=5.0,     # 5 seconds to get connection from pool
            ),
        )

    async def dry_plan(self, manifest_str: str, sql: str):
        try:
            r = await self.client.request(
                method="GET",
                url="/v2/mdl/dry-plan",
                content=orjson.dumps({"manifestStr": manifest_str, "sql": sql}),
            )
            r.raise_for_status()
            return r.text.replace("\n", " ")
        except httpx.HTTPStatusError as e:
            # Log the response body for debugging
            error_detail = e.response.text if e.response else "No response body"
            raise RuntimeError(
                f"Java engine planning failed with status {e.response.status_code}: {error_detail}"
            ) from e
        except httpx.TimeoutException as e:
            raise RuntimeError(
                f"Java engine planning timed out after {self.client.timeout.read}s"
            ) from e
        except httpx.ConnectError as e:
            raise RuntimeError(
                f"Cannot connect to Java engine at {wren_engine_endpoint}"
            ) from e

    async def _warmup(self, timeout=30):
        for _ in range(timeout):
            try:
                response = await self.client.get("/v2/health")
                if response.status_code == 200:
                    return
            except (
                httpx.ConnectError,
                httpx.HTTPStatusError,
                httpx.TimeoutException,
                httpcore.ReadTimeout,
            ):
                await anyio.sleep(1)

    async def close(self):
        await self.client.aclose()

    async def __aenter__(self):
        await self._warmup()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
