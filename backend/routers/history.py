from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.models import QueryHistory

router = APIRouter(prefix="/history", tags=["history"])


@router.get("")
async def get_history(session_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    stmt = (
        select(QueryHistory)
        .where(QueryHistory.session_id == session_id)
        .order_by(QueryHistory.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "session_id": session_id,
        "history": [
            {
                "id": row.id,
                "question": row.question,
                "generated_sql": row.generated_sql,
                "status": row.status,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ],
    }
