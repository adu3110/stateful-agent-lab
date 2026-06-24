# stateful-agent-lab

Small reproducible agents with typed memory, tool calls, planning logs, and trajectory-level scoring.

The key claim: a chat history is not a memory system. These agents maintain structured state alongside the context window.

## What's here

| File | Purpose |
|------|---------|
| `agent/memory.py` | Typed memory store: entities, facts, TTLs, retrieval |
| `agent/tools.py` | Tool registry: schemas, argument validation, permission checks |
| `agent/planner.py` | Task decomposition, step tracking, scratchpad |
| `agent/agent.py` | Main agent loop: observe → plan → act → update state |
| `agent/trajectory.py` | Trajectory logging and export |

## Quick start

```bash
pip install -r requirements.txt

# Run the demo agent on a sample task
python agent/agent.py --task "Look up account 123 and summarize its status"

# Replay a logged trajectory
python agent/trajectory.py --log logs/trajectory_001.json --replay
```

## Memory architecture

The agent maintains three layers:

1. **Working memory** (in context) — current task, recent observations, available tools
2. **Episodic state** (typed store) — resolved entities, established facts, task progress
3. **Event log** (audit) — every action, result, and state change

```python
# Example: store a resolved entity
memory.write(entity="account_123", field="status", value="disputed",
             confidence="high", source="tool:get_account@step_4")

# Example: retrieve relevant state
facts = memory.retrieve(query="account status", top_k=3)
```

## Trajectory logging

Every agent run produces a structured trajectory log:

```json
{
  "task_id": "task_001",
  "steps": [
    {"step_id": 0, "action_type": "tool_call", "action": {"tool": "get_account", "args": {"id": "123"}}, ...}
  ],
  "final_answer": "Account 123 is in disputed status since 2026-01-15."
}
```

Use `llm-evals-from-scratch/evals/trajectory.py` to evaluate the log.

## Related

- Article: [Agents Need State, Not Just Chat History](https://aditichatterji.com/articles#agents-need-state-not-chat-history)
- Article: [The Unit of Evaluation for Agents Is the Trajectory](https://aditichatterji.com/articles#unit-of-evaluation-agents-trajectory)
# stateful-agent-lab
