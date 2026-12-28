# Framework Comparison Matrix (Day 5 deliverable)

Same task in every column: the Day 2 ticket agent (5 tools, mock ticketing + CRM API) with a human approval step before any write.

Fill every **[measure]** cell from your own runs. Cells marked *(docs)* come from documentation rather than your testing; replace them if you test the OpenAI track.

| Criterion | Raw loop (Day 2) | LangGraph | Claude Agent SDK | OpenAI Agents SDK *(optional)* |
|---|---|---|---|---|
| Code lines for the agent file (`count_loc.py`) | [measure] | [measure] | [measure] | n/a |
| Who writes the agent loop? | You | You define the graph; LangGraph runs it | The SDK | The SDK *(docs)* |
| Human approval (HITL) | Not built in. You write it. | `interrupt()` + `Command(resume=...)`, needs a checkpointer | `can_use_tool` callback, or permission modes and hooks | Built-in human-in-the-loop support *(docs)* |
| State and persistence | Your own list | Typed state + checkpointers (memory, SQLite, Postgres) | Sessions managed by the SDK | Sessions *(docs)* |
| Control over each step | Total | High: every node and edge is yours | Medium: configure via options and hooks | Medium *(docs)* |
| Debuggability (what did you see when it broke?) | [measure] | [measure] | [measure] | n/a |
| Model / vendor lock-in | None | Low: many model providers | Claude only | OpenAI-first *(docs)* |
| Setup friction (installs, extra processes) | [measure] | [measure] | [measure] | n/a |
| Surprises or gotchas you hit | [measure] | [measure] | [measure] | n/a |

## Gotchas I would expect you to notice
- **LangGraph:** a node re-runs from its first line when resumed after an `interrupt()`. Code before the interrupt must not have side effects, which is why this project splits `review` (pauses) from `execute` (acts).
- **Claude Agent SDK:** a tool listed in `allowed_tools` is approved *before* the approval callback runs. Leave write tools out of that list.

## When would you pick each? (write 2-3 sentences per row from your own experience)
- **Raw loop:** 31
- **LangGraph:** 71
- **Claude Agent SDK:** 55

## Recommendation for a client who needs approvals and an audit trail
[Your pick, and the evidence from this lab that supports it.]
