"""
main.py
───────
FastAPI application for the NL2SQL system.

Endpoints:
  POST /chat   — Natural language → SQL → results + chart
  GET  /health — Service liveness + readiness check

Architecture:
  Request → InputValidator → Cache → VannaAgent → SQLValidator
          → ChartGenerator → Cache.set → Response

Run:
    uvicorn main:app --port 8000 --reload
"""

from __future__ import annotations

import json
import logging
import logging.config
import os
import sqlite3
import time
from contextlib import asynccontextmanager
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

load_dotenv()

# ── Logging configuration ─────────────────────────────────────────────────────

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.config.dictConfig(
    {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "json": {
                "format": (
                    '{"time":"%(asctime)s","level":"%(levelname)s",'
                    '"logger":"%(name)s","message":"%(message)s"}'
                ),
            },
            "simple": {
                "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "simple",
                "level": LOG_LEVEL,
            }
        },
        "root": {"handlers": ["console"], "level": LOG_LEVEL},
    }
)

logger = logging.getLogger(__name__)

DATABASE_PATH = os.getenv("DATABASE_PATH", "clinic.db")


# ── Pydantic models ───────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000,
                          description="Plain English question about the clinic data.")

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank or whitespace-only.")
        return v.strip()


class ChatResponse(BaseModel):
    message: str
    sql_query: str | None = None
    columns: list[str] = []
    rows: list[list[Any]] = []
    row_count: int = 0
    chart: dict | None = None
    chart_type: str | None = None
    cached: bool = False
    response_time_ms: float = 0.0


class HealthResponse(BaseModel):
    status: str
    database: str
    agent_memory_items: int
    cache_size: int


# ── Chart generation ──────────────────────────────────────────────────────────

def _detect_chart_type(df: pd.DataFrame) -> str | None:
    """
    Heuristically choose a chart type based on DataFrame shape and column names.

    Returns one of: 'bar', 'line', 'pie', or None (no chart).
    """
    if df is None or df.empty or len(df.columns) < 2:
        return None

    # Check for time-series indicators
    time_keywords = {"month", "date", "year", "week", "day", "period", "time"}
    col_names_lower = [c.lower() for c in df.columns]
    has_time_col = any(any(kw in col for kw in time_keywords) for col in col_names_lower)

    # Find numeric columns
    numeric_cols = df.select_dtypes(include="number").columns.tolist()

    if not numeric_cols:
        return None  # Nothing to plot

    if has_time_col and len(df) >= 2:
        return "line"

    # Proportional / percentage data → pie
    if len(df) <= 10 and len(numeric_cols) == 1:
        col_vals = df[numeric_cols[0]]
        if col_vals.min() >= 0 and 90 <= col_vals.sum() <= 110:
            return "pie"

    # Default bar chart for categorical × numeric
    return "bar"


def _build_chart(df: pd.DataFrame, chart_type: str) -> dict | None:
    """
    Build a Plotly chart and return it as a serialisable dict.
    Returns None if chart generation fails.
    """
    try:
        cols = df.columns.tolist()
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        non_numeric_cols = [c for c in cols if c not in numeric_cols]

        x_col = non_numeric_cols[0] if non_numeric_cols else cols[0]
        y_col = numeric_cols[0] if numeric_cols else cols[1]

        if chart_type == "bar":
            fig = px.bar(df, x=x_col, y=y_col, title=f"{y_col} by {x_col}")
        elif chart_type == "line":
            fig = px.line(df, x=x_col, y=y_col, title=f"{y_col} over {x_col}",
                          markers=True)
        elif chart_type == "pie":
            fig = px.pie(df, names=x_col, values=y_col, title=f"{y_col} Distribution")
        else:
            return None

        fig.update_layout(
            template="plotly_white",
            margin={"l": 40, "r": 40, "t": 60, "b": 40},
        )
        # Return Plotly JSON (serialisable dict)
        return json.loads(fig.to_json())

    except Exception as exc:
        logger.warning("Chart generation failed: %s", exc)
        return None


def generate_chart(df: pd.DataFrame) -> tuple[dict | None, str | None]:
    """
    Detect chart type and build chart for *df*.

    Returns:
        (chart_dict, chart_type_str)  or  (None, None)
    """
    if df is None or df.empty or len(df) < 2:
        return None, None

    chart_type = _detect_chart_type(df)
    if chart_type is None:
        return None, None

    chart = _build_chart(df, chart_type)
    return chart, chart_type


# ── Response extraction helpers ────────────────────────────────────────────────

def _df_to_rows(df: pd.DataFrame) -> list[list[Any]]:
    """Convert a DataFrame to a JSON-serialisable list-of-lists, replacing NaN with None."""
    return [
        [None if (isinstance(v, float) and pd.isna(v)) else v for v in row]
        for row in df.values.tolist()
    ]


def _extract_agent_response(agent_response: Any) -> dict:
    """
    Parse the raw Vanna Agent response into normalised fields.

    Vanna 2.0 agent.send_message() returns an object that may contain:
      .message  / .text  — natural language summary
      .sql      / .sql_query  — generated SQL
      .dataframe / .df — result DataFrame
    We try multiple attribute names for forward-compatibility.
    """
    result: dict[str, Any] = {
        "message": "",
        "sql_query": None,
        "dataframe": None,
    }

    if agent_response is None:
        result["message"] = "No response from agent."
        return result

    # ── Natural language message ──────────────────────────────────────────────
    for attr in ("message", "text", "summary", "answer"):
        val = getattr(agent_response, attr, None)
        if val and isinstance(val, str):
            result["message"] = val
            break
    if not result["message"]:
        result["message"] = str(agent_response)

    # ── SQL query ─────────────────────────────────────────────────────────────
    for attr in ("sql", "sql_query", "generated_sql", "query"):
        val = getattr(agent_response, attr, None)
        if val and isinstance(val, str):
            result["sql_query"] = val.strip()
            break

    # ── DataFrame ─────────────────────────────────────────────────────────────
    for attr in ("dataframe", "df", "data", "results"):
        val = getattr(agent_response, attr, None)
        if val is not None and isinstance(val, pd.DataFrame):
            result["dataframe"] = val
            break

    return result


def _extract_from_ui_component(component) -> dict[str, Any]:
    """
    Extract structured data from a Vanna UiComponent.
    
    Vanna 2.0 sends components with:
      .rich_component — detailed component with type and data
      .simple_component — simplified component for UI
    """
    result: dict[str, Any] = {
        "message": "",
        "sql_query": None,
        "dataframe": None,
    }
    
    if component is None:
        return result
    
    # Extract rich and simple components
    rich = getattr(component, "rich_component", None)
    simple = getattr(component, "simple_component", None)
    if rich is None and simple is None:
        return result

    # Get component type and detail
    comp_type = getattr(rich, "type", None) if rich is not None else None
    comp_data = getattr(rich, "data", {}) if rich is not None else {}
    comp_description = getattr(rich, "description", "") if rich is not None else None

    logger.debug("Processing component type: %s, description: %s", comp_type, comp_description)

    # Try to extract message from rich component first
    if comp_description:
        result["message"] = comp_description
    elif hasattr(rich, "text") and getattr(rich, "text", None):
        result["message"] = getattr(rich, "text")
    elif simple is not None and hasattr(simple, "text") and getattr(simple, "text", None):
        result["message"] = getattr(simple, "text").strip()

    # Try to extract SQL from rich component data if available
    if isinstance(comp_data, dict):
        if "sql" in comp_data and isinstance(comp_data["sql"], str):
            result["sql_query"] = comp_data["sql"]

    # Try to extract a DataFrame from rich DataFrame components
    if rich is not None and hasattr(rich, "rows") and getattr(rich, "rows") is not None:
        try:
            df = pd.DataFrame(getattr(rich, "rows"))
            if not df.empty:
                result["dataframe"] = df
        except Exception:
            pass

    # Fallback: if the data dict contains a DataFrame object
    if result["dataframe"] is None and isinstance(comp_data, dict):
        if "dataframe" in comp_data and isinstance(comp_data["dataframe"], pd.DataFrame):
            result["dataframe"] = comp_data["dataframe"]
        elif "results" in comp_data and isinstance(comp_data["results"], pd.DataFrame):
            result["dataframe"] = comp_data["results"]

    return result


# ── DB health check ───────────────────────────────────────────────────────────

def _check_db_connection() -> str:
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        conn.execute("SELECT 1")
        conn.close()
        return "connected"
    except Exception as exc:
        logger.error("DB health check failed: %s", exc)
        return f"error: {exc}"


# ── Application lifespan ──────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: initialise the Vanna agent singleton and clear the cache.
    Shutdown: log a graceful shutdown message.
    """
    logger.info("Starting NL2SQL service …")

    # Validate DB exists
    if not os.path.exists(DATABASE_PATH):
        logger.warning(
            "Database not found at '%s'. Run:  python setup_database.py", DATABASE_PATH
        )

    # Eagerly initialise the agent (so the first request isn't slow)
    try:
        from vanna_setup import get_agent
        get_agent()
        logger.info("Vanna agent initialised successfully.")
    except Exception as exc:
        logger.error("Vanna agent initialisation failed: %s", exc)

    # Clear stale cache
    from cache import query_cache
    query_cache.clear()

    yield  # Application runs here

    logger.info("NL2SQL service shutting down.")


# ── FastAPI app ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="Cogninest AI — NL2SQL System",
    description=(
        "Natural Language to SQL chatbot powered by Vanna AI 2.0 and OpenAI. "
        "Ask questions in plain English and get SQL results with visualisations."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Mount static files (CSS, JS, images, etc.)
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# CORS — allow all origins for development / demo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Middleware: request timing ────────────────────────────────────────────────

@app.middleware("http")
async def add_response_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Response-Time"] = f"{elapsed_ms}ms"
    return response


# ── POST /chat ────────────────────────────────────────────────────────────────

@app.post("/chat", response_model=ChatResponse, summary="Ask a natural language question")
async def chat(body: ChatRequest) -> ChatResponse:
    """
    Convert a plain-English question into SQL, execute it, and return:
    - Natural language summary
    - Generated SQL query
    - Tabular results (columns + rows)
    - Plotly chart (if applicable)
    """
    from cache import query_cache
    from sql_validator import validate_sql, clean_sql
    from vanna_setup import get_agent
    from vanna.core.user import User, RequestContext

    question = body.question
    start_ms = time.perf_counter() * 1000

    logger.info("Received question: %r", question)

    # 1. Cache check ──────────────────────────────────────────────────────────
    cached_result = query_cache.get(question)
    if cached_result is not None:
        logger.info("Cache hit — returning cached response.")
        cached_result["cached"] = True
        cached_result["response_time_ms"] = round(time.perf_counter() * 1000 - start_ms, 2)
        return ChatResponse(**cached_result)

    # 2. Get agent ────────────────────────────────────────────────────────────
    try:
        agent = get_agent()
    except RuntimeError as exc:
        logger.error("Agent not available: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc))

    # 3. Build RequestContext ──────────────────────────────────────────────────
    default_user = User(id="default", email="default@clinic.local", name="Clinic User")
    request_context = RequestContext(user=default_user)

    # 4. Call Vanna agent (async generator) ────────────────────────────────────
    # send_message returns an async generator of UiComponent objects
    try:
        message: str = ""
        sql_query: str | None = None
        df: pd.DataFrame | None = None
        
        logger.info("Calling agent.send_message with question: %r", question)
        async for component in agent.send_message(request_context=request_context, message=question):
            logger.debug("Received component")
            # Extract SQL, results, and message from components
            parsed = _extract_from_ui_component(component)
            if parsed["message"]:
                message = parsed["message"]
            if parsed["sql_query"]:
                sql_query = parsed["sql_query"]
            if parsed["dataframe"] is not None:
                df = parsed["dataframe"]
        
        logger.info("Agent finished processing. SQL: %s", sql_query)
    except Exception as exc:
        logger.error("Agent send_message failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Could not generate SQL. Please rephrase your question.",
        )

    # 5. Validate SQL ─────────────────────────────────────────────────────────
    if sql_query:
        is_valid, err = validate_sql(sql_query)
        if not is_valid:
            logger.warning("SQL validation failed: %s | SQL: %s", err, sql_query)
            raise HTTPException(
                status_code=400,
                detail=f"Generated SQL failed safety check: {err}",
            )
        sql_query = clean_sql(sql_query)

    # 6. Handle empty / no-data results ───────────────────────────────────────
    if df is None or df.empty:
        logger.info("Query returned no results.")
        result = {
            "message": message or "No data found for your query.",
            "sql_query": sql_query,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "chart": None,
            "chart_type": None,
            "cached": False,
            "response_time_ms": round(time.perf_counter() * 1000 - start_ms, 2),
        }
        query_cache.set(question, result)
        return ChatResponse(**result)

    # 8. Convert DataFrame to serialisable format ──────────────────────────────
    columns = list(df.columns)
    rows = _df_to_rows(df)
    logger.info("Query returned %d rows, %d columns.", len(rows), len(columns))

    # 9. Chart generation ──────────────────────────────────────────────────────
    chart, chart_type = generate_chart(df)
    if chart_type:
        logger.info("Generated %s chart.", chart_type)

    # 10. Build and cache response ─────────────────────────────────────────────
    result = {
        "message": message,
        "sql_query": sql_query,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "chart": chart,
        "chart_type": chart_type,
        "cached": False,
        "response_time_ms": round(time.perf_counter() * 1000 - start_ms, 2),
    }
    query_cache.set(question, result)
    return ChatResponse(**result)


# ── GET /health ───────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse, summary="Service health check")
async def health() -> HealthResponse:
    """
    Returns service status, database connectivity, and agent memory size.
    """
    from cache import query_cache

    db_status = _check_db_connection()

    # Try to get memory size from the agent
    memory_items = 0
    try:
        from vanna_setup import get_agent
        agent = get_agent()
        memory = agent.agent_memory
        # DemoAgentMemory exposes the count of stored items
        if hasattr(memory, "__len__"):
            memory_items = len(memory)
        elif hasattr(memory, "items"):
            memory_items = len(memory.items())
        elif hasattr(memory, "size"):
            memory_items = memory.size()
    except Exception:
        pass  # Agent may not be initialised yet

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        database=db_status,
        agent_memory_items=memory_items,
        cache_size=query_cache.size(),
    )


# ── Root redirect ─────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root():
    index_file = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return JSONResponse(
        {
            "service": "Cogninest AI NL2SQL",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health",
            "chat": "POST /chat",
        }
    )


# ── Dev entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
