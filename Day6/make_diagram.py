"""Writes ARCHITECTURE.md with a Mermaid diagram generated from the real graph (your architecture-diagram deliverable)."""
from pathlib import Path

from budget import Budget
from graph import build_graph

mermaid = build_graph(Budget()).get_graph().draw_mermaid()
Path(__file__).with_name("ARCHITECTURE.md").write_text(f"""# Architecture: multi-agent research assistant

```mermaid
{mermaid}```

## Roles
| Agent | Job | Tools |
|---|---|---|
| planner (orchestrator) | splits the question into 1-4 self-contained sub-questions; in later rounds writes follow-ups from the gaps | none (forced JSON output) |
| searcher (x1-4, in parallel) | answers one sub-question with at most 3 web searches; citations are checked against real results | web search |
| analyst | merges findings into claims with sources, flags conflicts and gaps | none (forced JSON output) |
| writer | writes the cited report from the claims | none |

## Controls
| Risk | Control | Where |
|---|---|---|
| Cost blow-up | shared token budget, call cap, and a reserve so the writer can always finish | `budget.py` |
| Repeated work | sub-questions are compared by word overlap and repeats are dropped | `graph.py` `is_new` |
| Endless loops | round cap, same-gaps detector, and LangGraph recursion limit | `graph.py` |
| Hallucinated sources | citations kept only if the URL was in the real search results | `agents.py` `search` |
| Conflicting outputs | analyst lists conflicts and the writer reports them under Limitations | `agents.py` |
""", encoding="utf-8")
print("Wrote ARCHITECTURE.md")
