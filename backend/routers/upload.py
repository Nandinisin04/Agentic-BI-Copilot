import io
import tempfile
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from agents.rag_agent import RAGAgent
from core.profiler import DataProfiler
from core.session import session_store

router = APIRouter(prefix="/upload", tags=["upload"])
profiler = DataProfiler()
rag_agent = RAGAgent()

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
SUPPORTED_DOC_EXTENSIONS = {".txt", ".md", ".pdf"}
DATASET_TABLE_NAME = "dataset"


def _build_sqlite_backing(df: pd.DataFrame, profile: dict):
    """Loads an uploaded dataframe into an in-memory SQLite engine so the SQL
    agent (Phase 3) can query CSV/Excel uploads with real SQL, the same way it
    queries a connected Postgres database. StaticPool keeps the single
    in-memory connection alive across requests instead of recreating an empty
    database each time SQLAlchemy opens a new connection."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    df.to_sql(DATASET_TABLE_NAME, engine, index=False, if_exists="replace")

    schema = {
        "tables": [
            {
                "table_name": DATASET_TABLE_NAME,
                "columns": [
                    {"name": col["name"], "type": col["dtype"], "nullable": True}
                    for col in profile["columns"]
                ],
                "primary_keys": [],
                "foreign_keys": [],
            }
        ],
        "suggested_join_paths": [],
    }
    return engine, schema


@router.post("")
async def upload_file(file: UploadFile = File(...), session_id: str | None = Form(None)):
    filename = file.filename or ""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(raw_bytes))
        else:
            df = pd.read_excel(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    if df.empty:
        raise HTTPException(status_code=400, detail="File contains no rows.")

    profile = profiler.profile_dataframe(df)
    engine, schema = _build_sqlite_backing(df, profile)

    session_id, _ = session_store.get_or_create(session_id)
    session_store.update(
        session_id, dataframe=df, profile=profile, db_engine=engine, db_schema=schema
    )

    preview = df.head(5).where(pd.notna(df.head(5)), None).to_dict(orient="records")

    return {
        "session_id": session_id,
        "filename": filename,
        "rows": profile["row_count"],
        "columns": profile["column_count"],
        "preview": preview,
        "profile": profile,
    }


@router.post("/docs")
async def upload_docs(files: list[UploadFile] = File(...)):
    tmp_dir = Path(tempfile.mkdtemp(prefix="bi_docs_"))
    saved_paths = []

    for f in files:
        filename = f.filename or ""
        ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in SUPPORTED_DOC_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported document type '{ext}'. Supported: {sorted(SUPPORTED_DOC_EXTENSIONS)}",
            )
        content = await f.read()
        path = tmp_dir / filename
        path.write_bytes(content)
        saved_paths.append(str(path))

    try:
        result = rag_agent.ingest_documents(saved_paths)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to ingest documents: {exc}") from exc

    return result
