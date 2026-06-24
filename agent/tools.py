"""
Tool registry: schemas, argument validation, permission checks.

Tools are registered with type signatures and required permissions.
The agent proposes calls; this module validates and executes them.
"""

from __future__ import annotations
import functools
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolResult:
    success: bool
    data: Any = None
    error: str | None = None


@dataclass
class ToolSchema:
    name: str
    description: str
    parameters: dict[str, type]        # {param_name: expected_type}
    required_params: list[str]
    required_permissions: list[str]    # e.g. ["read:accounts"]
    is_destructive: bool = False       # destructive tools require confirmation


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, tuple[ToolSchema, Callable]] = {}

    def register(self, schema: ToolSchema):
        """Decorator: register a function as a tool."""
        def decorator(fn: Callable) -> Callable:
            self._tools[schema.name] = (schema, fn)
            return fn
        return decorator

    def call(
        self,
        tool_name: str,
        args: dict[str, Any],
        user_permissions: list[str],
        confirmed: bool = False,
    ) -> ToolResult:
        if tool_name not in self._tools:
            return ToolResult(success=False, error=f"Unknown tool: {tool_name}")

        schema, fn = self._tools[tool_name]

        # permission check
        missing_perms = [p for p in schema.required_permissions if p not in user_permissions]
        if missing_perms:
            return ToolResult(success=False, error=f"Missing permissions: {missing_perms}")

        # destructive confirmation
        if schema.is_destructive and not confirmed:
            return ToolResult(success=False, error="Destructive tool requires confirmed=True")

        # required params check
        missing_params = [p for p in schema.required_params if p not in args]
        if missing_params:
            return ToolResult(success=False, error=f"Missing required parameters: {missing_params}")

        # type validation
        for param, expected_type in schema.parameters.items():
            if param in args and not isinstance(args[param], expected_type):
                return ToolResult(
                    success=False,
                    error=f"Parameter '{param}' expected {expected_type.__name__}, got {type(args[param]).__name__}",
                )

        try:
            result = fn(**args)
            return ToolResult(success=True, data=result)
        except Exception as e:
            return ToolResult(success=False, error=str(e))

    def list_tools(self, permissions: list[str]) -> list[ToolSchema]:
        """Return tools accessible with the given permissions."""
        return [
            schema
            for schema, _ in self._tools.values()
            if all(p in permissions for p in schema.required_permissions)
        ]

    def tool_descriptions(self, permissions: list[str]) -> str:
        tools = self.list_tools(permissions)
        lines = []
        for t in tools:
            params = ", ".join(f"{k}: {v.__name__}" for k, v in t.parameters.items())
            lines.append(f"- {t.name}({params}): {t.description}")
        return "\n".join(lines) if lines else "(no tools available)"


# --- Example tool implementations ---

registry = ToolRegistry()


@registry.register(ToolSchema(
    name="get_account",
    description="Retrieve account details by ID.",
    parameters={"account_id": str},
    required_params=["account_id"],
    required_permissions=["read:accounts"],
))
def get_account(account_id: str) -> dict:
    # stub — replace with real data source
    return {"id": account_id, "status": "active", "balance": 1000.0}


@registry.register(ToolSchema(
    name="update_account_status",
    description="Update the status of an account.",
    parameters={"account_id": str, "status": str, "reason": str},
    required_params=["account_id", "status", "reason"],
    required_permissions=["write:accounts"],
    is_destructive=True,
))
def update_account_status(account_id: str, status: str, reason: str) -> dict:
    # stub — replace with real write operation
    return {"id": account_id, "status": status, "updated": True}
