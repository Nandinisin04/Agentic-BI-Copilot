"""MCP tool interface for the Agentic BI Copilot.

Named `mcp_server` (not `mcp`) to avoid shadowing the installed `mcp` PyPI
package, since `backend/` sits on the import path.

Mounted into the main FastAPI app (see main.py) rather than run as a fully
separate process/container: the app's session store (uploaded dataframes,
DB engines, schemas) lives in-process, and a standalone MCP server process
would have no way to see that state. Mounting keeps tool calls able to
actually reach a session's data.
"""

import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from agents.analysis_agent import AnalysisAgent
from agents.rag_agent import RAGAgent
from agents.sql_agent import SQLAgent
from core.session import session_store

mcp_server = MCPServer("agentic-bi-copilot")

sql_agent = SQLAgent()
analysis_agent = AnalysisAgent()
rag_agent = RAGAgent()

ANALYSIS_OPERATIONS = {
    "percentage_change": analysis_agent.percentage_change,
    "rank_by": analysis_agent.rank_by,
    "top_n": analysis_agent.top_n,
    "period_comparison": analysis_agent.period_comparison,
    "descriptive_stats": analysis_agent.descriptive_stats,
    "correlation_matrix": analysis_agent.correlation_matrix,
    "outlier_detection": analysis_agent.outlier_detection,
    "trend_analysis": analysis_agent.trend_analysis,
    "group_comparison": analysis_agent.group_comparison,
    "contribution_analysis": analysis_agent.contribution_analysis,
    "moving_average": analysis_agent.moving_average,
    "growth_rate": analysis_agent.growth_rate,
}


@mcp_server.tool()
def profile_dataset(session_id: str) -> dict[str, Any]:
    """Returns the data profile (schema, column stats) for an active session."""
    session = session_store.get(session_id)
    if session is None or session.profile is None:
        return {"error": "No profile found for this session."}
    return session.profile


@mcp_server.tool()
def query_database(session_id: str, sql: str) -> dict[str, Any]:
    """Validates and executes a read-only SQL query against the session's data source."""
    session = session_store.get(session_id)
    if session is None or session.db_engine is None or session.db_schema is None:
        return {"error": "No data source connected for this session."}

    validation = sql_agent.validate_sql(sql, session.db_schema)
    if not validation["valid"]:
        return {"valid": False, "errors": validation["errors"]}

    try:
        results = sql_agent.execute_sql(sql, session.db_engine)
        return {"valid": True, "results": results}
    except Exception as exc:
        return {"valid": True, "errors": [str(exc)]}


@mcp_server.tool()
def run_python_analysis(session_id: str, operation: str, params: dict[str, Any]) -> dict[str, Any]:
    """Runs one of the deterministic Pandas/NumPy analysis operations
    (see ANALYSIS_OPERATIONS) against the session's current dataframe."""
    session = session_store.get(session_id)
    if session is None or session.dataframe is None:
        return {"error": "No dataframe available for this session."}

    func = ANALYSIS_OPERATIONS.get(operation)
    if func is None:
        return {"error": f"Unknown operation '{operation}'. Available: {list(ANALYSIS_OPERATIONS)}"}

    try:
        return func(session.dataframe, **params)
    except Exception as exc:
        return {"error": str(exc)}


@mcp_server.tool()
def search_business_docs(question: str) -> dict[str, Any]:
    """Retrieves relevant business document chunks for a question via RAG."""
    chunks = rag_agent.retrieve(question)
    return {"chunks": chunks}


@mcp_server.tool()
def create_chart(chart_spec_json: str) -> dict[str, Any]:
    """Builds a Plotly chart. chart_spec_json must be a JSON object with
    'source_data' (list of row dicts) plus chart_type/x/y/title/color."""
    spec = json.loads(chart_spec_json)
    source_data = spec.pop("source_data", [])
    chart_json = analysis_agent.generate_chart({"source_data": source_data}, spec)
    return {"chart_json": chart_json}
