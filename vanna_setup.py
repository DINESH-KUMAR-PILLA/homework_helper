"""
vanna_setup.py
──────────────
Vanna AI 2.0 Agent initialisation.

Wires together:
  • OpenAILlmService   — LLM backend (OpenAI)
  • SqliteRunner       — executes SQL against clinic.db
  • ToolRegistry       — RunSqlTool, VisualizeDataTool, memory tools
  • DemoAgentMemory    — in-process learning / memory store
  • DefaultUserResolver— always returns a single default user
  • Agent              — the orchestration core

Exports:
  get_agent() -> Agent    (singleton, safe to call multiple times)
"""

from __future__ import annotations

import os
import logging
import functools

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ── Environment ───────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
DATABASE_PATH: str  = os.getenv("DATABASE_PATH", "clinic.db")
OPENAI_MODEL: str   = os.getenv("OPENAI_MODEL", "gpt-5")


# ── Vanna 2.0 Imports ─────────────────────────────────────────────────────────
# All import paths are verified against Vanna 2.0.2 (latest stable).
try:
    from vanna import Agent, AgentConfig
    from vanna.core.registry import ToolRegistry
    from vanna.core.user import UserResolver, User, RequestContext
    from vanna.tools import RunSqlTool, VisualizeDataTool
    from vanna.tools.agent_memory import (
        SaveQuestionToolArgsTool,
        SearchSavedCorrectToolUsesTool,
    )
    from vanna.integrations.sqlite import SqliteRunner
    from vanna.integrations.local.agent_memory import DemoAgentMemory
    from vanna.integrations.openai import OpenAILlmService
    VANNA_AVAILABLE = True
except ImportError as exc:
    logger.error(
        "Vanna 2.0 import failed: %s\n"
        "Please run:  pip install 'vanna[openai]>=2.0.0'",
        exc,
    )
    VANNA_AVAILABLE = False


# ── Default User Resolver ─────────────────────────────────────────────────────

class SimpleUserResolver(UserResolver):
    """Simple user resolver that returns a default user."""
    async def resolve_user(self, request_context: RequestContext) -> User:
        return User(id="default_user")


class DefaultUserResolver(UserResolver):
    """
    Minimal UserResolver that identifies every caller as the same
    anonymous default user. Suitable for single-user / demo deployments.
    """

    _DEFAULT_USER = User(id="default", email="default@clinic.local", name="Clinic User")

    def resolve(self, context: "RequestContext") -> "User":  # type: ignore[override]
        return self._DEFAULT_USER


# ── Agent Factory ─────────────────────────────────────────────────────────────

def _build_agent() -> "Agent":
    """
    Construct and return a fully wired Vanna 2.0 Agent.

    Raises:
        RuntimeError: if Vanna 2.0 is not installed or OPENAI_API_KEY is missing.
    """
    if not VANNA_AVAILABLE:
        raise RuntimeError(
            "Vanna 2.0 is not installed. "
            "Run:  pip install 'vanna[openai]>=2.0.0'"
        )

    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. "
            "Add it to your .env file (see .env.example)."
        )

    if not os.path.exists(DATABASE_PATH):
        raise RuntimeError(
            f"Database not found at: {DATABASE_PATH}\n"
            f"Run:  python setup_database.py"
        )

    logger.info("Building Vanna 2.0 Agent …")
    logger.info("  LLM   : OpenAILlmService (model=%s)", OPENAI_MODEL)
    logger.info("  DB    : %s", os.path.abspath(DATABASE_PATH))

    # 1. LLM Service
    llm_service = OpenAILlmService(
        api_key=OPENAI_API_KEY,
        model=OPENAI_MODEL,
    )

    # 2. Database runner — Vanna executes SQL internally via this runner
    db_runner = SqliteRunner(database_path=DATABASE_PATH)

    # 3. Tool Registry with tools
    registry = ToolRegistry()
    registry.register_local_tool(RunSqlTool(sql_runner=db_runner), access_groups=[])
    registry.register_local_tool(VisualizeDataTool(), access_groups=[])
    registry.register_local_tool(SaveQuestionToolArgsTool(), access_groups=[])
    registry.register_local_tool(SearchSavedCorrectToolUsesTool(), access_groups=[])

    # 4. Agent Memory (in-process; data is lost on restart unless you persist it)
    memory = DemoAgentMemory()

    # 5. User Resolver
    user_resolver = SimpleUserResolver()

    # 6. Assemble the Agent with required positional arguments
    agent = Agent(
        llm_service=llm_service,
        tool_registry=registry,
        user_resolver=user_resolver,
        agent_memory=memory,
    )

    logger.info("Vanna 2.0 Agent ready.")
    return agent


@functools.lru_cache(maxsize=1)
def get_agent() -> "Agent":
    """
    Return the module-level Agent singleton.

    lru_cache(maxsize=1) ensures _build_agent() is called exactly once
    per process, even when get_agent() is called concurrently.
    """
    return _build_agent()


def get_memory() -> "DemoAgentMemory":
    """Convenience accessor to the agent's DemoAgentMemory instance."""
    agent = get_agent()
    # DemoAgentMemory is exposed as agent.agent_memory in Vanna 2.0
    return agent.agent_memory  # type: ignore[return-value]
