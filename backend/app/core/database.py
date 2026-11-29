import logging
import time
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any, Literal

from psycopg import AsyncConnection, sql
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

logger = logging.getLogger(__name__)

Row = dict[str, Any]
Params = Sequence[Any] | Mapping[str, Any] | None
Query = str | sql.Composable

PING_TIMEOUT_SECONDS = 3.0
SLOW_QUERY_MS = 500.0


async def _run(
    connection: AsyncConnection,
    query: Query,
    params: Params,
    mode: Literal["one", "all", "none"],
) -> Row | list[Row] | int | None:
    # Parameters are never logged: they can hold passwords, OTP codes or personal data.
    query_text = query if isinstance(query, str) else query.as_string(connection)
    query_label = " ".join(query_text.split())[:120]
    started = time.perf_counter()
    try:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(query, params)
            if mode == "one":
                result: Row | list[Row] | int | None = await cursor.fetchone()
            elif mode == "all":
                result = await cursor.fetchall()
            else:
                result = cursor.rowcount
    except Exception:
        logger.exception("Query failed after %.1f ms: %s", (time.perf_counter() - started) * 1000, query_label)
        raise
    elapsed_ms = (time.perf_counter() - started) * 1000
    log_level = logging.WARNING if elapsed_ms >= SLOW_QUERY_MS else logging.DEBUG
    logger.log(log_level, "Query took %.1f ms: %s", elapsed_ms, query_label)
    return result


class Transaction:
    """Runs every statement on one connection inside one database transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def fetch_one(self, query: Query, params: Params = None) -> Row | None:
        return await _run(self._connection, query, params, "one")  # type: ignore[return-value]

    async def fetch_all(self, query: Query, params: Params = None) -> list[Row]:
        return await _run(self._connection, query, params, "all")  # type: ignore[return-value]

    async def execute(self, query: Query, params: Params = None) -> int:
        return await _run(self._connection, query, params, "none")  # type: ignore[return-value]


class Database:
    """The only code that opens database connections and runs SQL."""

    def __init__(self, conninfo: str) -> None:
        self._pool = AsyncConnectionPool(
            conninfo,
            min_size=1,
            max_size=10,
            open=False,
            # TCP keepalives stop routers and NAT from silently dropping idle connections.
            kwargs={"autocommit": True, "keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3},
            # The Supabase pooler closes idle connections: test each one before use and recycle old ones.
            # No automatic retry of failed statements: a write could run twice.
            check=AsyncConnectionPool.check_connection,
            max_idle=60,
            max_lifetime=1800,
        )

    async def open(self) -> None:
        # wait=False: the API starts even when the database is down, and /health reports it.
        await self._pool.open(wait=False)

    async def close(self) -> None:
        await self._pool.close()

    async def ping(self) -> bool:
        try:
            async with self._pool.connection(timeout=PING_TIMEOUT_SECONDS) as connection:
                await _run(connection, "select 1", None, "none")
        except Exception:
            return False
        return True

    async def fetch_one(self, query: Query, params: Params = None) -> Row | None:
        async with self._pool.connection() as connection:
            return await _run(connection, query, params, "one")  # type: ignore[return-value]

    async def fetch_all(self, query: Query, params: Params = None) -> list[Row]:
        async with self._pool.connection() as connection:
            return await _run(connection, query, params, "all")  # type: ignore[return-value]

    async def execute(self, query: Query, params: Params = None) -> int:
        async with self._pool.connection() as connection:
            return await _run(connection, query, params, "none")  # type: ignore[return-value]

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[Transaction]:
        async with self._pool.connection() as connection, connection.transaction():
            yield Transaction(connection)


Executor = Database | Transaction
