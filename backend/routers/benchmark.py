import json

from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from benchmark.run_benchmark import RESULTS_PATH, run_benchmark

router = APIRouter(prefix="/benchmark", tags=["benchmark"])


@router.get("/run")
async def trigger_benchmark():
    """Runs all 50 benchmark questions through the full LangGraph workflow.
    Blocking and slow (each question makes several Claude calls) - run in a
    threadpool so it doesn't stall the event loop for other requests."""
    report = await run_in_threadpool(run_benchmark)
    return report


@router.get("/results")
async def get_results():
    if not RESULTS_PATH.exists():
        raise HTTPException(
            status_code=404, detail="No benchmark results yet. Run GET /benchmark/run first."
        )
    return json.loads(RESULTS_PATH.read_text())
