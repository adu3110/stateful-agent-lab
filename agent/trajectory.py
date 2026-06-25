"""
Trajectory logging: record every agent action and export to JSON.

A trajectory is the ordered sequence of (step_id, action_type, action, result)
tuples across one agent run. This module logs it and exports it for eval.
"""

from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class ActionType(Enum):
    TOOL_CALL = "tool_call"
    MEMORY_WRITE = "memory_write"
    PLAN_STEP = "plan_step"
    RESPONSE = "response"
    ERROR = "error"


@dataclass
class TrajectoryStep:
    step_id: int
    action_type: ActionType
    action: dict[str, Any]
    result: dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Trajectory:
    task_id: str
    task: str
    steps: list[TrajectoryStep] = field(default_factory=list)
    final_answer: str = ""
    task_success: bool | None = None

    def log(
        self,
        action_type: ActionType,
        action: dict[str, Any],
        result: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> TrajectoryStep:
        step = TrajectoryStep(
            step_id=len(self.steps),
            action_type=action_type,
            action=action,
            result=result,
            metadata=metadata or {},
        )
        self.steps.append(step)
        return step

    def tool_call(self, tool: str, args: dict, result: Any) -> None:
        self.log(
            ActionType.TOOL_CALL,
            {"tool": tool, "args": args},
            {"result": result} if not isinstance(result, dict) else result,
        )

    def memory_write(self, entity: str, field_name: str, value: Any) -> None:
        self.log(
            ActionType.MEMORY_WRITE,
            {"entity": entity, "field": field_name, "value": value},
            {},
        )

    def respond(self, answer: str, success: bool = True) -> None:
        self.final_answer = answer
        self.task_success = success
        self.log(ActionType.RESPONSE, {"content": answer}, {})

    def export(self, path: str | None = None) -> dict:
        data = {
            "task_id": self.task_id,
            "task": self.task,
            "final_answer": self.final_answer,
            "task_success": self.task_success,
            "n_steps": len(self.steps),
            "steps": [
                {
                    "step_id": s.step_id,
                    "action_type": s.action_type.value,
                    "action": s.action,
                    "result": s.result,
                    "timestamp": s.timestamp,
                }
                for s in self.steps
            ],
        }
        if path:
            Path(path).write_text(json.dumps(data, indent=2))
            print(f"Trajectory written to {path}")
        return data

    def print_summary(self) -> None:
        print(f"\nTrajectory: {self.task_id}")
        print(f"Task      : {self.task}")
        print(f"Steps     : {len(self.steps)}")
        print(f"Success   : {self.task_success}")
        print(f"Answer    : {self.final_answer[:100]}...")
        print("\nSteps:")
        for s in self.steps:
            action_str = json.dumps(s.action, default=str)[:80]
            print(f"  [{s.step_id:02d}] {s.action_type.value:<14} {action_str}")
