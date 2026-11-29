from app.core.database import Database
from app.schemas.health import HealthResponse


async def check_health(database: Database) -> HealthResponse:
    database_ok = await database.ping()
    return HealthResponse(status="ok", database="ok" if database_ok else "unavailable")
