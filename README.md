# stateful-agent-lab

> **6 typed memory entries. 8 trajectory steps. Task success: True.**  
> Chat history is not a memory system. These agents maintain structured state — entities, facts, TTLs — alongside the context window.

Reproducible, observable agents with typed memory, tool call validation, task planning, and structured trajectory logging. No LLM API key required to run the demo.

```bash
git clone https://github.com/adu3110/stateful-agent-lab
cd stateful-agent-lab/agent
python agent.py
```

---

## See it work (no API key needed)

```
$ cd agent && python agent.py

  Stateful Agent  |  task_id=task_132234
  Task: Look up account 123 and summarize its status

Planning...
  ○ [0] Look up account 123
  ○ [1] Get transactions for account 123
  ○ [2] Synthesize findings into a summary

  Step 0: Look up account 123
    ✓ get_account: {"id": "123", "status": "active", "plan": "pro", "balance_usd": 142.5}
  Step 1: Get transactions for account 123
    ✓ get_transactions: [{"id": "tx_001", "amount": 99.99, "status": "settled"}, ...]

  Answer: Summary: account_123.status = 'active'; account_123.plan = 'pro'

  Memory entries    : 6
  Trajectory steps  : 8

Steps:
  [00] tool_call      get_account args={"account_id": "123"}
  [01] memory_write   account_123.status = "active"
  [02] memory_write   account_123.plan = "pro"
  ...
  [07] response       Summary: ...
```

---

## Why typed memory beats chat history

| Property | Chat history | Typed memory store |
|----------|-------------|-------------------|
| Size grows unboundedly | ✓ (bad) | ✗ controlled |
| Structured retrieval | ✗ | ✓ keyword + field |
| Confidence tracking | ✗ | ✓ high/medium/low |
| TTL expiry | ✗ | ✓ per-entry TTL |
| Conflict detection | ✗ | ✓ same (entity, field) |
| Audit trail | ✗ | ✓ source + step |

---

## Architecture

```
  Task
   │
   ▼
TaskPlanner          decompose → [step_0, step_1, step_2, ...]
   │
   ▼
AgentLoop            observe → plan step → call tool → update memory
   │         ┌──────────────────────────────────────────┐
   ├──────→  │  ToolRegistry                            │
   │         │  · validates args + permissions          │
   │         │  · raises on destructive without confirm │
   │         └──────────────────────────────────────────┘
   │         ┌──────────────────────────────────────────┐
   ├──────→  │  MemoryStore                             │
   │         │  · (entity, field) → typed MemoryEntry   │
   │         │  · keyword retrieval for context window  │
   │         │  · TTL expiry, confidence levels         │
   │         └──────────────────────────────────────────┘
   │         ┌──────────────────────────────────────────┐
   └──────→  │  Trajectory                              │
             │  · logs every action as a typed step     │
             │  · exports JSON for eval                 │
             └──────────────────────────────────────────┘
```

---

## Use the modules in your own agent

```python
from agent.memory import MemoryStore
from agent.tools import ToolRegistry, ToolSchema

# Memory: structured, retrievable, expiry-aware
memory = MemoryStore()
memory.write(entity="account_123", field="status", value="active",
             confidence="high", source="tool:get_account@step_0")
memory.write(entity="account_123", field="plan", value="pro",
             confidence="high", source="tool:get_account@step_0",
             ttl_steps=10)  # expires after 10 agent steps

facts = memory.retrieve(query="account status", top_k=5)
context = memory.context_summary()  # → compact string for context window

# Tools: schemas, permissions, arg validation
registry = ToolRegistry()

@registry.register(ToolSchema(
    name="get_account",
    description="Look up account by ID",
    parameters={"account_id": str},
    required_params=["account_id"],
    required_permissions=["read:accounts"],
))
def get_account(account_id: str) -> dict:
    return my_api.get_account(account_id)

result = registry.call("get_account", {"account_id": "123"},
                        user_permissions=["read:accounts"])
```

---

## Export and evaluate trajectories

```python
from agent.trajectory import Trajectory

traj = Trajectory(task_id="t001", task="Look up account 123")
traj.tool_call("get_account", {"account_id": "123"}, result={"status": "active"})
traj.memory_write("account_123", "status", "active")
traj.respond("Account 123 is active.", success=True)

# Export to JSON
data = traj.export("logs/trajectory_001.json")

# Feed to llm-evals-from-scratch for property-based checks
```

---

## Related

- [memcell-rl](https://github.com/adu3110/memcell-rl) — RL-native memory control: every memory decision becomes a training signal
- [agent-ledger](https://github.com/adu3110/agent-ledger) — hash-chained coordination protocol for multi-agent systems
- [llm-evals-from-scratch](https://github.com/adu3110/llm-evals-from-scratch) — evaluate the trajectory this produces

---

## License

MIT
