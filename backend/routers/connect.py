from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from core.profiler import DataProfiler
from core.session import session_store

router = APIRouter(prefix="/connect", tags=["connect"])
profiler = DataProfiler()


class ConnectRequest(BaseModel):
    host: str
    port: int = 5432
    database: str
    username: str
    password: str
    session_id: str | None = None


@router.post("")
async def connect_database(payload: ConnectRequest):
    url = (
        f"postgresql+psycopg2://{payload.username}:{payload.password}"
        f"@{payload.host}:{payload.port}/{payload.database}"
    )

    engine = create_engine(url, pool_pre_ping=True)

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=400, detail=f"Connection failed: {exc}") from exc

    schema = profiler.profile_postgres_schema(engine)

    if not schema["tables"]:
        raise HTTPException(
            status_code=400, detail="Connected, but no tables found in the public schema."
        )

    session_id, _ = session_store.get_or_create(payload.session_id)
    session_store.update(session_id, db_engine=engine, db_schema=schema)

    return {
        "session_id": session_id,
        "status": "connected",
        "database": payload.database,
        "tables": schema["tables"],
        "suggested_join_paths": schema["suggested_join_paths"],
    }
