"""
sql_validator.py
────────────────
Standalone SQL safety module.

Rules (applied in order):
  1. Input must be a non-empty string ≤ 2000 chars
  2. Strip SQL comments (-- and /* */) before any analysis
  3. Must start with SELECT (case-insensitive, after stripping whitespace)
  4. Block DML / DDL keywords via regex
  5. Block access to SQLite system tables
  6. Block multi-statement injection (semicolons mid-query)
  7. Block dangerous stored-procedure style prefixes

Returns:
  (is_valid: bool, error_message: str | None)
"""

from __future__ import annotations

import re

# ── Constants ─────────────────────────────────────────────────────────────────

MAX_SQL_LEN = 2_000

# DML / DDL that must never appear
_BLOCKED_KEYWORDS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|REPLACE"
    r"|EXEC|EXECUTE|GRANT|REVOKE|SHUTDOWN|ATTACH|DETACH"
    r"|PRAGMA|VACUUM|REINDEX|ANALYZE"
    r")\b",
    re.IGNORECASE,
)

# SQLite system / internal tables
_SYSTEM_TABLES = re.compile(
    r"\b("
    r"sqlite_master|sqlite_temp_master|sqlite_sequence"
    r"|sqlite_stat1|sqlite_stat2|sqlite_stat3|sqlite_stat4"
    r"|information_schema|pg_catalog|sys\."
    r")\b",
    re.IGNORECASE,
)

# Dangerous stored-procedure / OS-level prefixes
_DANGEROUS_PREFIXES = re.compile(r"\b(xp_|sp_)\w+", re.IGNORECASE)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _strip_comments(sql: str) -> str:
    """Remove SQL line comments (--) and block comments (/* */)."""
    # Remove block comments first
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    # Remove line comments
    sql = re.sub(r"--[^\n]*", " ", sql)
    return sql.strip()


def _extract_sql_from_markdown(text: str) -> str:
    """
    If the LLM wraps SQL in a markdown code-fence, extract the raw SQL.
    E.g. ```sql\nSELECT ...\n``` → SELECT ...
    """
    # Match ```sql ... ``` or ``` ... ```
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text.strip()


# ── Public API ────────────────────────────────────────────────────────────────

def validate_sql(sql: str) -> tuple[bool, str | None]:
    """
    Validate that a SQL string is safe to execute.

    Args:
        sql: Raw SQL string (may contain markdown fences, comments).

    Returns:
        (True, None)         if safe
        (False, error_msg)   if unsafe
    """
    if not isinstance(sql, str) or not sql.strip():
        return False, "SQL query is empty."

    # 1. Extract from markdown fences if present
    sql = _extract_sql_from_markdown(sql)

    # 2. Length check
    if len(sql) > MAX_SQL_LEN:
        return False, f"SQL query exceeds maximum allowed length ({MAX_SQL_LEN} chars)."

    # 3. Strip comments for analysis (do NOT modify what gets executed — caller uses original)
    cleaned = _strip_comments(sql)

    if not cleaned:
        return False, "SQL query is empty after removing comments."

    # 4. Must start with SELECT
    first_token = cleaned.split()[0].upper()
    if first_token != "SELECT":
        return (
            False,
            f"Only SELECT queries are permitted. Received statement starting with: '{first_token}'.",
        )

    # 5. Block dangerous DML / DDL keywords (even inside sub-queries)
    match = _BLOCKED_KEYWORDS.search(cleaned)
    if match:
        return False, f"Blocked keyword detected in query: '{match.group(0).upper()}'."

    # 6. Block system table access
    match = _SYSTEM_TABLES.search(cleaned)
    if match:
        return False, f"Access to system table is not permitted: '{match.group(0)}'."

    # 7. Block stored-procedure style calls
    match = _DANGEROUS_PREFIXES.search(cleaned)
    if match:
        return False, f"Dangerous procedure reference detected: '{match.group(0)}'."

    # 8. Block multi-statement injection (semicolon not at very end)
    # Allow a trailing semicolon but reject any semicolon in the middle
    normalized = cleaned.rstrip("; \t\n")
    if ";" in normalized:
        return False, "Multiple SQL statements (semicolon detected) are not permitted."

    return True, None


def clean_sql(sql: str) -> str:
    """
    Return a cleaned version of the SQL string:
      • Extract from markdown fences
      • Strip leading/trailing whitespace
      • Strip trailing semicolon
    """
    sql = _extract_sql_from_markdown(sql)
    return sql.strip().rstrip(";").strip()
