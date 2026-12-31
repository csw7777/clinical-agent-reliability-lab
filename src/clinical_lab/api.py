"""FastAPI service exposing the typed tools with role-based access."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .seed import seed_store
from .store import Store
from .tools import ALL_TOOLS, ToolContext, ToolError, call_tool


class ToolCallRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    actor: str = Field(min_length=1, max_length=64)
    role: str = Field(default="reader", pattern="^(reader|writer|admin)$")


def create_app(database_path: str | None = None, seed: bool = True) -> FastAPI:
    """Build the FastAPI app with an optionally seeded store."""
    path = database_path or os.environ.get(
        "CLINICAL_LAB_DB", str(Path.home() / ".clinical_lab" / "lab.db")
    )
    store = Store(path)
    if seed and not store.list_patients():
        seed_store(store)

    app = FastAPI(
        title="Clinical Agent Reliability Lab",
        version="0.1.0",
        description=(
            "Synthetic-data engineering lab for tool-using clinical-operations "
            "workflows. Not for medical use."
        ),
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/tools")
    def list_tools() -> dict[str, list[str]]:
        return {
            "read": sorted(ALL_TOOLS),
            "write": sorted(name for name, tool in ALL_TOOLS.items() if tool.write),
        }

    @app.post("/tools/call")
    def call(
        request: ToolCallRequest,
        x_audit_actor: str | None = Header(default=None),
    ) -> dict[str, Any]:
        context = ToolContext(actor=request.actor, role=request.role)  # type: ignore[arg-type]
        try:
            result = call_tool(request.tool, store, context, request.payload)
        except ToolError as error:
            status = {
                "invalid_input": 422,
                "forbidden": 403,
                "not_found": 404,
                "unknown_tool": 404,
            }.get(error.code, 400)
            raise HTTPException(status_code=status, detail=error.message) from error
        return {"tool": request.tool, "result": result}

    @app.get("/audit")
    def audit(limit: int = 50) -> dict[str, list[dict[str, object]]]:
        return {"entries": store.list_audit(limit=max(1, min(limit, 200)))}

    return app


app = create_app()
