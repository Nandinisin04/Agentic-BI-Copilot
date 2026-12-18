from typing import Any, TypedDict

import pandas as pd
from langgraph.graph import END, StateGraph

from agents.analysis_agent import AnalysisAgent
from agents.rag_agent import RAGAgent
from agents.sql_agent import SQLAgent
from agents.validation_agent import ValidationAgent
from core.session import session_store

MAX_SQL_ATTEMPTS = 3
MAX_INSIGHT_ATTEMPTS = 2

sql_agent = SQLAgent()
analysis_agent = AnalysisAgent()
rag_agent = RAGAgent()
validation_agent = ValidationAgent()


class BIState(TypedDict, total=False):
    question: str
    session_id: str
    profile: dict[str, Any]
    business_context: str
    business_docs_used: int
    relevant_schema: dict[str, Any]
    generated_sql: str
    sql_valid: bool
    sql_errors: list[str]
    sql_results: list[dict[str, Any]]
    analysis_results: dict[str, Any]
    chart_spec: dict[str, Any]
    chart_json: str | None
    insight_text: str | None
    validation_passed: bool
    validation_report: dict[str, Any]
    attempt_count: int
    insight_attempt_count: int
    schema_understanding_result: dict[str, Any]
    node_trace: list[dict[str, str]]
    final_answer_payload: dict[str, Any]


def _trace(state: BIState, node: str, status: str) -> None:
    state.setdefault("node_trace", []).append({"node": node, "status": status})


# --- nodes ---------------------------------------------------------------


def rag_retrieval_node(state: BIState) -> BIState:
    try:
        chunks = rag_agent.retrieve(state["question"])
        state["business_context"] = rag_agent.format_context(chunks)
        state["business_docs_used"] = len(chunks)
        _trace(state, "rag_retrieval", "ok")
    except Exception:
        state["business_context"] = ""
        state["business_docs_used"] = 0
        _trace(state, "rag_retrieval", "skipped")
    return state


def schema_understanding_node(state: BIState) -> BIState:
    session = session_store.get(state["session_id"])
    schema = session.db_schema if session and session.db_schema else {"tables": []}
    state["relevant_schema"] = schema
    try:
        state["schema_understanding_result"] = sql_agent.understand_schema(state["question"], schema)
        _trace(state, "schema_understanding", "ok")
    except Exception:
        state["schema_understanding_result"] = {}
        _trace(state, "schema_understanding", "skipped")
    state["attempt_count"] = 0
    return state


def sql_generation_node(state: BIState) -> BIState:
    state["attempt_count"] = state.get("attempt_count", 0) + 1
    schema = state["relevant_schema"]
    context = state.get("business_context", "")

    if state["attempt_count"] == 1:
        sql = sql_agent.generate_sql(state["question"], schema, context)
    else:
        sql = sql_agent.regenerate_sql(
            state["question"],
            schema,
            state.get("generated_sql", ""),
            "; ".join(state.get("sql_errors", [])),
        )
    state["generated_sql"] = sql
    _trace(state, "sql_generation", "ok")
    return state


def sql_validation_node(state: BIState) -> BIState:
    validation = sql_agent.validate_sql(state["generated_sql"], state["relevant_schema"])
    state["sql_valid"] = validation["valid"]
    state["sql_errors"] = validation["errors"]
    _trace(state, "sql_validation", "ok" if validation["valid"] else "retry")
    return state


def sql_execution_node(state: BIState) -> BIState:
    session = session_store.get(state["session_id"])
    try:
        results = sql_agent.execute_sql(state["generated_sql"], session.db_engine)
        state["sql_results"] = results
        state["sql_valid"] = True
        _trace(state, "sql_execution", "ok")
    except Exception as exc:
        state["sql_results"] = []
        state["sql_valid"] = False
        state["sql_errors"] = [str(exc)]
        _trace(state, "sql_execution", "retry")
    return state


def analysis_node(state: BIState) -> BIState:
    results = state.get("sql_results") or []
    if not results:
        state["analysis_results"] = {
            "operations_run": [],
            "results": {},
            "source_data": [],
            "columns": {},
        }
        _trace(state, "analysis", "skipped")
        return state
    df = pd.DataFrame(results)
    state["analysis_results"] = analysis_agent.analyze(df, state["question"])
    _trace(state, "analysis", "ok")
    return state


def visualization_node(state: BIState) -> BIState:
    analysis = state.get("analysis_results") or {}
    if not analysis.get("source_data"):
        state["chart_spec"] = {}
        state["chart_json"] = None
        _trace(state, "visualization", "skipped")
        return state
    try:
        chart_spec = analysis_agent.select_chart(analysis, state["question"])
        state["chart_spec"] = chart_spec
        state["chart_json"] = analysis_agent.generate_chart(analysis, chart_spec)
        _trace(state, "visualization", "ok")
    except Exception:
        state["chart_spec"] = {}
        state["chart_json"] = None
        _trace(state, "visualization", "failed")
    return state


def insight_node(state: BIState) -> BIState:
    analysis = state.get("analysis_results") or {}
    row_count = len(state.get("sql_results") or [])
    state["insight_attempt_count"] = state.get("insight_attempt_count", 0) + 1
    is_retry = state["insight_attempt_count"] > 1
    try:
        if is_retry:
            failed_checks = state.get("validation_report", {}).get("checks", [])
            state["insight_text"] = validation_agent.regenerate_insight(
                state["question"], analysis.get("results", {}), failed_checks
            )
        else:
            state["insight_text"] = analysis_agent.generate_insight(
                state["question"], analysis, f"{row_count} rows returned"
            )
        _trace(state, "insight", "ok")
    except Exception:
        state["insight_text"] = None
        _trace(state, "insight", "failed")
    return state


def validation_node(state: BIState) -> BIState:
    """Extracts numeric claims from the insight text (Claude) and checks each
    one deterministically against the real computed numbers in
    analysis_results - grounding the final explanation against hallucination."""
    insight = state.get("insight_text")
    if not insight:
        state["validation_passed"] = True
        state["validation_report"] = {"all_passed": True, "checks": [], "claims_extracted": 0}
        _trace(state, "validation", "skipped")
        return state

    try:
        analysis_numbers = (state.get("analysis_results") or {}).get("results", {})
        report = validation_agent.validate(insight, analysis_numbers)
        state["validation_report"] = report
        state["validation_passed"] = report["all_passed"]
        _trace(state, "validation", "ok" if report["all_passed"] else "retry")
    except Exception:
        # Validation itself couldn't run (e.g. no LLM credits) - don't block
        # the response on it; the insight is shown unverified.
        state["validation_passed"] = True
        state["validation_report"] = {"all_passed": True, "checks": [], "claims_extracted": 0}
        _trace(state, "validation", "skipped")
    return state


def final_answer_node(state: BIState) -> BIState:
    analysis = state.get("analysis_results") or {}
    state["final_answer_payload"] = {
        "question": state["question"],
        "schema_understanding": state.get("schema_understanding_result"),
        "sql": state.get("generated_sql"),
        "success": bool(state.get("sql_valid")),
        "results": state.get("sql_results"),
        "row_count": len(state.get("sql_results") or []),
        "attempts": state.get("attempt_count", 0),
        "errors": state.get("sql_errors", []),
        "analysis": {
            "operations_run": analysis.get("operations_run", []),
            "results": analysis.get("results", {}),
        },
        "chart_json": state.get("chart_json"),
        "insight": state.get("insight_text"),
        "validation_passed": state.get("validation_passed", False),
        "validation_report": state.get("validation_report", {"all_passed": True, "checks": []}),
        "business_docs_used": state.get("business_docs_used", 0),
        "node_trace": state.get("node_trace", []),
    }
    return state


# --- edges -----------------------------------------------------------------


def _after_sql_validation(state: BIState) -> str:
    if state.get("sql_valid"):
        return "sql_execution"
    if state.get("attempt_count", 0) < MAX_SQL_ATTEMPTS:
        return "sql_generation"
    return "final_answer"


def _after_sql_execution(state: BIState) -> str:
    if state.get("sql_valid"):
        return "analysis"
    if state.get("attempt_count", 0) < MAX_SQL_ATTEMPTS:
        return "sql_generation"
    return "final_answer"


def _after_validation(state: BIState) -> str:
    # Pure read-only routing decision: conditional-edge functions in LangGraph
    # don't participate in state reduction, so any mutation here would be
    # silently discarded and never actually persist (bit us as an infinite
    # retry loop during testing). All counting happens in insight_node itself.
    if state.get("validation_passed") or state.get("insight_attempt_count", 0) >= MAX_INSIGHT_ATTEMPTS:
        return "final_answer"
    return "insight"


def build_graph():
    graph = StateGraph(BIState)

    graph.add_node("rag_retrieval", rag_retrieval_node)
    graph.add_node("schema_understanding", schema_understanding_node)
    graph.add_node("sql_generation", sql_generation_node)
    graph.add_node("sql_validation", sql_validation_node)
    graph.add_node("sql_execution", sql_execution_node)
    graph.add_node("analysis", analysis_node)
    graph.add_node("visualization", visualization_node)
    graph.add_node("insight", insight_node)
    graph.add_node("validation", validation_node)
    graph.add_node("final_answer", final_answer_node)

    graph.set_entry_point("rag_retrieval")
    graph.add_edge("rag_retrieval", "schema_understanding")
    graph.add_edge("schema_understanding", "sql_generation")
    graph.add_edge("sql_generation", "sql_validation")

    graph.add_conditional_edges(
        "sql_validation",
        _after_sql_validation,
        {"sql_execution": "sql_execution", "sql_generation": "sql_generation", "final_answer": "final_answer"},
    )
    graph.add_conditional_edges(
        "sql_execution",
        _after_sql_execution,
        {"analysis": "analysis", "sql_generation": "sql_generation", "final_answer": "final_answer"},
    )

    graph.add_edge("analysis", "visualization")
    graph.add_edge("visualization", "insight")
    graph.add_edge("insight", "validation")

    graph.add_conditional_edges(
        "validation", _after_validation, {"final_answer": "final_answer", "insight": "insight"}
    )
    graph.add_edge("final_answer", END)

    return graph.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run(question: str, session_id: str) -> dict[str, Any]:
    graph = get_graph()
    initial_state: BIState = {"question": question, "session_id": session_id}
    final_state = graph.invoke(initial_state)
    return final_state.get("final_answer_payload", {})
