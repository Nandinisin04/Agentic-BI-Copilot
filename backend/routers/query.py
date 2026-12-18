from anthropic import APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from core import workflow
from core.database import get_db
from core.models import QueryHistory
from core.session import session_store

router = APIRouter(prefix="/query", tags=["query"])


class QueryRequest(BaseModel):
    session_id: str
    question: str


@router.post("")
async def run_query(payload: QueryRequest, db: AsyncSession = Depends(get_db)):
    session = session_store.get(payload.session_id)
    if session is None or session.db_engine is None or session.db_schema is None:
        raise HTTPException(
            status_code=400,
            detail="No data source found for this session. Upload a file or connect a database first.",
        )

    try:
        final_answer = workflow.run(payload.question, payload.session_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except APIStatusError as exc:
        message = (
            exc.body.get("error", {}).get("message", str(exc))
            if isinstance(exc.body, dict)
            else str(exc)
        )
        raise HTTPException(status_code=502, detail=f"Anthropic API error: {message}") from exc

    history_entry = QueryHistory(
        session_id=payload.session_id,
        question=payload.question,
        generated_sql=final_answer.get("sql", ""),
        status="success" if final_answer.get("success") else "failed",
    )
    db.add(history_entry)
    await db.commit()

    return {"session_id": payload.session_id, **final_answer}
