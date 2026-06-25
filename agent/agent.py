"""
Stateful agent demo: observe → plan → act → update memory → repeat.

Runs without an LLM API key — uses stub tool functions to demonstrate
the memory+planning+trajectory architecture.

Usage:
    python agent/agent.py
    python agent/agent.py --task "Look up account 456 and summarize its status"
    python agent/agent.py --export logs/trajectory.json
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from memory import MemoryStore
from planner import TaskPlanner
from tools import ToolRegistry, ToolSchema, ToolResult
from trajectory import Trajectory, ActionType


# ---------------------------------------------------------------------------
# Stub tools (replace with real API calls)
# ---------------------------------------------------------------------------

REGISTRY = ToolRegistry()

@REGISTRY.register(ToolSchema(
    name="get_account",
    description="Look up an account by ID",
    parameters={"account_id": str},
    required_params=["account_id"],
    required_permissions=["read:accounts"],
))
def get_account(account_id: str) -> dict:
    return {
        "id": account_id,
        "status": "active",
        "plan": "pro",
        "created_at": "2024-01-15",
        "balance_usd": 142.50,
    }

@REGISTRY.register(ToolSchema(
    name="get_transactions",
    description="Get recent transactions for an account",
    parameters={"account_id": str},
    required_params=["account_id"],
    required_permissions=["read:transactions"],
))
def get_transactions(account_id: str) -> list:
    return [
        {"id": "tx_001", "amount": 99.99, "status": "settled", "date": "2024-06-20"},
        {"id": "tx_002", "amount": 42.51, "status": "settled", "date": "2024-06-18"},
    ]

@REGISTRY.register(ToolSchema(
    name="flag_account",
    description="Flag an account for review",
    parameters={"account_id": str, "reason": str},
    required_params=["account_id", "reason"],
    required_permissions=["write:accounts"],
    is_destructive=True,
))
def flag_account(account_id: str, reason: str) -> dict:
    return {"flagged": True, "account_id": account_id, "reason": reason}


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------

class StatefulAgent:
    def __init__(self, task: str, task_id: str | None = None):
        self.task = task
        self.task_id = task_id or f"task_{datetime.now(timezone.utc).strftime('%H%M%S')}"
        self.memory = MemoryStore()
        self.planner = TaskPlanner(task)
        self.trajectory = Trajectory(task_id=self.task_id, task=task)
        self.permissions = ["read:accounts", "read:transactions"]

    def run(self) -> str:
        print(f"\n{'='*60}")
        print(f"  Stateful Agent  |  task_id={self.task_id}")
        print(f"  Task: {self.task}")
        print(f"{'='*60}\n")

        # -- Plan --
        print("Planning...")
        self._build_plan()
        print(self.planner.summary())
        print()

        # -- Execute --
        while not self.planner.is_complete:
            step = self.planner.current_step()
            if step is None:
                break

            step.status.__class__  # mark in-progress via side effect
            print(f"  Step {step.step_id}: {step.description}")

            if step.tool:
                result = REGISTRY.call(
                    step.tool,
                    step.args,
                    user_permissions=self.permissions,
                )
                self.trajectory.tool_call(step.tool, step.args, result.data or result.error)

                if result.success:
                    self._process_result(step, result)
                    step.mark_done(result=result.data, notes="ok")
                    print(f"    ✓ {step.tool}: {json.dumps(result.data, default=str)[:80]}")
                else:
                    step.mark_failed(result.error or "unknown error")
                    print(f"    ✗ {step.tool}: {result.error}")
                    self.planner.note(f"Step {step.step_id} failed: {result.error}")
            else:
                step.mark_done()

        # -- Synthesize --
        answer = self._synthesize()
        self.trajectory.respond(answer, success=True)

        print(f"\n{'─'*60}")
        print(f"  Answer: {answer}")
        print(f"{'─'*60}")
        print(f"\n  Memory entries: {len(self.memory._store)}")
        print(f"  Trajectory steps: {len(self.trajectory.steps)}")
        return answer

    def _build_plan(self) -> None:
        # Extract account ID from task (simple heuristic)
        words = self.task.split()
        account_id = next((w for w in words if w.isdigit()), "123")

        self.planner.add_step(
            f"Look up account {account_id}",
            tool="get_account",
            args={"account_id": account_id},
        )
        self.planner.add_step(
            f"Get transactions for account {account_id}",
            tool="get_transactions",
            args={"account_id": account_id},
        )
        self.planner.add_step("Synthesize findings into a summary")

    def _process_result(self, step, result: ToolResult) -> None:
        data = result.data
        if isinstance(data, dict) and "id" in data:
            for key, value in data.items():
                self.memory.write(
                    entity=f"account_{data['id']}",
                    field=key,
                    value=value,
                    confidence="high",
                    source=f"tool:{step.tool}@step_{step.step_id}",
                )
                self.trajectory.memory_write(f"account_{data['id']}", key, value)
        elif isinstance(data, list):
            self.memory.write(
                entity="task_context",
                field="transactions",
                value=data,
                confidence="high",
                source=f"tool:{step.tool}@step_{step.step_id}",
            )

    def _synthesize(self) -> str:
        facts = self.memory.retrieve(query="account status transactions", top_k=10)
        if not facts:
            return "No information found."
        lines = [f.as_context_line() for f in facts]
        return "Summary: " + "; ".join(lines[:3])


def main():
    parser = argparse.ArgumentParser(description="Stateful agent demo")
    parser.add_argument("--task", default="Look up account 123 and summarize its status")
    parser.add_argument("--export", help="Write trajectory JSON to file")
    args = parser.parse_args()

    agent = StatefulAgent(task=args.task)
    agent.run()

    if args.export:
        agent.trajectory.export(args.export)

    print()
    agent.trajectory.print_summary()


if __name__ == "__main__":
    main()
