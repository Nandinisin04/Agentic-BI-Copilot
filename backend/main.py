from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import get_settings
from core.database import check_db_connection, engine
from core.models import Base
from mcp_server.server import mcp_server
from routers import benchmark, connect, history, query, upload

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="Agentic BI Copilot API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(query.router)
app.include_router(connect.router)
app.include_router(history.router)
app.include_router(benchmark.router)

# Mounted in-process (not a separate container) so MCP tool calls share the
# same session_store as the REST API - see mcp_server/server.py docstring.
app.mount("/mcp", mcp_server.sse_app(sse_path="/", message_path="/messages/"))


@app.get("/health")
async def health():
    db_ok = await check_db_connection()
    return {"status": "ok", "database": "connected" if db_ok else "unavailable"}
